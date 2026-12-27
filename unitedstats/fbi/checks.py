"""Reads the FBI's figures again for check_answer. Only the monthly ones need a key."""

from typing import get_args

from unitedstats.answer_check.reading import pick, read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core import keys
from unitedstats.core.errors import InvalidInput, UpstreamError
from unitedstats.core.models import Provenance
from unitedstats.fbi import crime as reports
from unitedstats.fbi import files, yearly
from unitedstats.fbi.client import provenance
from unitedstats.fbi.constants import (
    FIRST_CITY_YEAR,
    KEY,
    OFFENSES,
    Crime,
    YearlyCrime,
)
from unitedstats.fbi.schemas import Month
from unitedstats.irs.constants import STATES

YEARLY_FORM = (
    "'yearly/homicide/US', 'yearly_rate/burglary/Texas' or "
    "'city/robbery/Chicago, Illinois'"
)
FORM = (
    "'offenses/homicide/US', 'rate/burglary/Texas' or 'offenses/robbery/RI0040900' for "
    f"months, or for years {YEARLY_FORM}"
)
YEARLY_UNITS = {
    "yearly": "offenses",
    "yearly_rate": "offenses per 100,000 people",
    "city": "offenses",
    "city_rate": "offenses per 100,000 people",
}
UNITS = {
    "offenses": "offenses",
    "rate": "offenses per 100,000 people covered, in the month",
    "clearances": "clearances",
    "share_solved": "percent of offenses",
}
NOTE = (
    "It counts only crimes reported to police, by the agencies that sent a report. Say "
    "the share of the population they cover, from coverage_percent in the tool's result."
)


def _value(row: Month, measure: str) -> float | None:
    if measure == "share_solved":
        return reports.share_solved([row])
    value: float | None = getattr(row, measure)
    return value


def _incomplete(row: Month) -> str | None:
    """Keeps such a month from being called the newest, or compared with another."""
    if row.uneven_year:
        return (
            "only some agencies, because others sent the whole year as one report, "
            "which is counted in December"
        )
    if row.low_coverage and row.coverage_percent is not None:
        return f"only agencies serving {row.coverage_percent:g} percent of the people"
    return None


async def _read(series_id: str, _: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    first, second, where = split_id(series_id, 3, FORM)
    measure = pick(first, UNITS, "measure")
    crime: Crime = pick(second, get_args(Crime), "crime")  # type: ignore[assignment]
    is_agency = reports.ORI.fullmatch(where.upper())
    place = reports.find_place(*((None, where) if is_agency else (where, None)))
    try:
        answer, found = await reports.read(crime, place)
    except InvalidInput as exc:
        # The agency could not be read. The series ID itself is right.
        raise UpstreamError(str(exc)) from None
    rows = reports.months_of(found)
    seen = {
        row.month: ReadObservation(
            _value(row, measure),
            # Reports still arrive for the months of the newest year.
            preliminary=row.month[:4] == rows[0].month[:4],
            partial=_incomplete(row),
        )
        for row in reversed(rows)
    }
    if measure == "share_solved":
        for year in sorted({row.month[:4] for row in rows}):
            whole = [
                r
                for r in rows
                if r.month[:4] == year and not r.low_coverage and not r.uneven_year
            ]
            if len(whole) == 12:
                seen[year] = ReadObservation(reports.share_solved(whole))
    return (
        ReadSeries(
            seen,
            units=UNITS[measure],
            seasonally_adjusted=False,
            place=found.place,
            title=f"{OFFENSES[crime].title}, reported to police: {measure}",
            yearly="unknown",
            note=NOTE,
        ),
        [provenance(answer)],
    )


async def _read_yearly(
    series_id: str, wanted: Wanted
) -> tuple[ReadSeries, list[Provenance]]:
    first, second, where = split_id(series_id, 3, YEARLY_FORM)
    measure = pick(first, YEARLY_UNITS, "measure")
    crime: YearlyCrime = pick(second, get_args(YearlyCrime), "crime")  # type: ignore[assignment]
    if measure.startswith("city"):
        city, comma, state = where.rpartition(",")
        if not comma:
            raise InvalidInput(f"Name the city and its state, as in {YEARLY_FORM}.")
        newest = (await files.cities()).year
        cited = {int(p) for p in wanted.periods if p.isdigit() and len(p) == 4}
        if wanted.changes:
            cited |= {year - 1 for year in cited}
        years = sorted({newest} | cited & set(range(FIRST_CITY_YEAR, newest)))
        code, found, _, sources = await yearly.read_city(city, state, years)
        rows = {year: row.counts for year, row in found.items()}
        place = f"{found[max(found)].name}, {STATES[code]}"
        note = "It counts only the crimes that the city's own police reported."
    else:
        rows, _, sources = await yearly.read_place(
            code := yearly.find_place(where), yearly.FIRST_ESTIMATE
        )
        place = "United States" if code == files.US else STATES[code]
        note = (
            "It counts only crimes that police learned of, as the FBI estimates them."
        )
    seen = {}
    for year, row in sorted(rows.items()):
        value: float | None = row.offenses[crime]
        if measure.endswith("rate"):
            value = yearly.rate(row.offenses[crime], row.population)
        seen[str(year)] = ReadObservation(
            value,
            partial="only some agencies, and the FBI says not to compare it"
            if year == 2021 and place == "United States"
            else None,
        )
    title = f"{OFFENSES[crime].title}, known to police"
    return (
        ReadSeries(
            seen,
            units=YEARLY_UNITS[measure],
            seasonally_adjusted=False,
            place=place,
            title=title,
            note=note,
        ),
        sources,
    )


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    by_year = {
        name: w
        for name, w in wanted.items()
        if name.split("/")[0].strip().lower() in YEARLY_UNITS
    }
    by_month = {name: w for name, w in wanted.items() if name not in by_year}
    years = await read_each(by_year, _read_yearly)
    months = await _read_months(by_month) if by_month else Reading({}, [], {}, {})
    return Reading(
        years.series | months.series,
        years.provenance + months.provenance,
        years.errors | months.errors,
        years.unavailable | months.unavailable,
    )


async def _read_months(wanted: dict[str, Wanted]) -> Reading:
    if not keys.has(KEY):
        why = (
            f"Reading the FBI's figures again needs a free key in {KEY}, on the "
            f"computer that runs the server: {keys.KEYS[KEY].signup}"
        )
        return Reading({}, [], {}, dict.fromkeys(wanted, why))
    return await read_each(wanted, _read)
