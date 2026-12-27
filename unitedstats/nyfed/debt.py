"""The data file of the Quarterly Report on Household Debt and Credit."""

import asyncio
import re
from collections.abc import Iterable, Sequence
from datetime import datetime
from io import BytesIO
from typing import Any, NamedTuple
from urllib.parse import urljoin

from openpyxl import load_workbook

from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_file, get_page
from unitedstats.core.models import Provenance
from unitedstats.nyfed import debt_constants as names
from unitedstats.nyfed.constants import COPYRIGHT, DEBT_NOTICE, LICENCE
from unitedstats.nyfed.debt_constants import HouseholdMeasure, Measure, StateMeasure
from unitedstats.nyfed.debt_schemas import (
    HouseholdDebtResult,
    HouseholdDebtRow,
    StateDebtResult,
    StateDebtRow,
)

QUARTER = re.compile(r"(\d\d):Q([1-4])")
PERIOD = re.compile(r"((?:19|20)\d\d)(?:-?Q([1-4]))?", re.IGNORECASE)
# Two sheets give the share 90+ days late. They are rounded, and drift apart by up to 0.1.
APART = 0.05

# Figures by column (or place) and quarter.
Table = dict[str, dict[str, float | None]]


class DebtFile(NamedTuple):
    url: str
    quarter: str
    tables: dict[str, Table]
    retrieved_at: datetime


def clean_title(cell: object) -> str:
    """'New Delinquent* Balances by Loan Type ' -> 'new delinquent balances by...'."""
    return " ".join(str(cell or "").replace("*", " ").split()).lower()


def _quarter(cell: object) -> str | None:
    """'26:Q3' -> '2026-Q3'."""
    found = QUARTER.fullmatch(str(cell or "").strip())
    if not found:
        return None
    year = int(found[1])
    return f"{year + (1900 if year >= 90 else 2000)}-Q{found[2]}"


def _number(cell: object) -> float | None:
    # Four decimals drop the noise of computed cells, such as 19.104699999999998.
    return round(float(cell), 4) if isinstance(cell, (int, float)) else None


def _table(rows: Sequence[Sequence[Any]]) -> Table:
    """By quarter in the rows (the nation) or in the columns (the states)."""
    for position, row in enumerate(rows):
        quarters = {i: q for i, cell in enumerate(row) if (q := _quarter(cell))}
        if len(quarters) > 1:
            return {
                str(r[0]).strip(): {q: _number(r[i]) for i, q in quarters.items()}
                for r in rows[position + 1 :]
                if r[0] in names.PLACES
            }
        if 0 in quarters:
            # The first quarter comes right after the row of labels.
            labels = {
                i: str(cell).strip().lower()
                for i, cell in enumerate(rows[position - 1])
                if i and cell
            }
            return {
                label: {q: _number(r[i]) for r in rows if (q := _quarter(r[0]))}
                for i, label in labels.items()
            }
    return {}


def parse(content: bytes) -> dict[str, Table]:
    wanted = {
        clean_title(m.sheet)
        for m in (*names.HOUSEHOLD.values(), *names.BY_STATE.values())
    }
    tables = {}
    try:
        book = load_workbook(BytesIO(content), read_only=True, data_only=True)
        for sheet in book.worksheets:
            first = next(sheet.iter_rows(max_row=1, values_only=True), ())
            title = clean_title(first[0] if first else "")
            if title in wanted:
                rows = [row for row in sheet.iter_rows(values_only=True) if row]
                tables[title] = _table(rows)
    except Exception as exc:
        # openpyxl raises many kinds of error on a file it cannot read.
        raise UpstreamError(
            "The New York Fed's file on household debt could not be read."
        ) from exc
    return tables


def find_file(page: str) -> tuple[str, str]:
    """The address and the quarter of the newest data file the page links to."""
    links = re.findall(names.FILE_LINK, page, re.IGNORECASE)
    if not links:
        raise UpstreamError(
            f"{names.PAGE} no longer links to the data of the household debt report."
        )
    link, year, quarter = max(links, key=lambda found: found[1:])
    return urljoin(names.SITE, link), f"{year}-Q{quarter}"


async def _download() -> DebtFile:
    page = await get_page(names.LINKS_PAGE)
    url, quarter = find_file(page.content.decode("utf-8", "replace"))
    file = await get_file(url)
    tables = await asyncio.to_thread(parse, file.content)
    return DebtFile(url, quarter, tables, file.retrieved_at)


async def load() -> tuple[DebtFile, bool]:
    return await cache.load("nyfed household debt", _download, names.CACHE_SECONDS)


def _sheet(file: DebtFile, title: str, needed: Iterable[str]) -> Table:
    table = file.tables.get(clean_title(title), {})
    missing = [name for name in needed if name not in table]
    if not table or missing:
        raise UpstreamError(
            f"The New York Fed's file no longer has the sheet {title!r} as before"
            + (f": no {', '.join(missing)}." if missing else ".")
        )
    return table


def household_table(file: DebtFile, measure: HouseholdMeasure) -> Table:
    """By kind of loan, as the result names them, and quarter."""
    title = names.HOUSEHOLD[measure].sheet
    if measure == "delinquent":
        return {"total": _added(_sheet(file, title, names.LATE), names.LATE)}
    table = {
        names.LOAN_COLUMNS[label]: values
        for label, values in _sheet(file, title, ()).items()
        if label in names.LOAN_COLUMNS
    }
    if missing := [loan for loan in names.LOANS if loan not in table]:
        raise UpstreamError(f"The sheet {title!r} has no {', '.join(missing)} now.")
    if measure == "seriously_delinquent":
        # The two sheets can differ. This one agrees with the balance by status, from
        # which `delinquent` comes, so the serious part is never out of step with it.
        status = _sheet(file, names.STATUS_SHEET, names.SERIOUS)
        table["total"] = _added(status, names.SERIOUS)
    return table


def state_table(file: DebtFile, measure: StateMeasure) -> Table:
    table = _sheet(file, names.BY_STATE[measure].sheet, names.STATES)
    return {names.PLACES[code]: values for code, values in table.items()}


def _added(table: Table, columns: Sequence[str]) -> dict[str, float | None]:
    """The sum of the columns. Null where one has no figure."""
    totals: dict[str, float | None] = {}
    for quarter in table[columns[0]]:
        values = [v for c in columns if (v := table[c].get(quarter)) is not None]
        whole = len(values) == len(columns)
        totals[quarter] = round(sum(values), 4) if whole else None
    return totals


def resolve_period(text: str | None, name: str, last: bool) -> str | None:
    """'2026-Q3' as it is, and a year as its first or last quarter."""
    if text is None:
        return None
    found = PERIOD.fullmatch(text.strip())
    if not found:
        raise InvalidInput(f"{name} is a quarter such as '2026-Q3', or a year.")
    return f"{found[1]}-Q{found[2] or (4 if last else 1)}"


def resolve_range(start: str | None, end: str | None) -> tuple[str | None, str | None]:
    first = resolve_period(start, "start", last=False)
    last = resolve_period(end, "end", last=True)
    if first and last and first > last:
        raise InvalidInput("start is after end.")
    return first, last


def _choose(
    known: Iterable[str],
    start: str | None,
    end: str | None,
    default: int,
    newest: str,
) -> list[str]:
    """The quarters asked for, newest first. `newest` is the quarter of the file."""
    quarters = sorted(known, reverse=True)
    if not quarters or quarters[0] != newest:
        raise UpstreamError(
            f"The New York Fed's file for {newest} has a sheet that does not end in "
            "that quarter, so its figures could be read wrongly."
        )
    first, last = resolve_range(start, end)
    chosen = [q for q in quarters if (not last or q <= last)]
    chosen = [q for q in chosen if q >= first] if first else chosen[:default]
    if not chosen:
        raise NotFound(
            f"The file covers {quarters[-1]} to {quarters[0]}. The report for a quarter "
            "comes out in the second month after it ends."
        )
    return chosen


def resolve_states(states: list[str] | None) -> list[str]:
    """The names, once each. None is every place in the file."""
    everywhere = [*names.STATES.values(), names.NATION]
    if not states:
        return everywhere
    known = {name.lower(): name for name in everywhere}
    known |= {code.lower(): name for code, name in names.PLACES.items()}
    known["all states"] = ""
    unknown = [s for s in states if s.strip().lower() not in known]
    if unknown:
        raise InvalidInput(
            f"The New York Fed's file has no {', '.join(unknown)}. It has the United "
            f"States and only these states: {', '.join(names.STATES.values())}."
        )
    found = [known[s.strip().lower()] for s in states]
    return everywhere if "" in found else list(dict.fromkeys(found))


def default_quarters(places: list[str]) -> int:
    """A year and a quarter of a few places, or the newest quarter of many."""
    return names.DEFAULT_QUARTERS if len(places) <= 3 else 1


def period_warnings(
    measure: str, first: str, last: str, states: bool = False
) -> list[str]:
    """What is odd about the quarters from `first` to `last`."""
    warnings = []
    flow = measure in names.FLOWS
    if measure in ("balance", "debt_per_person"):
        warnings.append(names.NOMINAL)
        if first <= names.MORTGAGE_GAP_IN[1] and last >= names.MORTGAGE_GAP_IN[0]:
            warnings.append(names.MORTGAGE_GAP)
        if first < "2005":
            warnings.append(names.EARLY_STUDENT_LOANS)
    elif measure != "mortgage_seriously_delinquent":
        until = names.PAUSED_FLOWS_TO if flow else names.PAUSED_TO
        if first <= until and last >= names.PAUSED_FROM:
            warnings.append(names.PAUSED)
            if flow and last >= names.PAUSED_TO:
                warnings.append(names.PAUSED_FLOWS)
        if flow and first < "2004" and not states:
            warnings.append(names.NO_EARLY_STUDENT_LOANS)
    return warnings


def _disagreements(file: DebtFile, chosen: list[str]) -> list[str]:
    """Where two sheets differ on the share of all loans 90 or more days late."""
    given = household_table(file, "seriously_delinquent")["total"]
    by_loan = {
        names.LOAN_COLUMNS.get(label): values
        for label, values in _sheet(file, names.SERIOUS_SHEET, ()).items()
    }["total"]
    apart = [
        f"{quarter} ({value:.2f} here, {other:.2f} there)"
        for quarter in chosen
        if (other := by_loan.get(quarter)) is not None
        and (value := given.get(quarter)) is not None
        and abs(other - value) > APART
    ]
    if not apart:
        return []
    return [
        (
            "Two sheets of the file disagree on the share of all loans 90+ days late: the "
            "balance by delinquency status, whose categories UnitedStats added up for "
            f"`total`, and the one by kind of loan. In {', '.join(apart)}. Give both, and "
            "do not read a rise or a fall from a difference that small."
        )
    ]


def _citation(file: DebtFile, sheet: str) -> str:
    return (
        "New York Fed Consumer Credit Panel / Equifax. Federal Reserve Bank of New York, "
        f"Quarterly Report on Household Debt and Credit, {file.quarter}, data file, "
        f"{sheet!r}, {names.PAGE}, retrieved {file.retrieved_at:%Y-%m-%d}. "
        + COPYRIGHT.format(year=file.quarter[:4])
    )


def provenance(file: DebtFile, cached: bool) -> Provenance:
    return Provenance(
        source="new-york-fed-household-debt",
        url=file.url,
        queried_at=file.retrieved_at,
        cached=cached,
        limits=f"Quarters from {names.FIRST_YEAR} on. Figures have four decimals at most.",
        licence=LICENCE,
        notice=DEBT_NOTICE,
    )


def check_measure(measure: str, known: Iterable[str]) -> None:
    if measure not in known:
        raise InvalidInput(f"There is no measure {measure!r}. Use: {', '.join(known)}.")


async def get_household_debt(
    measure: HouseholdMeasure = "balance",
    start: str | None = None,
    end: str | None = None,
) -> HouseholdDebtResult:
    check_measure(measure, names.HOUSEHOLD)
    resolve_range(start, end)
    file, cached = await load()
    table = household_table(file, measure)
    chosen = _choose(table["total"], start, end, names.DEFAULT_QUARTERS, file.quarter)
    about: Measure = names.HOUSEHOLD[measure]
    warnings = period_warnings(measure, chosen[-1], chosen[0])
    if measure == "seriously_delinquent":
        warnings += _disagreements(file, chosen)
    if measure == "balance":
        warnings.append(names.OTHER_SOURCE)
    return HouseholdDebtResult(
        measure=measure,
        units=about.units,
        definition=about.definition,
        rows=[
            HouseholdDebtRow(
                period=quarter,
                **{loan: values.get(quarter) for loan, values in table.items()},
            )
            for quarter in chosen
        ],
        citation=_citation(file, about.sheet),
        warnings=[*warnings, names.SAMPLE],
        provenance=provenance(file, cached),
    )


async def get_state_debt(
    measure: StateMeasure = "debt_per_person",
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> StateDebtResult:
    check_measure(measure, names.BY_STATE)
    resolve_range(start, end)
    places = resolve_states(states)
    file, cached = await load()
    table = state_table(file, measure)
    if missing := [place for place in places if place not in table]:
        raise UpstreamError(f"The New York Fed's file has no {', '.join(missing)} now.")
    chosen = _choose(
        table[places[0]], start, end, default_quarters(places), file.quarter
    )
    about = names.BY_STATE[measure]
    rows = [
        StateDebtRow(period=quarter, state=place, value=table[place].get(quarter))
        for quarter in chosen
        for place in sorted(places, key=lambda p: -(table[p].get(quarter) or 0))
    ]
    warnings = period_warnings(measure, chosen[-1], chosen[0], states=True)
    if measure == "seriously_delinquent" and names.NATION in places:
        warnings.append(names.STATE_NATION)
    if len(places) > len(names.STATES):
        warnings.append(
            "The file has eleven states only, so do not call the first or the last one "
            "the highest or the lowest of the country."
        )
    return StateDebtResult(
        measure=measure,
        units=about.units,
        definition=about.definition,
        rows=rows,
        citation=_citation(file, about.sheet),
        warnings=[*warnings, names.SAMPLE],
        provenance=provenance(file, cached),
    )
