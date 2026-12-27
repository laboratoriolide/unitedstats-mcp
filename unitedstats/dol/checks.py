"""Reads weekly claims again for check_answer."""

from datetime import date
from typing import get_args

from unitedstats.answer_check.reading import pick, read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.errors import InvalidInput
from unitedstats.core.models import Provenance
from unitedstats.dol import claims, release, reports
from unitedstats.dol.claims import INITIAL, INSURED, NOT_THE_RATE, RATE, RankBy
from unitedstats.dol.constants import NATION
from unitedstats.dol.release import WEEK, Release

FORM = "'initial_claims/United States' or 'initial_claims/Texas'"
UNITS = {INITIAL: "Claims", INSURED: "Claims", RATE: "Percent"}
AVERAGE = "_4_week_average"


def _nation(name: str, read: Release) -> dict[date, float | None]:
    """The adjusted weeks, or the few that the release gives unadjusted."""
    field = {INITIAL: "initial", INSURED: "insured", RATE: "rate"}
    measure = name.removesuffix("-nsa").removesuffix(AVERAGE)
    found = read.unadjusted if name.endswith("-nsa") else read.nation
    ending = "_average" if AVERAGE in name else ""
    return {d: getattr(week, field[measure] + ending) for d, week in found.items()}


async def _read(series_id: str, wanted: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    name, place = split_id(series_id, 2, FORM)
    nation = place.lower() in ("us", "usa", "u.s.", NATION.lower())
    released = await (release.load() if nation else claims.load_release())
    read = released[0] if released else None
    sources = [claims.provenance(*released)] if released else []
    values: dict[date, float | None]
    if nation:
        assert read is not None  # its load raises
        averages = [INITIAL + AVERAGE, INSURED + AVERAGE]
        options = [*UNITS, *averages, *(f"{measure}-nsa" for measure in UNITS)]
        name = pick(name, options, "measure of the national claims")
        values = _nation(name, read)
        newest = read.newest if name.startswith(INITIAL) else read.newest - WEEK
        early = {newest}
    else:
        # A state has no adjusted figures, so its measure can go without the ending.
        name = pick(name.removesuffix("-nsa"), get_args(RankBy), "measure of a state")
        names = claims.resolve_states([place])
        if len(names) > 1:
            raise InvalidInput(f"Give one state, not {place!r}.")
        place = names[0]
        filed, filed_cached = await reports.load()
        sources.append(claims.provenance(filed, filed_cached))
        days = set(filed.states[place])
        if read:
            days |= {read.newest, read.newest - WEEK}
        rows = {day: claims.state_row(place, day, filed, read) for day in days}
        values = {day: getattr(row, name) for day, row in rows.items()}
        early = {day for day, row in rows.items() if name in row.advance}
    adjusted = nation and not name.endswith("-nsa")
    series = ReadSeries(
        {
            f"{day}": ReadObservation(value, preliminary=day in early)
            for day, value in values.items()
            if value is not None
        },
        units=UNITS[name.removesuffix("-nsa").removesuffix(AVERAGE)],
        seasonally_adjusted=adjusted,
        adjusted_twin=f"{name.removesuffix('-nsa')}/{NATION}"
        if nation and not adjusted
        else None,
        place=NATION if nation else place,
        yearly="unknown",
        note=NOT_THE_RATE if RATE in name else None,
        weekly=True,
    )
    return series, sources


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    return await read_each(wanted, _read)
