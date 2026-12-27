"""Finds the department's newest file on its page, downloads it and reads it."""

import asyncio
import csv
import io
import re
import zipfile
from collections.abc import Mapping
from datetime import datetime
from typing import NamedTuple

from openpyxl import load_workbook

from unitedstats.core import cache
from unitedstats.core.errors import Refused, UpstreamError
from unitedstats.core.http import get_file
from unitedstats.core.models import Provenance
from unitedstats.scorecard import constants, known
from unitedstats.scorecard.constants import ABOUT, VARIABLES


class College(NamedTuple):
    id: int
    name: str
    alias: str
    city: str
    state: str
    main: bool
    campuses: int
    control: int
    main_degree: int
    highest_degree: int
    operating: bool
    open_admission: bool
    # By column. None is withheld, and what was not reported is absent.
    figures: Mapping[str, float | None]


class Edition(NamedTuple):
    colleges: Mapping[int, College]
    # For each column, the students and years behind its figures.
    cohorts: Mapping[str, str]
    # The day it was published.
    day: str
    url: str
    retrieved_at: datetime
    cached: bool
    # What a reader has to know about this edition.
    warnings: tuple[str, ...] = ()

    @property
    def provenance(self) -> Provenance:
        return Provenance(
            source="college-scorecard-file",
            url=self.url,
            queried_at=self.retrieved_at,
            cached=self.cached,
            licence=constants.LICENCE,
            notice=constants.NOTICE,
        )

    @property
    def citation(self) -> str:
        return (
            f"{constants.AGENCY}, most recent institution-level data, published "
            f"{self.day}, {self.url}, retrieved {self.retrieved_at:%Y-%m-%d}."
        )


def _figure(text: str) -> float | None:
    # "PS" is "Privacy Suppressed", says the department's InstitutionDataDocumentation.pdf.
    return None if text == "PS" else float(text)


def _college(row: Mapping[str, str]) -> College:
    return College(
        id=int(row["UNITID"]),
        name=row["INSTNM"],
        alias="" if row["ALIAS"] == "NA" else row["ALIAS"],
        city=row["CITY"],
        state=row["STABBR"],
        main=row["MAIN"] == "1",
        campuses=int(row["NUMBRANCH"]),
        control=int(row["CONTROL"]),
        main_degree=int(row["PREDDEG"]),
        highest_degree=int(row["HIGHDEG"]),
        operating=row["CURROPER"] == "1",
        open_admission=row["OPENADMP"] == "1",
        figures={v: _figure(row[v]) for v in VARIABLES if row[v] != "NA"},
    )


def read_colleges(content: bytes) -> dict[int, College]:
    """The file has over 3,000 columns: line by line, it takes little memory."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        name = next(n for n in archive.namelist() if re.match(r"[^/]+\.csv$", n))
        with archive.open(name) as file:
            text = io.TextIOWrapper(file, "utf-8-sig", newline="")
            rows = csv.reader(text)
            header = next(rows)
            wanted = (
                *("UNITID", "INSTNM", "ALIAS", "CITY", "STABBR", "MAIN", "NUMBRANCH"),
                *("CONTROL", "PREDDEG", "HIGHDEG", "CURROPER", "OPENADMP"),
                *VARIABLES,
            )
            at = {column: header.index(column) for column in wanted}
            found = (_college({c: row[i] for c, i in at.items()}) for row in rows)
            return {college.id: college for college in found}


def read_cohorts(content: bytes) -> dict[str, str]:
    book = load_workbook(io.BytesIO(content), read_only=True)
    rows = book[constants.DICTIONARY_SHEET].iter_rows(values_only=True)
    found = {str(row[0]): " ".join(str(row[1]).split()) for row in rows if row[0]}
    return {s.variable: found[s.variable] for a in ABOUT.values() for s in a.sources}


async def load() -> Edition:
    async def read() -> Edition:
        warnings: tuple[str, ...] = ()
        try:
            page = (await get_file(constants.PAGE, page=True)).content
        except Refused:
            page, warnings = known.URL.encode(), (known.WARNING,)
        link = re.search(constants.LINK, page.decode("utf-8", "replace"))
        if link is None:
            raise UpstreamError(
                f"{constants.PAGE} no longer links to the file this tool reads, "
                "Most-Recent-Cohorts-Institution."
            )
        month, day, year = link.groups()
        file = await get_file(link[0])
        cohorts = known.COHORTS
        try:
            colleges = await asyncio.to_thread(read_colleges, file.content)
            if not warnings:
                dictionary = await get_file(constants.DICTIONARY)
                cohorts = await asyncio.to_thread(read_cohorts, dictionary.content)
        except (zipfile.BadZipFile, LookupError, StopIteration, ValueError) as exc:
            raise UpstreamError(
                f"The College Scorecard file or its dictionary has an unexpected "
                f"layout: {exc!r}"
            ) from exc
        published = f"{year}-{month}-{day}"
        return Edition(
            colleges,
            cohorts,
            published,
            link[0],
            file.retrieved_at,
            cached=False,
            warnings=warnings,
        )

    edition, cached = await cache.load(constants.PAGE, read, constants.CACHE_SECONDS)
    return edition._replace(cached=cached)
