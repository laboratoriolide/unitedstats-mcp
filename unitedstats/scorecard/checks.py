"""Reads College Scorecard figures again for check_answer."""

import re

from unitedstats.answer_check.reading import pick, read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.errors import NotFound
from unitedstats.core.models import Provenance
from unitedstats.scorecard import colleges, files
from unitedstats.scorecard.constants import ABOUT, Measure

FORM = "'graduation_rate/204796', a measure and the college's ID"
MEASURES: dict[str, Measure] = {name: name for name in ABOUT}


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    async def read(
        series_id: str, wanted: Wanted
    ) -> tuple[ReadSeries, list[Provenance]]:
        name, text = split_id(series_id, 2, FORM)
        measure = MEASURES[pick(name, MEASURES, "measure")]
        edition = await files.load()
        college = edition.colleges.get(
            int(text) if re.fullmatch(r"\d{6,8}", text) else 0
        )
        if college is None:
            raise NotFound(f"There is no college with ID {text[:80]!r}.")
        found = colleges.figure(measure, college, edition.cohorts)
        if found.value is None or found.period is None:
            raise NotFound(f"{college.name} has no {measure}. {found.note}")
        notes = (*((found.note,) if found.note else ()), *edition.warnings)
        series = ReadSeries(
            {found.period: ReadObservation(found.value, footnotes=notes)},
            units=ABOUT[measure].unit,
            place=college.name,
            title=measure.replace("_", " "),
            note=f"{ABOUT[measure].covers} It is for: {found.group}.",
        )
        return series, [edition.provenance]

    return await read_each(wanted, read)
