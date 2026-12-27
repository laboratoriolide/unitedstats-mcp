"""Reads College Scorecard figures again for check_answer."""

from unitedstats.answer_check.reading import pick, read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.scorecard import client, colleges
from unitedstats.scorecard.constants import ABOUT, PER_PAGE, Measure

FORM = "'graduation_rate/204796', a measure and the college's ID"
MEASURES: dict[str, Measure] = {name: name for name in ABOUT}


def _id(text: str) -> int | None:
    return int(text) if text.isascii() and text.isdecimal() and len(text) < 9 else None


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    # All colleges in one request, because each counts against the key's allowance.
    asked = {_id(series_id.rpartition("/")[2].strip()) for series_id in wanted}
    ids = sorted(i for i in asked if i)[:PER_PAGE]

    async def read(
        series_id: str, wanted: Wanted
    ) -> tuple[ReadSeries, list[Provenance]]:
        name, text = split_id(series_id, 2, FORM)
        measure = MEASURES[pick(name, MEASURES, "measure")]
        college = _id(text)
        if college is None:
            raise InvalidInput(f"{text[:80]!r} is not an ID. Write it as {FORM}.")
        reply = await client.fetch_ids(ids)
        row = next((r for r in reply.rows if r["id"] == college), None)
        if row is None:
            raise NotFound(f"There is no college with ID {college}.")
        found = colleges.figure(measure, row, await client.cohorts())
        if found.value is None or found.period is None:
            raise NotFound(f"{row['school.name']} has no {measure}. {found.note}")
        notes = (found.note,) if found.note else ()
        series = ReadSeries(
            {found.period: ReadObservation(found.value, footnotes=notes)},
            units=ABOUT[measure].unit,
            place=row["school.name"],
            title=measure.replace("_", " "),
            note=f"{ABOUT[measure].covers} It is for: {found.group}.",
        )
        return series, [reply.provenance]

    return await read_each(wanted, read)
