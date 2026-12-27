"""Finds and reads the FBI's yearly files, which need no key.

Each file has the newest year in its name, and a program asks for its address of the day.
"""

import asyncio
import io
import json
import re
import zipfile
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime
from typing import Any, NamedTuple
from urllib.parse import urlsplit

from openpyxl import load_workbook

from unitedstats.core import cache
from unitedstats.core.errors import NotFound, UpstreamError, UpstreamUnavailable
from unitedstats.core.http import get_file, get_page
from unitedstats.fbi.constants import (
    CITIES,
    DOWNLOADS,
    ESTIMATES,
    NATION,
    SIGNER,
    YearlyCrime,
)
from unitedstats.irs.constants import POSTAL

US = "US"
# The columns of the FBI's Excel tables, without line breaks and footnotes.
HEADINGS: dict[str, YearlyCrime] = {
    "violent crime": "violent_crime",
    "murder and nonnegligent manslaughter": "homicide",
    "rape": "rape",
    "robbery": "robbery",
    "aggravated assault": "aggravated_assault",
    "property crime": "property_crime",
    "burglary": "burglary",
    "larceny-theft": "larceny",
    "motor vehicle theft": "motor_vehicle_theft",
}
ESTIMATE_COLUMNS = [
    "year",
    "state_abbr",
    "state_name",
    "population",
    "violent_crime",
    "homicide",
    "rape_legacy",
    "rape_revised",
    "robbery",
    "aggravated_assault",
    "property_crime",
    "burglary",
    "larceny",
    "motor_vehicle_theft",
    "caveats",
]
FOOTNOTE = re.compile(r"\s*\d+$")
LIMITED = re.compile(r"Limited data for \d{4} were available for (.+?)\.")


class Counts(NamedTuple):
    population: int | None
    # Offenses by crime. One that the file does not give is None, or not there.
    offenses: dict[YearlyCrime, int | None]


class Note(NamedTuple):
    first: int
    last: int
    text: str


class Yearly(NamedTuple):
    # 'US' or 'TX' -> year -> its counts.
    places: dict[str, dict[int, Counts]]
    notes: dict[str, list[Note]]


class City(NamedTuple):
    name: str
    counts: Counts
    notes: tuple[str, ...]


# 'IL' -> 'chicago' -> the city.
Cities = dict[str, dict[str, City]]


class Edition[T](NamedTuple):
    data: T
    year: int
    path: str
    fetched_at: datetime
    cached: bool = False


async def _address(path: str) -> str | None:
    page = await get_page(SIGNER, {"key": path})
    try:
        found = json.loads(page.content)
        address = found.get(path)
        parts = urlsplit(address or "")
    except (AttributeError, ValueError):
        raise UpstreamUnavailable(
            "The FBI's site did not say where its file is. Try again in a minute."
        ) from None
    if not address:
        return None
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".amazonaws.com"):
        raise UpstreamError("The FBI's site gave an address that is not of its files.")
    return str(address)


async def _load[T](name: str, years: Iterable[int], parse: Callable[[bytes], T]) -> Any:
    """The file of the first of `years` that has one."""

    async def make() -> Edition[T]:
        for year in years:
            path = name.format(year=year, first=year - 19)
            address = await _address(path)
            if address is None:
                continue
            try:
                file = await get_file(address)
            except (UpstreamError, UpstreamUnavailable, NotFound) as exc:
                # The address holds a signature that lasts minutes: no use to anyone.
                raise type(exc)(
                    str(exc).replace(address, f"The FBI's {path}")
                ) from None
            try:
                data = await asyncio.to_thread(parse, file.content)
            except Exception as exc:
                # openpyxl raises many kinds of error on a file it cannot read.
                raise UpstreamError(
                    f"The FBI's {path} has an unexpected layout: {exc!r}"
                ) from exc
            return Edition(data, year, path, file.retrieved_at)
        raise NotFound(
            f"The FBI has no file {name} for {', '.join(map(str, years))}: it is not out "
            f"yet, or has another name. Its files are at {DOWNLOADS}"
        )

    found, cached = await cache.load(f"fbi:{name}:{years}", make, cache.KEEP_SECONDS)
    return found._replace(cached=cached)


def _recent() -> range:
    # The figures of a year come out in the next one.
    newest = datetime.now(UTC).year - 1
    return range(newest, newest - 3, -1)


async def estimates() -> Edition[Yearly]:
    """The states since 1979, and the nation except 2017 to 2020."""
    found: Edition[Yearly] = await _load(ESTIMATES, _recent(), parse_estimates)
    return found


async def nation() -> Edition[Yearly]:
    """The nation in the last 20 years, with the FBI's latest corrections."""
    found: Edition[Yearly] = await _load(NATION, _recent(), parse_nation)
    return found


async def cities(year: int | None = None) -> Edition[Cities]:
    years = _recent() if year is None else range(year, year - 1, -1)
    found: Edition[Cities] = await _load(CITIES, years, parse_cities)
    return found


def _rows(content: bytes) -> Iterator[tuple[Any, ...]]:
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    return book.worksheets[0].iter_rows(values_only=True)


def _clean(cell: object) -> str:
    """'Larceny-\\ntheft' -> 'larceny-theft', and 'Rape3' -> 'rape'."""
    text = " ".join(str(cell or "").split()).replace("- ", "-").lower()
    return FOOTNOTE.sub("", text)


def _count(cell: object) -> int | None:
    if cell is None or cell == "":
        return None
    if isinstance(cell, int):
        return cell
    raise ValueError(f"unknown value {cell!r}")


def _columns(heading: tuple[Any, ...]) -> tuple[int, dict[YearlyCrime, int]]:
    """Where the population and each crime are."""
    names = [_clean(cell) for cell in heading]
    found = {crime: names.index(name) for name, crime in HEADINGS.items()}
    return names.index("population"), found


def _spans(year: int, text: str) -> Iterator[tuple[int, int]]:
    """The years a note is about: its own row, and others that it names."""
    yield year, year
    for first, last in re.findall(r"\bprovide (\d{4})-(\d{4})\b", text):
        yield int(first), int(last)
    if other := re.search(r"\bagencies (\d{4}) and\b", text):
        yield int(other[1]), int(other[1])


def _owners(code: str, text: str) -> list[str]:
    """The states a note is about, which is not always the one in its row."""
    if limited := LIMITED.search(text):
        return [c for name, c in POSTAL.items() if name in limited[1]]
    # The file has New Hampshire's notes of 1997 to 1999 in the rows of Nebraska.
    return ["NH"] if code == "NE" and "New Hampshire" in text else [code]


def parse_estimates(content: bytes) -> Yearly:
    rows = _rows(content)
    heading = next(rows)
    if list(heading) != ESTIMATE_COLUMNS:
        raise ValueError(f"unknown columns {heading}")
    places: dict[str, dict[int, Counts]] = {}
    notes: dict[str, list[Note]] = {}
    for row in rows:
        if row[0] is None:
            continue
        year, short, name, population, violent, homicide, legacy, revised, *rest = row
        # By name, because the row of North Dakota in 2022 has the letters of North
        # Carolina. Some names end in the number of a footnote.
        name = FOOTNOTE.sub("", (name or "").strip())
        code = US if short is None else POSTAL[name]
        if year in places.setdefault(code, {}):
            raise ValueError(f"two rows for {name or US} in {year}")
        # Both definitions have a count from 2013 to 2016. The newer one goes on.
        counts = [violent, homicide, legacy if revised is None else revised, *rest[:-1]]
        places[code][year] = Counts(
            _count(population),
            dict(zip(HEADINGS.values(), map(_count, counts), strict=True)),
        )
        # '3 Limited data for 2025': the number of a footnote.
        if text := re.sub(r"^\d (?=[A-Z])", "", " ".join((rest[-1] or "").split())):
            for owner in _owners(code, text):
                notes.setdefault(owner, []).extend(
                    Note(first, last, text) for first, last in _spans(year, text)
                )
    return Yearly(places, notes)


def parse_nation(content: bytes) -> Yearly:
    rows = _rows(content)
    heading = next(row for row in rows if _clean(row[0]) == "year")
    people, columns = _columns(heading)
    years: dict[int, Counts] = {}
    for row in rows:
        # '20214' is 2021 with footnote 4. The rows end where the notes start.
        if not (match := re.fullmatch(r"((?:19|20)\d\d)\d?", str(row[0]).strip())):
            break
        years[int(match[1])] = Counts(
            _count(row[people]), {crime: _count(row[i]) for crime, i in columns.items()}
        )
    if len(years) < 20 or max(years) - min(years) + 1 != len(years):
        raise ValueError(f"unknown years {sorted(years)}")
    return Yearly({US: years}, {})


def parse_cities(content: bytes) -> Cities:
    with zipfile.ZipFile(io.BytesIO(content)) as folder:
        (name,) = [n for n in folder.namelist() if "Table_8_" in n]
        rows = list(_rows(folder.read(name)))
    start = next(i for i, row in enumerate(rows) if _clean(row[0]) == "state")
    people, columns = _columns(rows[start])
    footnotes = {}
    for row in rows[start + 1 :]:
        if row[1] is None and (note := re.match(r"(\d) (.+)", str(row[0]))):
            footnotes[note[1]] = note[2].strip()
    found: Cities = {}
    state = ""
    for row in rows[start + 1 :]:
        if not row[1]:
            continue
        # In some years only the first city of a state has its name.
        state = str(row[0]).strip() if row[0] else state
        city = " ".join(str(row[1]).split())
        numbers = re.findall(r"\d$", state) + re.findall(r"\d$", city)
        city = FOOTNOTE.sub("", city)
        code = CODES[FOOTNOTE.sub("", state).lower()]
        found.setdefault(code, {})[city.lower()] = City(
            city,
            Counts(
                _count(row[people]),
                {crime: _count(row[i]) for crime, i in columns.items()},
            ),
            tuple(footnotes[n] for n in numbers),
        )
    if len(found) < 40:
        raise ValueError(f"only {len(found)} states")
    return found


CODES = {name.lower(): code for name, code in POSTAL.items()}
