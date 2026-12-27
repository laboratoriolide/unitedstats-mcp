"""The chosen series of EIA, by place and period."""

import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import product
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.eia import files
from unitedstats.eia.constants import (
    LICENCE,
    MEASURES,
    NATION,
    NOTICE,
    SPANS,
    STORAGE_REGIONS,
    Frequency,
    Measure,
    MeasureName,
)
from unitedstats.eia.files import File
from unitedstats.eia.schemas import EnergyResult, EnergySeries, Observation
from unitedstats.irs.constants import POSTAL
from unitedstats.irs.constants import STATES as NAMES

ALL_STATES = "all states"
NATIONS = {"us", "usa", "u.s.", "united states", "national", "nation"}
PERIOD = re.compile(
    r"(?P<year>\d{4})(?:-(?P<month>0[1-9]|1[0-2])(?:-(?P<day>\d\d))?)?",
    re.ASCII,
)
NO_SALES = (
    "EIA writes a price of 0 where a group had no customers. It is shown as missing."
)

# Found on 2026-12-26 by adding up the months in EIA's two files.
MONTHS_DIFFER = (
    "In some states the months of 2011 to 2022 do not add up to EIA's figure for the "
    "year: by 1% for all fuels in Ohio, and by up to 5% for one fuel. For a year, ask "
    "for annual figures."
)


class Request(NamedTuple):
    name: MeasureName
    measure: Measure
    frequency: Frequency
    # Where each place and category is in the files.
    chosen: dict[str, tuple[str, str | None]]
    start: str | None
    end: str | None
    # How many of the newest periods to give, or None if the caller chose the dates.
    newest: int | None

    @property
    def categories(self) -> list[str]:
        return list(dict.fromkeys(kind for _, kind in self.chosen.values() if kind))

    @property
    def years(self) -> tuple[int, int]:
        last = int(self.end[:4]) if self.end else datetime.now(UTC).year
        return int(self.start[:4]) if self.start else self.measure.since, last


def _place(text: str, name: MeasureName, measure: Measure) -> list[str]:
    given = " ".join(text.split())
    plain = given.lower()
    states = [place for place in measure.places if place in POSTAL]
    if plain == ALL_STATES and len(states) > 1:
        return states
    if plain in NATIONS:
        return ["United States"]
    if given.upper() in NAMES:
        given = NAMES[given.upper()]
    known = {place.lower(): place for place in measure.places}
    if given.lower() not in known:
        raise InvalidInput(f"EIA has no {name} for {text[:80]!r}. {_known(measure)}")
    return [known[given.lower()]]


def _known(measure: Measure) -> str:
    """The places it has, in few words."""
    states = [place for place in measure.places if place in POSTAL]
    others = [place for place in measure.places if place not in POSTAL]
    if len(states) == len(POSTAL):
        return f"Use a state, '{ALL_STATES}', or: {', '.join(others)}."
    return f"It has: {', '.join([*others, *states])}."


def write(text: str | None, frequency: Frequency, last: bool) -> str | None:
    """'2025' as the first or last period of that year: '2025-01', '2025-12-31'..."""
    if text is None:
        return None
    match = PERIOD.fullmatch(text.strip().upper())
    if not match:
        raise InvalidInput(
            f"{text[:40]!r} is not a period. Write it like '2025', '2025-08' or "
            "'2025-08-31'."
        )
    year, month = int(match["year"]), int(match["month"] or 0)
    month = month or (12 if last else 1)
    try:
        day = date(year, month, int(match["day"] or 1))
        if last and not match["day"]:
            day = (day + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    except (ValueError, OverflowError):
        raise InvalidInput(f"{text!r} is not a real date.") from None
    return {
        "daily": f"{day}",
        "weekly": f"{day}",
        "monthly": f"{day:%Y-%m}",
        "annual": f"{year}",
    }[frequency]


def resolve(
    name: MeasureName,
    places: Sequence[str] | None = None,
    categories: Sequence[str] | None = None,
    frequency: Frequency | None = None,
    start: str | None = None,
    end: str | None = None,
) -> Request:
    measure = MEASURES[name]
    frequency = frequency or measure.frequencies[0]
    if frequency not in measure.frequencies:
        raise InvalidInput(
            f"EIA has no {frequency} {name}. Use: {', '.join(measure.frequencies)}."
        )
    places = ["US"] if places is None else places
    if not places:
        raise InvalidInput("Name at least one place, such as 'US'.")
    areas = list(
        dict.fromkeys(p for text in places for p in _place(text, name, measure))
    )
    kinds: list[str | None] = [None]
    if measure.categories:
        kinds = list(dict.fromkeys(categories or measure.usual))
        if unknown := [kind for kind in kinds if kind not in measure.categories]:
            raise InvalidInput(
                f"{name} has no category {str(unknown[0])[:80]!r}. Use: "
                f"{', '.join(measure.categories)}."
            )
    elif categories:
        raise InvalidInput(f"{name} has no categories: leave `categories` out.")
    chosen: dict[str, tuple[str, str | None]] = {}
    for area, kind in product(areas, kinds):
        code = measure.categories[kind].code if kind else ""
        key = measure.key.format(place=measure.places[area], category=code)
        chosen[key] = (area, kind)
    first, last = write(start, frequency, False), write(end, frequency, True)
    if first and last and first > last:
        raise InvalidInput(f"The start, {start}, is after the end, {end}.")
    newest = None
    if not (first or last):
        span = SPANS[frequency]
        newest = span.periods
        since = datetime.now(UTC).date() - timedelta(days=span.days)
        first = write(f"{since}", frequency, False)
    return Request(name, measure, frequency, chosen, first, last, newest)


class Found(NamedTuple):
    # By place and category, from old to new.
    figures: dict[tuple[str, str | None], dict[str, float | None]]
    files: list[File]
    preliminary_from: str | None
    # Whether a price of 0 was read as missing.
    no_sales: bool


async def fetch(request: Request) -> Found:
    measure = request.measure
    found = await files.load(
        measure, request.frequency, request.categories, *request.years
    )
    figures = {}
    no_sales = False
    for key, label in request.chosen.items():
        periods: dict[str, float | None] = {}
        for file in found:
            periods |= file.contents.figures.get(key, {})
        periods = {
            period: periods[period]
            for period in sorted(periods)
            if (request.start or "") <= period <= (request.end or "9")
        }
        if request.name == "electricity_price":
            no_sales = no_sales or 0 in periods.values()
            # The national price has six decimals more than EIA publishes elsewhere.
            periods = {p: round(v, 2) if v else None for p, v in periods.items()}
        elif measure.scale != 1:
            periods = {
                p: None if v is None else round(v / measure.scale, 3)
                for p, v in periods.items()
            }
        while periods and periods[last := max(periods)] is None:
            # A file has a row for a date as soon as one of its series does.
            del periods[last]
        figures[label] = periods
    starts = [f.contents.preliminary_from for f in found if f.contents.preliminary_from]
    return Found(figures, found, min(starts, default=None), no_sales)


def provenance(found: Found) -> Provenance:
    return Provenance(
        source="eia-files",
        url=" ".join(dict.fromkeys(file.url for file in found.files)),
        queried_at=min(file.retrieved_at for file in found.files),
        cached=all(file.cached for file in found.files),
        licence=LICENCE,
        notice=NOTICE,
    )


async def get_energy(request: Request) -> EnergyResult:
    found = await fetch(request)
    measure, figures = request.measure, found.figures
    if not any(figures.values()):
        raise NotFound(
            f"EIA has no {request.frequency} {request.name} for these places and dates. "
            f"Its figures start in {measure.since} or later."
        )
    if request.newest:
        kept = sorted({p for periods in figures.values() for p in periods})
        kept = kept[-request.newest :]
        figures = {
            label: {p: v for p, v in periods.items() if p in kept}
            for label, periods in figures.items()
        }
    periods = {p for each in figures.values() for p in each}
    warnings = list(measure.notes)
    if absent := [
        ", ".join(filter(None, label)) for label, each in figures.items() if not each
    ]:
        warnings.append(f"EIA has no figures in these dates for: {'; '.join(absent)}.")
    if found.no_sales:
        warnings.append(NO_SALES)
    preliminary = found.preliminary_from
    if preliminary and preliminary > max(periods):
        preliminary = None
    if preliminary:
        warnings.append(
            f"Figures from {preliminary} on are preliminary estimates from a sample, "
            "until EIA publishes the final ones for the whole year."
        )
    if (change := measure.change) and int(min(periods)[:4]) < change.year:
        warnings.append(change.text)
    if (
        measure.layout == "generation"
        and request.frequency == "monthly"
        and any("2011" <= period < "2023" for period in periods)
    ):
        warnings.append(MONTHS_DIFFER)
    areas = {area for area, _ in request.chosen.values()}
    states = areas & POSTAL.keys()
    if (
        len(states) > 1
        and states == measure.places.keys() & POSTAL.keys() < POSTAL.keys()
    ):
        warnings.append(
            f"EIA has this for {len(states)} states only. Do not call one of them the "
            "first or last of the country without saying so."
        )
    if areas - POSTAL.keys() - NATION.keys() and measure.places is not STORAGE_REGIONS:
        warnings.append(
            "The regions are those of the petroleum market, called PADDs. New England is "
            "the only one that is also a Census division."
        )
    edition = ", ".join(sorted({file.edition for file in found.files}))
    source = provenance(found)
    return EnergyResult(
        measure=request.name,
        title=measure.title,
        units=measure.units,
        frequency=request.frequency,
        series=[
            EnergySeries(
                place=area,
                category=kind,
                observations=[Observation(period=p, value=v) for p, v in each.items()],
            )
            for (area, kind), each in figures.items()
            if each
        ],
        edition=edition,
        preliminary_from=preliminary,
        citation=f"U.S. Energy Information Administration, {measure.title}, "
        f"file of {edition}, {source.url}, retrieved {source.queried_at:%Y-%m-%d}.",
        warnings=warnings,
        provenance=source,
    )
