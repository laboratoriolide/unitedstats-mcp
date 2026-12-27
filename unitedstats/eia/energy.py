"""The chosen series of EIA, by place and period."""

import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import product
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.eia.client import Answer, Query, ask
from unitedstats.eia.constants import (
    CACHE_SECONDS,
    DIVISIONS,
    LICENCE,
    MAX_ROWS,
    MEASURES,
    NATION,
    NOTICE,
    SPANS,
    Frequency,
    Measure,
    MeasureName,
)
from unitedstats.eia.parse import read_rows
from unitedstats.eia.schemas import EnergyResult, EnergySeries, Observation
from unitedstats.irs.constants import POSTAL
from unitedstats.irs.constants import STATES as NAMES

ALL_STATES = "all states"
NATIONS = {"us", "usa", "u.s.", "united states", "national", "nation"}
PERIOD = re.compile(
    r"(?P<year>\d{4})(?:-(?P<month>0[1-9]|1[0-2])(?:-(?P<day>\d\d))?|-Q(?P<quarter>[1-4]))?",
    re.ASCII,
)
NO_SALES = (
    "EIA writes a price of 0 where a group had no customers. It is shown as missing."
)


class Request(NamedTuple):
    name: MeasureName
    measure: Measure
    frequency: Frequency
    # EIA's codes for each place and category, in the order of `measure.facets`.
    chosen: dict[tuple[str, ...], tuple[str, str | None]]
    start: str | None
    end: str | None
    # How many of the newest periods to give, or None if the caller chose the dates.
    newest: int | None

    @property
    def wanted(self) -> dict[str, list[str]]:
        """The values of each facet."""
        return {
            name: list(dict.fromkeys(codes[i] for codes in self.chosen))
            for i, name in enumerate(self.measure.facets)
        }

    @property
    def query(self) -> Query:
        query: Query = {"frequency": self.frequency, "data[]": self.measure.column}
        query |= {f"facets[{name}][]": v for name, v in self.wanted.items()}
        query |= {"start": self.start} if self.start else {}
        query |= {"end": self.end} if self.end else {}
        return query | {
            "sort[0][column]": "period",
            "sort[0][direction]": "desc",
            "length": str(MAX_ROWS),
        }

    @property
    def route(self) -> str:
        return f"{self.measure.route}/data"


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
    """'2025' as the first or last period of that year: '2025-01', '2025-Q4'..."""
    if text is None:
        return None
    match = PERIOD.fullmatch(text.strip().upper())
    if not match:
        raise InvalidInput(
            f"{text[:40]!r} is not a period. Write it like '2025', '2025-Q3', '2025-08' "
            "or '2025-08-31'."
        )
    year, month = int(match["year"]), int(match["month"] or 0)
    if match["quarter"]:
        month = int(match["quarter"]) * 3 - (0 if last else 2)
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
        "quarterly": f"{year}-Q{(month + 2) // 3}",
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
    chosen = {}
    for area, kind in product(areas, kinds):
        codes = {
            "place": measure.places[area],
            "category": measure.categories[kind] if kind else "",
        }
        key = tuple(facet.format(**codes) for facet in measure.facets.values())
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


type Figures = dict[tuple[str, str | None], dict[str, float | None]]


async def fetch(request: Request) -> tuple[Figures, str, bool, Answer]:
    """The figures from old to new, EIA's unit, and whether a price of 0 was dropped."""
    measure = request.measure
    answer = await ask(request.route, request.query, CACHE_SECONDS)
    found, units = read_rows(
        answer.response, request.wanted, measure.column, request.frequency, answer.url
    )
    figures: Figures = {}
    empty = False
    for key, label in request.chosen.items():
        periods = {
            period: value
            for period, value in sorted(found.get(key, {}).items())
            if (request.start or "") <= period <= (request.end or "9")
        }
        if request.name == "electricity_price" and 0 in periods.values():
            empty = True
            periods = {p: v or None for p, v in periods.items()}
        figures[label] = periods
    return figures, units, empty, answer


def is_known(units: str, measure: Measure) -> bool:
    return " ".join(units.lower().split()) in measure.written


def provenance(answer: Answer) -> Provenance:
    return Provenance(
        source="eia-api",
        url=answer.url,
        queried_at=answer.retrieved_at,
        cached=answer.cached,
        limits="The address works with a key of your own added to it, as api_key.",
        licence=LICENCE,
        notice=NOTICE,
    )


async def get_energy(request: Request) -> EnergyResult:
    figures, units, empty, answer = await fetch(request)
    measure = request.measure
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
    warnings = list(measure.notes)
    if absent := [
        ", ".join(filter(None, label))
        for label, periods in figures.items()
        if not periods
    ]:
        warnings.append(f"EIA has no figures in these dates for: {'; '.join(absent)}.")
    if empty:
        warnings.append(NO_SALES)
    states = {area for area, _ in request.chosen.values()} & POSTAL.keys()
    if (
        len(states) > 1
        and states == measure.places.keys() & POSTAL.keys() < POSTAL.keys()
    ):
        warnings.append(
            f"EIA has this for {len(states)} states only. Do not call one of them the "
            "first or last of the country without saying so."
        )
    known = is_known(units, measure)
    if not known:
        warnings.append(
            f"EIA gives the unit as {units!r}, not {measure.units!r} as this server "
            "expected. Check it before using the figures."
        )
    areas = {area for area, _ in request.chosen.values()}
    if areas & DIVISIONS.keys() and measure.route.startswith("electricity"):
        warnings.append("The regions are the divisions of the Census Bureau.")
    elif areas - POSTAL.keys() - NATION.keys() and measure.route == "petroleum/pri/gnd":
        warnings.append(
            "The regions are those of the petroleum market, called PADDs. New England is "
            "the only one that is also a Census division."
        )
    return EnergyResult(
        measure=request.name,
        title=measure.title,
        units=measure.units if known else units,
        frequency=request.frequency,
        series=[
            EnergySeries(
                place=area,
                category=kind,
                observations=[
                    Observation(period=p, value=v) for p, v in periods.items()
                ],
            )
            for (area, kind), periods in figures.items()
            if periods
        ],
        citation=f"U.S. Energy Information Administration, {measure.title}, "
        f"{answer.url}, retrieved {answer.retrieved_at:%Y-%m-%d}.",
        warnings=warnings,
        provenance=provenance(answer),
    )
