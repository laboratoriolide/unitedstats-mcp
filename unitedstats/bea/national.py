"""National accounts: the API's datasets NIPA and NIUnderlyingDetail."""

import asyncio
import re
from datetime import UTC, datetime
from typing import Literal, NamedTuple

from unitedstats.bea import api, tables
from unitedstats.bea.national_tables import NATIONAL_TABLES
from unitedstats.bea.schemas import (
    LineInfo,
    NationalResult,
    NationalSeries,
    Observation,
    TableInfo,
    TableSearch,
)
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError

NAMES: dict[tables.Frequency, Literal["annual", "quarterly", "monthly"]] = {
    "A": "annual",
    "Q": "quarterly",
    "M": "monthly",
}
# Values per answer, so that it stays readable.
MAX_VALUES = 2_000
# What the numbers are in, by BEA's name for the metric. The scale comes with each row.
METRICS = {
    "Current Dollars": "Dollars",
    "Current Dollars (Period Rate)": "Dollars, not at an annual rate",
    "Chained Dollars": "Chained dollars",
    "Chained Dollars (Period Rate)": "Chained dollars, not at an annual rate",
    "Current Dollar Shares": "Percent",
    "Quantity Contributions": "Percentage points",
    "Price Contributions": "Percentage points",
    "Persons": "Persons",
    "Fisher Price Index": "Index",
    "Fisher Quantity Index": "Index",
    "Fixed Weighted Price Index": "Index",
    "Chained Dollar IPDs": "Index",
}


class Line(NamedTuple):
    line: int
    label: str
    series_code: str
    units: str
    # Period -> what BEA prints: a number, or a code such as (NA).
    values: dict[str, str]


class Table(NamedTuple):
    lines: list[Line]
    notes: api.Notes
    marks: dict[str, set[str]]
    retrieved_at: datetime


def units(metric: str, calculation: str, power: str, frequency: str) -> str:
    """BEA gives a metric ('Current Dollars') and a calculation ('Level')."""
    if calculation.startswith("Percent change"):
        # BEA calls it an annual rate for every frequency, and a year needs no rate.
        return (
            "Percent change from the year before" if frequency == "A" else calculation
        )
    base = METRICS.get(metric, f"{metric}, as the label or the notes say")
    return api.scaled(base, power) + (
        "" if calculation in ("Level", "") else f" ({calculation})"
    )


def _read(reply: api.Reply, frequency: str) -> Table:
    lines: dict[int, Line] = {}
    marks: dict[str, set[str]] = {}
    try:
        for row in api.rows(reply.results, "Data"):
            number = int(row["linenumber"])
            if number not in lines:
                unit = units(
                    row["metric_name"], row["cl_unit"], row["unit_mult"], frequency
                )
                label, code = row["linedescription"], row["seriescode"]
                lines[number] = Line(number, label, code, unit, {})
            lines[number].values[api.period(row["timeperiod"])] = row["datavalue"]
            marks.setdefault(_name(number), set()).update(
                api.marks(row.get("noteref", ""))
            )
    except (KeyError, ValueError):
        raise UpstreamError(api.UNEXPECTED) from None
    if not lines:
        raise NotFound("BEA gave no figures for this request.")
    ordered = [lines[n] for n in sorted(lines)]
    return Table(ordered, api.notes(reply.results), marks, reply.retrieved_at)


def _name(line: int) -> str:
    return f"Line {line}"


async def _ask(table: str, frequency: tables.Frequency, years: str) -> Table:
    reply = await api.call(
        "GetData",
        datasetname=tables.dataset(table),
        TableName=table,
        Frequency=frequency,
        Year=years,
    )
    return await asyncio.to_thread(_read, reply, frequency)


async def load(
    table: str, frequency: tables.Frequency, recent: bool
) -> tuple[Table, bool]:
    """Every line of a table, for the last years or for all, and whether it was kept."""
    if recent:
        last = datetime.now(UTC).year
        years = ",".join(
            str(y) for y in range(last - tables.RECENT_YEARS + 1, last + 1)
        )
        try:
            return await api.load(
                f"{table}|{frequency}|{years}", lambda: _ask(table, frequency, years)
            )
        except NotFound:
            pass  # A table that ended long ago has figures only in its own years.
    try:
        return await api.load(
            f"{table}|{frequency}|ALL", lambda: _ask(table, frequency, "ALL")
        )
    except NotFound as exc:
        raise NotFound(
            f"{exc} If {table} has no {NAMES[frequency]} figures, try another "
            "frequency: A, Q or M."
        ) from None


async def get_lines(table: str) -> TableSearch:
    # Most tables have annual figures. The monthly ones, and a few others, do not.
    title = NATIONAL_TABLES[table]
    order: list[tables.Frequency] = ["M", "Q"] if "Month" in title else ["Q", "A"]
    try:
        data, cached = await load(table, order[0], recent=True)
    except NotFound:
        data, cached = await load(table, order[1], recent=True)
    return TableSearch(
        matches=[TableInfo(table=table, title=title, covers="nation")],
        lines=[LineInfo(line=x.line, label=x.label, units=x.units) for x in data.lines],
        note="Pass the table and the numbers of the lines to bea_get_table.",
        provenance=api.provenance(data.retrieved_at, cached),
    )


async def get_table(
    table: str,
    lines: list[int] | None,
    frequency: tables.Frequency,
    window: tables.Window,
) -> NationalResult:
    table = tables.national(table)
    recent = window.recent(tables.PER_YEAR[frequency])
    data, cached = await load(table, frequency, recent)
    wanted = set(lines or [x.line for x in data.lines])
    if recent and wanted - {x.line for x in data.lines}:
        # A line that ended long ago is only among all the years.
        data, cached = await load(table, frequency, recent=False)
    if missing := sorted(wanted - {x.line for x in data.lines}):
        raise InvalidInput(
            f"{table} has no line {', '.join(map(str, missing[:10]))}. "
            f"bea_search_tables with table={table!r} lists its lines."
        )
    found = [x for x in data.lines if x.line in wanted]

    # Every line covers the same periods, so one that ended early is not passed off as
    # current.
    periods = window.keep({p for x in found for p in x.values})
    name = NAMES[frequency]
    if not periods:
        raise NotFound(f"BEA has no {name} figures in {table} for those years.")
    if (count := len(periods) * len(found)) > MAX_VALUES:
        raise InvalidInput(
            f"That is {count:,} values, and the limit is {MAX_VALUES:,}. Choose `lines` "
            "or fewer periods."
        )
    series = [
        NationalSeries(
            line=x.line,
            label=x.label,
            units=x.units,
            series_code=x.series_code,
            observations=[
                _observation(p, x.values[p]) for p in periods if p in x.values
            ],
        )
        for x in found
    ]
    warnings = [
        f"Line {s.line} ({s.label}) has no figure in those periods."
        for s in series
        if not s.observations
    ]
    dollars = any("dollar" in s.units and "not at an" not in s.units for s in series)
    if frequency != "A" and dollars:
        warnings.append(
            "Unless the title, the units or the notes say otherwise, BEA gives quarterly "
            "and monthly amounts such as GDP and income seasonally adjusted at annual "
            "rates: do not add periods up, and say that the amount is at an annual rate."
        )
    if frequency != "A" and any("annual rate" in s.units for s in series):
        warnings.append(
            "Percent changes at an annual rate say how much it would grow in a year at "
            "that pace. The change over the quarter or month itself is far smaller."
        )
    warnings.append(
        "These are BEA's current estimates. It revises each quarter twice in the months "
        "after the first estimate, and past years every September."
    )
    title = NATIONAL_TABLES[table]
    revised = revised_on(data.notes)
    dated = f"last revised {revised}, " if revised else ""
    return NationalResult(
        table=table,
        title=title,
        frequency=name,
        last_revised=revised,
        series=[s for s in series if s.observations],
        notes=api.notes_on(data.notes, data.marks, [_name(x.line) for x in found]),
        citation=(
            "U.S. Bureau of Economic Analysis, National Income and Product Accounts, "
            f"{title}, {name}, {dated}BEA Data API, retrieved "
            f"{data.retrieved_at:%Y-%m-%d}."
        ),
        warnings=warnings,
        provenance=api.provenance(data.retrieved_at, cached),
    )


def revised_on(notes: api.Notes) -> str | None:
    text = " ".join(text for _, text in notes)
    match = re.search(r"LastRevised:\s*(\w+ \d+, \d{4})", text)
    return match[1] if match else None


def _observation(period: str, text: str) -> Observation:
    value = api.number(text)
    why = api.why_missing(text) if value is None else None
    return Observation(period=period, value=value, missing=why)
