"""Reads BEA figures again for check_answer."""

import re

from unitedstats.answer_check.periods import parts
from unitedstats.answer_check.reading import read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.bea import api, national, regional, tables
from unitedstats.bea.national_tables import NATIONAL_TABLES
from unitedstats.core.errors import InvalidInput
from unitedstats.core.models import Provenance

FORM = "'national/T10101/1' or 'state/SARPP/1/California'"
RATE_NOTE = (
    "Its quarters and months are at annual rates. BEA's own percent changes are in "
    "other tables, such as T10101 for GDP, and are annual rates too."
)


def _line(text: str) -> int:
    if not re.fullmatch(r"\d{1,4}", text):
        raise InvalidInput(f"{text[:40]!r} is not the number of a line. Write {FORM}.")
    return int(text)


def _adjusted(text: str) -> bool | None:
    """What the title and the notes say about the seasons, if they say it."""
    if re.search(r"not seasonally adjusted", text, re.IGNORECASE):
        return False
    return True if re.search(r"seasonally adjusted", text, re.IGNORECASE) else None


def _first(periods: set[str]) -> int:
    """The year before the first one cited, for its changes."""
    return min(parts(period).year for period in periods) - 1


def _frequency(period: str) -> tables.Frequency:
    if "Q" in period:
        return "Q"
    return "M" if re.fullmatch(r"\d{4}-\d\d", period) else "A"


async def _national(
    table: str, line: int, periods: set[str]
) -> tuple[ReadSeries, list[Provenance]]:
    table = tables.national(table)
    observations: dict[str, ReadObservation] = {}
    found = None
    for frequency in sorted({_frequency(p) for p in periods}):
        window = tables.window(1, _first(periods), None)
        recent = window.recent(tables.PER_YEAR[frequency])
        data, cached = await national.load(table, frequency, recent)
        found = next((x for x in data.lines if x.line == line), None)
        if found is None:
            raise InvalidInput(f"{table} has no line {line}.")
        observations |= {
            period: ReadObservation(api.number(text))
            for period, text in found.values.items()
        }
    assert found is not None
    text = " ".join([NATIONAL_TABLES[table], *(text for _, text in data.notes)])
    level = "dollar" in found.units and frequency != "A"
    series = ReadSeries(
        observations,
        units=found.units,
        seasonally_adjusted=_adjusted(text),
        place=tables.NATION,
        title=f"{found.label}, {NATIONAL_TABLES[table]}",
        yearly="unknown",
        note=RATE_NOTE if level else None,
    )
    return series, [api.provenance(data.retrieved_at, cached)]


async def _state(
    table: str, line: int, place: str, periods: set[str]
) -> tuple[ReadSeries, list[Provenance]]:
    [name] = tables.areas([place]) or [tables.NATION]
    table = tables.state(table)
    label = await regional.label_of(table, line)
    quarterly = table.startswith("SQ")
    window = tables.window(1, _first(periods), None)
    data, cached = await regional.load(
        table, line, window.recent(4 if quarterly else 1)
    )
    if name not in data.areas:
        raise InvalidInput(f"{table} has no figures for {name}.")
    series = ReadSeries(
        {
            period: ReadObservation(api.number(text))
            for period, text in data.areas[name].items()
        },
        units=data.units,
        seasonally_adjusted=True if quarterly else None,
        place=name,
        title=f"{label}, {tables.STATE_TABLES[table]}",
        yearly="unknown",
        note=RATE_NOTE if quarterly and "dollar" in data.units.lower() else None,
    )
    return series, [api.provenance(data.retrieved_at, cached)]


async def _read(series_id: str, wanted: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    if series_id.lower().startswith("national/"):
        _, table, line = split_id(series_id, 3, FORM)
        return await _national(table, _line(line), wanted.periods)
    kind, table, line, place = split_id(series_id, 4, FORM)
    if kind.lower() != "state":
        raise InvalidInput(f"{series_id!r} is not a series_id. Write it as {FORM}.")
    return await _state(table, _line(line), place, wanted.periods)


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    api.require_key()
    return await read_each(wanted, _read)
