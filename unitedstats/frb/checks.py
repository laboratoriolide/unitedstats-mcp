"""Reads Federal Reserve Board series again for check_answer."""

import re

from unitedstats.answer_check.reading import read_each
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.models import Provenance
from unitedstats.frb import client, wealth
from unitedstats.frb.parse import Series


def _averages(name: str) -> list[str]:
    """The Board's own averages of a month and a year of a market rate."""
    if client.release_of(name) == "H15":
        stem = name.rpartition(".")[0]
        return [f"{stem}.M", f"{stem}.A"]
    # H.10 has the letter in the middle, and names the bolivar by the day VES.
    stem = name.replace(".VES", ".VE")
    return [re.sub(r"_N\.[BMA]", f"_N.{letter}", stem) for letter in "MA"]


def _note(name: str, wanted: Wanted) -> str | None:
    if wanted.changes and client.has_breaks(name):
        return client.BREAKS
    if wanted.changes and client.has_m1_break(name):
        return client.M1_BREAK
    return client.DIRECTION if name.startswith("RXI") else None


def _adjusted_twin(name: str, release: dict[str, Series]) -> str | None:
    """G.17 writes .S for .N, and G.19 and H.6 drop the _N."""
    if client.release_of(name) == "G17":
        twin = re.sub(r"\.N(?=\.|$)", ".S", name)
    else:
        twin = name.replace("_N.", ".")
    found = release.get(twin) if twin != name else None
    return twin if found and found.seasonally_adjusted else None


async def _wealth(series_id: str) -> tuple[ReadSeries, list[Provenance]]:
    by, _, _, _ = wealth.split_series(series_id)
    loaded, cached = await wealth.load()
    found = wealth.read_table(loaded.tables[by], series_id)
    series = ReadSeries(
        {p: ReadObservation(v) for p, v in found.values.items()},
        units=found.units,
        seasonally_adjusted=False,
        place="United States",
        title=found.title,
        note=wealth.WARNINGS[0],
    )
    return series, [wealth.provenance(loaded, cached)]


async def _read(series_id: str, wanted: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    if "/" in series_id:
        return await _wealth(series_id)
    name = series_id.strip().upper()
    release, provenance = await client.read_whole(name)
    found = release[name]
    published = found.published()
    if client.release_of(name) in ("H15", "H10"):
        # A daily rate cited for a month or a year is the Board's own average, which
        # counts days and so differs from an average of months.
        for average in _averages(name):
            if average in release:
                published = release[average].published() | published
    series = ReadSeries(
        {period: ReadObservation(value) for period, value in published.items()},
        units=found.units,
        seasonally_adjusted=found.seasonally_adjusted,
        adjusted_twin=(
            _adjusted_twin(name, release)
            if found.seasonally_adjusted is False
            else None
        ),
        place="United States",
        # The Board's own yearly G.17 figures are averages. In G.19 a year is not.
        yearly="average" if client.release_of(name) == "G17" else None,
        note=_note(name, wanted),
    )
    return series, [provenance]


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    return await read_each(wanted, _read)
