"""Reads EIA figures again for check_answer, with the person's own key."""

from collections.abc import Callable
from typing import cast

from unitedstats.answer_check.periods import parts
from unitedstats.answer_check.reading import pick, read_each
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core import keys
from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.eia.constants import KEY, MEASURES, Frequency, Measure, MeasureName
from unitedstats.eia.energy import fetch, is_known, provenance, resolve

FORM = "'measure/category/place', such as 'electricity_price/residential/Texas'"
KINDS: dict[str, tuple[Frequency, ...]] = {
    "A": ("annual",),
    "Q": ("quarterly",),
    "M": ("monthly",),
    "D": ("daily", "weekly"),
}


def _split(series_id: str) -> tuple[MeasureName, str | None, str]:
    """The parts of an ID. The category is left out in a measure that has none."""
    first, *rest = [part.strip() for part in series_id.split("/")]
    name = cast(MeasureName, pick(first, MEASURES, "EIA measure"))
    categories = MEASURES[name].categories
    if len(rest) != (2 if categories else 1):
        raise InvalidInput(
            f"{series_id!r} is not a series_id. Write it as {FORM}. "
            + (f"The categories are {', '.join(categories)}." if categories else "")
        )
    kind = pick(rest[0], categories, f"category of {name}") if categories else None
    return name, kind, rest[-1]


def _frequencies(measure: Measure, periods: set[str]) -> list[Frequency]:
    """The ones that have the cited periods, or the usual one."""
    found = []
    for kind in sorted({parts(period).kind for period in periods}):
        known = [f for f in KINDS.get(kind, ()) if f in measure.frequencies]
        # A week goes by its day, so a day is a week's if there are no daily figures.
        found += known[:1]
    return found or [measure.frequencies[0]]


async def _read(series_id: str, wanted: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    name, kind, place = _split(series_id)
    measure = MEASURES[name]
    observations: dict[str, ReadObservation] = {}
    sources = []
    units: str | None = measure.units
    area = place
    convert: Callable[[float], float] = float
    # An answer may write "18.64 cents", which check_answer reads as dollars.
    if name == "electricity_price":
        units, convert = "dollars per kilowatthour", lambda value: round(value / 100, 6)
    for frequency in _frequencies(measure, wanted.periods):
        years = [parts(period).year for period in wanted.periods]
        # The year before too, for a change.
        start = str(min(years) - 1) if years else None
        request = resolve(name, [place], [kind] if kind else None, frequency, start)
        if len(request.chosen) > 1:
            raise InvalidInput(f"Name one place, not {place!r}.")
        figures, written, _, answer = await fetch(request)
        ((area, _), periods) = next(iter(figures.items()))
        if not is_known(written, measure):
            units, convert = written or None, float
        observations |= {
            period: ReadObservation(None if value is None else convert(value))
            for period, value in periods.items()
        }
        sources.append(provenance(answer))
    if not observations:
        raise NotFound(f"EIA has no figures of {series_id!r} for these dates.")
    category = f", {kind.replace('_', ' ')}" if kind else ""
    found = ReadSeries(
        observations,
        units=units,
        place=area,
        title=f"{measure.title}{category}",
        # EIA has its own figure for each year, which is not always the mean or the sum.
        yearly="unknown",
        note=measure.notes[0],
    )
    return found, sources


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    if not keys.has(KEY):
        key = keys.KEYS[KEY]
        why = (
            f"To check EIA figures, this server needs your own free key from the "
            f"{key.agency}, in {KEY}: {key.signup}"
        )
        return Reading({}, [], {}, dict.fromkeys(wanted, why))
    return await read_each(wanted, _read)
