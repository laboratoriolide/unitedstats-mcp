"""Reads the FBI's figures again for check_answer. It needs the person's own key."""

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
from unitedstats.fbi.client import provenance
from unitedstats.fbi.constants import KEY, OFFENSES, Crime
from unitedstats.fbi.schemas import Month

FORM = "'offenses/homicide/US', 'rate/burglary/Texas' or 'offenses/robbery/RI0040900'"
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


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    if not keys.has(KEY):
        why = (
            f"Reading the FBI's figures again needs a free key in {KEY}, on the "
            f"computer that runs the server: {keys.KEYS[KEY].signup}"
        )
        return Reading({}, [], {}, dict.fromkeys(wanted, why))
    return await read_each(wanted, _read)
