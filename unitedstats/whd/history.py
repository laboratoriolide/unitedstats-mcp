"""Past minimum wages: federal by date since 1938, and by state and year since 1968."""

import re
from datetime import datetime
from itertools import groupby
from typing import Literal, NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.whd.constants import (
    FEDERAL_PAGE,
    FEW_PLACES,
    HISTORY_PAGE,
    MAX_ROWS,
    NATION,
    NOT_IN_HISTORY,
    PLACES,
    TYPING_ERRORS,
    WRONG_CELLS,
    WRONG_FEDERAL,
)
from unitedstats.whd.current import LEGAL, cite, resolve
from unitedstats.whd.pages import (
    HIGHEST,
    Page,
    broken,
    check_places,
    load,
    place_named,
    provenance,
)
from unitedstats.whd.schemas import FederalChange, HistoryResult, HistoryRow

NOMINAL = (
    "Dollars of each year, not adjusted for inflation. calc_real_values does that with "
    "source 'whd' and series_id 'federal' or 'history/<state>'."
)
JANUARY = (
    "A state's rate is the one on January 1 (February in 1968 and 1972), so a change "
    "later in a year shows in the next. The page does not always keep to this: Florida "
    "for 2021 has the $10.00 of September 30. Give the year, not a date."
)
ONE_RATE = (
    "The page gives the basic rate. Where a state has several, by region or size of "
    "employer, some years have only one: New York's leaves out New York City."
)
NO_LAW = (
    "'...' means that the state had no minimum wage of its own. There, and where the "
    "state's was lower, the federal rate applied to the workers it covers."
)
WITHHELD = (
    "The page prints {} for {} {}, which does not fit the years around it. It is left "
    "out as a likely misprint."
)
CODE = r"[(\[][a-z0-9 ,]+[)\]]"
CELL = re.compile(
    r"\$?(\d{0,2}\.\d\d)(?: ?[-\N{EN DASH}/&] ?\$?(\d{0,2}\.\d\d))?(?:/(wk|day))?"
    rf" ?((?:{CODE})*)"
)
PER: dict[str | None, Literal["hour", "day", "week"]] = {
    None: "hour", "day": "day", "wk": "week",
}  # fmt: skip
# Where a key begins, among the notes under the tables.
KEY = re.compile(r"(?:^| )[(\[]([a-z]\d?)[)\]] ?- ")
NO_RATE = ("...", "NA", "N.A.")


class Wage(NamedTuple):
    lowest: float | None
    highest: float | None
    per: Literal["hour", "day", "week"] | None
    codes: tuple[str, ...]
    printed: str
    withheld: bool = False


class States(NamedTuple):
    page: Page
    wages: dict[str, dict[int, Wage]]  # place, with the nation's, then year
    codes: dict[str, str]


class Federal(NamedTuple):
    page: Page
    changes: list[FederalChange]


def read_cell(url: str, place: str, year: int, printed: str) -> Wage:
    if printed in NO_RATE:
        return Wage(None, None, None, (), printed)
    if WRONG_CELLS.get((place, year)) == printed:
        return Wage(None, None, None, (), printed, withheld=True)
    match = CELL.fullmatch(TYPING_ERRORS.get(printed, printed))
    if not match:
        raise broken(url, f"{place} for {year} reads {printed!r}")
    first, second = float(match[1]), float(match[2] or match[1])
    if not first <= second < HIGHEST:
        first, second = second, first
    codes = tuple(re.findall(r"[a-z]\d?", match[4]))
    return Wage(first, second, PER[match[3]], codes, printed)


def parse_states(page: Page) -> States:
    expected = {NATION, *PLACES} - NOT_IN_HISTORY
    wages: dict[str, dict[int, Wage]] = {name: {} for name in expected}
    for table in page.tables:
        head, *rows = table.rows
        years = [re.fullmatch(r"(\d{4})(?: \(a\))?", cell.text) for cell in head[1:]]
        if "changes by state" not in table.caption or not all(years):
            raise broken(page.url, f"a table is headed {table.caption!r}")
        found = set()
        for row in rows:
            name = place_named(row[0].text)
            if name not in expected or name in found or len(row) != len(head):
                raise broken(page.url, f"there is a row of {row[0].text!r}")
            found.add(name)
            for match, cell in zip(years, row[1:], strict=True):
                assert match
                year = int(match[1])
                if year in wages[name]:
                    raise broken(page.url, f"{year} is there twice")
                wages[name][year] = read_cell(page.url, name, year, cell.text)
        check_places(page.url, found, expected)
    if not wages[NATION] or any(w.highest is None for w in wages[NATION].values()):
        raise broken(page.url, "it lacks a federal rate")
    codes: dict[str, str] = {}
    for block in page.blocks:
        parts = KEY.split(block.text)
        codes |= dict(zip(parts[1::2], map(str.strip, parts[2::2]), strict=True))
    used = {c for years in wages.values() for w in years.values() for c in w.codes}
    if used - set(codes):
        raise broken(
            page.url, f"nothing explains {', '.join(sorted(used - set(codes)))}"
        )
    return States(page, wages, codes)


def parse_federal(page: Page) -> Federal:
    if len(page.tables) != 1:
        raise broken(page.url, "it does not have one table")
    head, *rows = page.tables[0].rows
    if [cell.text for cell in head][:2] != ["Effective Date", "1938 Act"]:
        raise broken(page.url, f"the columns are {[cell.text for cell in head]}")
    changes = []
    for row in rows:
        day, first, *others = (cell.text for cell in row)
        try:
            effective = (
                f"{datetime.strptime(day.replace('.', ''), '%b %d, %Y'):%Y-%m-%d}"
            )
        except ValueError as exc:
            raise broken(page.url, f"a date reads {day!r}") from exc
        match = re.fullmatch(
            r"\$(\d+\.\d\d)(?: for all covered, nonexempt workers)?", first
        )
        if len(others) != 2 or (first and not match) or not (first or any(others)):
            raise broken(page.url, f"the row of {day} reads {first!r}")
        names = ("1961 amendments", "1966 and later amendments")
        differing = [
            f"{name}: {text}"
            for name, text in zip(names, others, strict=True)
            if text and text != first and (effective, text) != WRONG_FEDERAL
        ]
        if (effective, others[1]) == WRONG_FEDERAL:
            differing.append(WITHHELD.format("$1.00", "nonfarm jobs in", effective))
        changes.append(
            FederalChange(
                effective_date=effective,
                rate=float(match[1]) if match else None,
                other_groups="; ".join(differing) or None,
            )
        )
    dates = [change.effective_date for change in changes]
    if not dates or dates != sorted(set(dates)):
        raise broken(page.url, "the dates are not in order")
    return Federal(page, changes)


def in_force(federal: Federal, day: str) -> FederalChange | None:
    """The change that set the headline rate of a day, written as '2009-07-24'."""
    until = [c for c in federal.changes if c.rate and c.effective_date <= day]
    return until[-1] if until else None


async def read_federal() -> Federal:
    return parse_federal(await load(FEDERAL_PAGE, dated=False))


async def read_states() -> States:
    return parse_states(await load(HISTORY_PAGE))


def _rows(name: str, years: list[int], states: States) -> list[HistoryRow]:
    return [
        HistoryRow(
            place=name,
            year=year,
            lowest=wage.lowest,
            highest=wage.highest,
            per=wage.per,
            printed=wage.printed,
            federal_rate=states.wages[NATION][year].highest or 0,
        )
        for year in years
        for wage in [states.wages[name][year]]
    ]


async def get_history(
    places: list[str] | None, start_year: int | None, end_year: int | None
) -> HistoryResult:
    names = resolve(places or [NATION])
    if left_out := NOT_IN_HISTORY & set(names):
        if len(names) <= FEW_PLACES:
            raise InvalidInput(
                f"The Division's history leaves out {' and '.join(sorted(left_out))}."
            )
        names = [name for name in names if name not in NOT_IN_HISTORY]
    if start_year and end_year and start_year > end_year:
        raise InvalidInput("start_year is after end_year.")
    first, last = start_year or 0, end_year or 9999
    others = [name for name in names if name != NATION]
    if not others:
        federal = await read_federal()
        before = in_force(federal, f"{first:04d}-01-01")
        changes = [
            change
            for change in federal.changes
            if first <= int(change.effective_date[:4]) <= last or change is before
        ]
        if not changes:
            raise NotFound("The federal minimum wage starts on October 24, 1938.")
        notes = [
            f"A rate lasts until the next one. The last here, of "
            f"{changes[-1].effective_date}, "
            + (
                "is the newest on the Division's chart."
                if changes[-1] == federal.changes[-1]
                else "was followed by others."
            ),
            NOMINAL,
            LEGAL,
        ]
        return HistoryResult(
            federal_changes=changes,
            rows=[],
            codes={},
            page_updated=None,
            citation=cite("History of Federal Minimum Wage Rates", federal.page),
            warnings=notes,
            provenance=[provenance(federal.page)],
        )
    states = await read_states()
    covered = sorted(states.wages[NATION], reverse=True)
    years = [year for year in covered if first <= year <= last]
    if len(others) > FEW_PLACES and not start_year:
        years = years[:1]
    if not years:
        raise NotFound(
            f"The Division's history by state has {covered[-1]} to {covered[0]}, with "
            "gaps before 2000. For today's rates use whd_get_minimum_wages."
        )
    if (size := len(years) * len(others)) > MAX_ROWS:
        raise InvalidInput(
            f"That is {size:,} rows, and the limit is {MAX_ROWS}. Ask for fewer states "
            "or years."
        )
    rows = [row for name in others for row in _rows(name, years, states)]
    used = {c for name in others for y in years for c in states.wages[name][y].codes}
    warnings = [NOMINAL, JANUARY, ONE_RATE, LEGAL]
    if any(
        row.highest is None or (row.per == "hour" and row.highest < row.federal_rate)
        for row in rows
    ):
        warnings.append(NO_LAW)
    if last > covered[0]:
        warnings.append(
            f"The page was revised in {states.page.updated} and ends in {covered[0]}. "
            f"It has nothing for the years from {covered[0] + 1} on: say so. "
            "whd_get_minimum_wages has the rates in force now."
        )
    if min(years) < 2000:
        warnings.append(
            "The page has no figures for these years: "
            f"{_gaps(covered, min(years), max(years))}."
        )
    warnings += [
        WITHHELD.format(row.printed, row.place, row.year)
        for row in rows
        if states.wages[row.place][row.year].withheld
    ]
    return HistoryResult(
        federal_changes=[],
        rows=rows,
        codes={code: states.codes[code] for code in sorted(used)},
        page_updated=states.page.updated,
        citation=cite("Changes in Basic Minimum Wages Under State Law", states.page),
        warnings=warnings,
        provenance=[provenance(states.page)],
    )


def _gaps(covered: list[int], first: int, last: int) -> str:
    """'1969, 1971, 1973-1975' for the years between two that the page leaves out."""
    missing = [year for year in range(first, last) if year not in covered]
    spans = []
    for _, group in groupby(enumerate(missing), lambda pair: pair[1] - pair[0]):
        years = [year for _, year in group]
        spans.append(f"{years[0]}-{years[-1]}" if len(years) > 1 else f"{years[0]}")
    return ", ".join(spans) or "none"
