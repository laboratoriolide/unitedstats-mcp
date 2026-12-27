"""State accounts: the API's dataset Regional. One request gives one line of a table for
every state."""

import asyncio
import re
from datetime import datetime
from typing import NamedTuple

from unitedstats.bea import api, tables
from unitedstats.bea.schemas import (
    Area,
    LineInfo,
    StateObservation,
    StateResult,
    TableInfo,
    TableSearch,
)
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError

MAX_VALUES = 2_000


class Lines(NamedTuple):
    labels: dict[int, str]
    retrieved_at: datetime


class Line(NamedTuple):
    units: str
    notes: api.Notes
    # Place -> period -> what BEA prints: a number, or a code such as (NA).
    areas: dict[str, dict[str, str]]
    marks: dict[str, set[str]]
    retrieved_at: datetime


def _label(text: str, table: str) -> str:
    """'[SARPP] RPPs: All items 1/' -> 'RPPs: All items'."""
    text = text.strip().removeprefix(f"[{table}]").strip()
    return re.sub(r"\s+\d+/$", "", text)


def _change(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old <= 0:
        return None
    return round(100 * (new / old - 1), 1)


async def load_lines(table: str) -> tuple[Lines, bool]:
    async def ask() -> Lines:
        reply = await api.call(
            "GetParameterValuesFiltered",
            datasetname="Regional",
            TargetParameter="LineCode",
            TableName=table,
        )
        found = [
            (int(row["key"]), _label(row.get("desc", ""), table))
            for row in api.rows(reply.results, "ParamValue")
            if row.get("key", "").isdigit()
        ]
        if not found:
            raise NotFound(f"BEA lists no lines for {table}.")
        return Lines(dict(sorted(found)), reply.retrieved_at)

    return await api.load(f"{table}|lines", ask)


async def get_lines(table: str) -> TableSearch:
    lines, cached = await load_lines(table)
    info = TableInfo(table=table, title=tables.STATE_TABLES[table], covers="states")
    return TableSearch(
        matches=[info],
        lines=[LineInfo(line=n, label=x, units=None) for n, x in lines.labels.items()],
        note="Pass the table and the number of one line to bea_get_state_data.",
        provenance=api.provenance(lines.retrieved_at, cached),
    )


def _read(reply: api.Reply) -> Line:
    areas: dict[str, dict[str, str]] = {}
    marks: dict[str, set[str]] = {}
    units = ""
    try:
        for row in api.rows(reply.results, "Data"):
            # An asterisk after a name points to a note.
            area = row["geoname"].rstrip(" *")
            values = areas.setdefault(area, {})
            values[api.period(row["timeperiod"])] = row["datavalue"]
            marks.setdefault(area, set()).update(api.marks(row.get("noteref", "")))
            units = units or api.scaled(row["cl_unit"], row["unit_mult"])
    except KeyError:
        raise UpstreamError(api.UNEXPECTED) from None
    if not areas:
        raise NotFound("BEA gave no figures for this request.")
    return Line(units, api.notes(reply.results), areas, marks, reply.retrieved_at)


async def load(table: str, line: int, recent: bool) -> tuple[Line, bool]:
    async def ask(years: str) -> Line:
        reply = await api.call(
            "GetData",
            datasetname="Regional",
            TableName=table,
            LineCode=str(line),
            GeoFips="STATE",
            Year=years,
        )
        return await asyncio.to_thread(_read, reply)

    if recent:
        try:
            years = f"LAST{tables.RECENT_YEARS}"
            return await api.load(f"{table}|{line}|{years}", lambda: ask(years))
        except NotFound:
            pass
    return await api.load(f"{table}|{line}|ALL", lambda: ask("ALL"))


async def label_of(table: str, line: int) -> str:
    """Known before the figures are asked for, because each refusal counts."""
    labels = (await load_lines(table))[0].labels
    if line not in labels:
        raise InvalidInput(
            f"{table} has no line {line}. bea_search_tables with table={table!r} lists "
            "its lines."
        )
    return labels[line]


async def get_states(
    table: str,
    line: int,
    states: list[str] | None,
    window: tables.Window,
    percent_change: bool,
) -> StateResult:
    wanted = tables.areas(states)
    table = tables.state(table)
    label = await label_of(table, line)
    quarterly = table.startswith("SQ")
    data, cached = await load(table, line, window.recent(4 if quarterly else 1))
    if percent_change and data.units.lower().startswith("percent"):
        raise InvalidInput(f"Line {line} of {table} is already a change or a share.")

    every = sorted({p for values in data.areas.values() for p in values})
    kept = window.keep(set(every))
    if not kept:
        raise NotFound(f"{table} has no figures for those years.")
    names = wanted or [n for n in (tables.NATION, *tables.STATES) if n in data.areas]
    if (count := len(names) * len(kept)) > MAX_VALUES:
        raise InvalidInput(
            f"That is {count:,} values, and the limit is {MAX_VALUES:,}. Choose `states` "
            "or fewer periods."
        )
    before = dict(zip(every[1:], every, strict=False))
    areas = [
        Area(
            area=name,
            observations=[
                _observation(data.areas[name], p, before.get(p), percent_change)
                for p in kept
            ],
        )
        for name in names
        if name in data.areas
    ]
    if not areas:
        raise NotFound(f"{table} has no figures for {', '.join(names)}.")
    if wanted is None:
        areas.sort(key=_rank)

    title = tables.STATE_TABLES[table]
    updated = next((t for _, t in data.notes if t.startswith("Last updated:")), "")
    updated = updated.removeprefix("Last updated:").strip()
    day = updated.partition("--")[0].strip(" .")
    dated = f"last updated {day}, " if day else ""
    return StateResult(
        table=table,
        title=title,
        line=line,
        label=label,
        units=data.units,
        last_updated=updated or None,
        areas=areas,
        notes=api.notes_on(
            [n for n in data.notes if not n[1].startswith("Last updated:")],
            data.marks,
            [a.area for a in areas],
        ),
        citation=(
            f"U.S. Bureau of Economic Analysis, Regional Economic Accounts, {table}: "
            f"{title}, line {line} ({label}), {dated}BEA Data API, retrieved "
            f"{data.retrieved_at:%Y-%m-%d}."
        ),
        warnings=[
            f"{table} has no figures for {n}." for n in names if n not in data.areas
        ]
        + warnings(table, data.units, len(kept) > 1, percent_change),
        provenance=api.provenance(data.retrieved_at, cached),
    )


def _observation(
    values: dict[str, str], period: str, before: str | None, percent_change: bool
) -> StateObservation:
    text = values.get(period, "")
    value = api.number(text)
    change = None
    if percent_change and before:
        change = _change(value, api.number(values.get(before, "")))
    why = api.why_missing(text) if value is None else None
    return StateObservation(
        period=period, value=value, missing=why, percent_change=change
    )


def _rank(area: Area) -> tuple[bool, bool, float]:
    """The nation first, then from the highest, and last those without a figure."""
    value = area.observations[0].value
    return area.area != tables.NATION, value is None, -(value or 0)


def warnings(table: str, units: str, several: bool, changes: bool) -> list[str]:
    quarterly = table.startswith("SQ")
    texts = []
    if table == "SARPP" and (several or changes):
        texts.append(
            "Each year's price parities are relative to that year's US average, so a "
            "change between years is not inflation. For that use SAIRPD."
        )
    if quarterly and "dollars" in units.lower():
        texts.append(
            "BEA gives quarterly amounts in dollars, such as state GDP and income, "
            "seasonally adjusted at annual rates: do not add quarters up."
        )
    if changes:
        texts.append(
            "percent_change is computed by UnitedStats from BEA's values, so say that it "
            "is computed."
            + (
                " It is the change over one quarter, not the annual rate of BEA's "
                "headlines."
                if quarterly
                else ""
            )
        )
    return texts
