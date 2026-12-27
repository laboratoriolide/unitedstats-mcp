"""Downloads and reads table 219.46 of the Digest of Education Statistics.

It holds the adjusted cohort graduation rate of public schools, by state, for all
students since 2011-12 and for student groups in the last two years. Each edition has it
again with later years, so the newest one is looked up on the Digest's own list, and the
years and groups are read from the table's heading. Read on 2026-12-25.
"""

import asyncio
import io
import re
from datetime import datetime
from typing import Any, Literal, NamedTuple, get_args

from openpyxl import load_workbook

from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import get_file, get_page
from unitedstats.core.models import Provenance
from unitedstats.ers.constants import STATES

TABLE = "219.46"
DIGEST = "https://nces.ed.gov/programs/digest/"
# "The latest versions of all tables, including any already completed for an edition
# currently in progress" (nces.ed.gov/programs/digest/d22/, the foreword).
CURRENT = f"{DIGEST}current_tables.asp"
LINK = r"d(\d\d)/tables/dt\d\d_219\.46\.asp"
# From the front matter of the last edition in print. nces.ed.gov/help/ says how to cite.
LICENCE = (
    "Public domain, unless specifically noted "
    "(https://nces.ed.gov/pubs2021/2021009.pdf, after the title page). Cite the "
    "Institute of Education Sciences."
)
AGENCY = (
    "U.S. Department of Education, Institute of Education Sciences, National Center "
    "for Education Statistics"
)
# A new edition comes once a year at most.
CACHE_SECONDS = 24 * 60 * 60

Group = Literal[
    "all_students",
    "american_indian_alaska_native",
    "asian_pacific_islander",
    "asian",
    "pacific_islander",
    "black",
    "hispanic",
    "white",
    "two_or_more_races",
    "students_with_disabilities",
    "english_learners",
    "economically_disadvantaged",
    "homeless",
    "foster_care",
]
# The letters of each group's heading in the table.
HEADINGS: dict[str, Group] = {
    "americanindianalaskanative": "american_indian_alaska_native",
    "asianpacificislander": "asian_pacific_islander",
    "asian": "asian",
    "pacificislander": "pacific_islander",
    "black": "black",
    "hispanic": "hispanic",
    "white": "white",
    "twoormoreraces": "two_or_more_races",
    "studentswithdisabilities": "students_with_disabilities",
    "englishlearner": "english_learners",
    "economicallydisadvantaged": "economically_disadvantaged",
    "homelessenrolled": "homeless",
    "fostercare": "foster_care",
}
GROUPS: tuple[Group, ...] = get_args(Group)

NATION = "United States"
# The table has them, and its national rate leaves them out.
OTHERS = {"Bureau of Indian Education": "BIE", "Puerto Rico": "PR"}
PLACES = {NATION: "US"} | STATES | OTHERS

# "\6\" and "\9,11\" point to footnotes.
MARK = re.compile(r"\\(\d+(?:,\s*\d+)*)\\")
SCHOOL_YEAR = re.compile(r"((?:19|20)\d\d)-\s*(\d\d)\b")
BOUND = re.compile(r"(>=|<=|>|<)\s*(\d+(?:\.\d+)?)")
BOUND_WORDS = {">=": "at least", "<=": "at most", ">": "over", "<": "under"}


class Column(NamedTuple):
    group: Group
    school_year: str
    footnotes: tuple[str, ...]


class Rate(NamedTuple):
    value: float | None
    # What the table has in place of a figure that could identify students.
    bound: str | None
    # Why there is no figure, and the footnotes of this one.
    notes: tuple[str, ...]


class Table(NamedTuple):
    url: str
    edition: int
    retrieved_at: datetime
    prepared: str | None
    columns: tuple[Column, ...]
    place_notes: dict[str, tuple[str, ...]]
    rates: dict[tuple[str, Group, str], Rate]

    def years(self, group: Group) -> list[str]:
        """Its school years, oldest first."""
        return sorted(c.school_year for c in self.columns if c.group == group)


def _plain(cell: Any) -> str:
    """One line, without the marks of footnotes."""
    return " ".join(MARK.sub("", str(cell if cell is not None else "")).split())


def _school_year(text: str) -> str | None:
    found = SCHOOL_YEAR.search(text)
    return f"{found[1]}-{found[2]}" if found else None


def _columns(rows: list[list[Any]], numbered: int) -> dict[int, Column]:
    """Which figure each column has. Those without a heading hold marks of footnotes.

    The line of column numbers does not say it: some stand over the marks.
    """
    found = {}
    section, marks = "", ""
    for j in range(1, len(rows[numbered])):
        if rows[1][j]:
            section, marks = _plain(rows[1][j]), str(rows[1][j])
        headings = [str(row[j]) for row in rows[2:numbered] if row[j]]
        if not headings:
            continue
        # "Total" stands under "Asian/Pacific Islander".
        if len(headings) > 1 and _plain(headings[-1]) == "Total":
            headings.pop()
        heading = _plain(headings[-1])
        group: Group | None = "all_students"
        year = _school_year(heading)
        if not section.startswith("Total"):
            letters = re.sub(r"[^a-z]", "", heading.lower())
            group, year = HEADINGS.get(letters), _school_year(section)
        if group is None or year is None:
            raise ValueError(f"unknown column {section!r}, {heading!r}")
        notes = MARK.findall(marks + headings[-1])
        found[j] = Column(group, year, tuple(notes))
    return found


def _rate(cells: list[Any], notes: dict[str, str], legend: dict[str, str]) -> Rate:
    """A figure, and the marks in the cells after it."""
    marks = MARK.findall(" ".join(str(c) for c in cells if c is not None))
    footnotes = tuple(notes[n.strip()] for m in marks for n in m.split(","))
    if isinstance(cells[0], (int, float)):
        return Rate(round(float(cells[0]), 2), None, footnotes)
    text = _plain(cells[0])
    if bound := BOUND.fullmatch(text):
        return Rate(None, f"{BOUND_WORDS[bound[1]]} {bound[2]} percent", footnotes)
    return Rate(None, None, (legend[text], *footnotes))


def parse(content: bytes, url: str, edition: int, retrieved_at: datetime) -> Table:
    try:
        sheet = load_workbook(io.BytesIO(content), data_only=True).worksheets[0]
        cells: Any = sheet.iter_rows(values_only=True)
        rows = [list(row) for row in cells]
        title = _plain(rows[0][0])
        if TABLE not in title or "adjusted cohort graduation rate" not in title:
            raise ValueError(f"the title is {title!r}")
        numbered = next(i for i, row in enumerate(rows) if row[:2] == [1, 2])
        columns = _columns(rows, numbered)
        below = [(str(row[0]).strip(), row) for row in rows[numbered + 1 :] if row[0]]
        text = [label for label, _ in below]
        notes = {
            m[1]: m[2] for t in text if (m := re.match(r"\\(\d+)\\(.+)", t, re.DOTALL))
        }
        # "---Not available." and the like say what a mark in place of a figure means.
        legend = {
            m[1]: m[2]
            for t in text
            if (m := re.match(r"(---|[^\w\s\\]) *([A-Z][^.]+\.)$", t))
        }
        rates, place_notes = {}, {}
        for label, row in below:
            place = _plain(label)
            if place not in PLACES:
                continue
            place_notes[place] = tuple(notes[n] for n in MARK.findall(label))
            ends = [*list(columns)[1:], len(row)]
            for (j, column), end in zip(columns.items(), ends, strict=True):
                key = (place, column.group, column.school_year)
                rates[key] = _rate(row[j:end], notes, legend)
        if missing := PLACES.keys() - place_notes.keys() - OTHERS.keys():
            raise ValueError(f"no row for {', '.join(sorted(missing))}")
        prepared = re.search(r"This table was prepared ([^.)]+)", " ".join(text))
        return Table(
            url,
            edition,
            retrieved_at,
            prepared[1] if prepared else None,
            tuple(
                c._replace(footnotes=tuple(notes[n] for n in c.footnotes))
                for c in columns.values()
            ),
            place_notes,
            rates,
        )
    except Exception as exc:
        # openpyxl raises many kinds of error on a file it cannot read.
        raise UpstreamError(f"{url} is not in the expected layout: {exc!r}") from exc


def file_url(edition: int) -> str:
    return f"{DIGEST}d{edition % 100:02}/tables/xls/tabn{TABLE}.xlsx"


def page_url(edition: int) -> str:
    short = f"{edition % 100:02}"
    return f"{DIGEST}d{short}/tables/dt{short}_{TABLE}.asp"


async def _download() -> Table:
    page = await get_page(CURRENT)
    # Some links on the page are old ones, left in comments.
    shown = re.sub("<!--.*?-->", "", page.content.decode("latin-1"), flags=re.DOTALL)
    editions = re.findall(LINK, shown)
    if not editions:
        raise UpstreamError(f"{CURRENT} no longer lists table {TABLE}.")
    edition = 2000 + max(map(int, editions))
    url = file_url(edition)
    file = await get_file(url)
    return await asyncio.to_thread(parse, file.content, url, edition, file.retrieved_at)


async def load() -> tuple[Table, Provenance]:
    table, cached = await cache.load(f"nces {TABLE}", _download, CACHE_SECONDS)
    return table, Provenance(
        source="nces-digest",
        url=table.url,
        queried_at=table.retrieved_at,
        cached=cached,
        licence=LICENCE,
    )
