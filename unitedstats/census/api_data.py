"""Figures of any dataset of the Census data API, read with a person's own key.

The server offers this only in local use, when CENSUS_API_KEY is set. The names and
places asked for are checked against the lists Census opens to everyone, because its
own refusals do not say what is wrong.
"""

import json
import re
from collections.abc import Sequence
from datetime import datetime
from typing import Any, NamedTuple
from urllib.parse import urlencode

from unitedstats.census import constants, files
from unitedstats.census.acs import CODES, CONTROLLED, CONTROLLED_NOTE, OPEN_ENDED
from unitedstats.census.schemas import ApiColumn, ApiDataResult
from unitedstats.census.variables import (
    MICRODATA_NOTE,
    Edition,
    Variable,
    find_edition,
    variables_of,
)
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_page
from unitedstats.core.models import Provenance

MAX_VARIABLES = 20
MAX_FILTERS = 5
# A level and its codes: "county:*" or "state:06,48".
PLACES = re.compile(
    r"([a-z][a-z0-9 /().'-]*?)(?::(\*|[0-9A-Z]+(?:,[0-9A-Z]+)*))?", re.IGNORECASE
)
PERIOD = r"\d{4}(?:-(?:\d\d|Q[1-4]))?"
TIME = re.compile(rf"(?:from )?{PERIOD}(?: to {PERIOD})?")
FILTER_VALUE = re.compile(r"[\w*:. -]{1,60}")
# What Census writes in place of a figure it does not give.
NOTES = {
    **CODES,
    OPEN_ENDED: "No margin of error: the median is in the lowest or highest group.",
    CONTROLLED: CONTROLLED_NOTE,
}

# Set when the server starts.
key: str | None = None


class Level(NamedTuple):
    name: str
    # The places that must be named, and cannot be "all".
    needs: frozenset[str]


class Answer(NamedTuple):
    table: list[list[str | None]]
    retrieved_at: datetime


def parse_levels(content: bytes) -> list[Level]:
    return [
        Level(
            level["name"],
            frozenset(level.get("requires") or ())
            - frozenset(level.get("wildcard") or ()),
        )
        for level in json.loads(content).get("fips") or []
    ]


def parse_answer(content: bytes) -> list[list[str | None]]:
    """The rows, with the names of the columns first."""
    if b"<title" in content[:5000].lower() or content.lstrip()[:1] == b"<":
        # Census answers a refused key with a page, and HTTP 200.
        raise InvalidInput(
            "Census did not accept the key in CENSUS_API_KEY. A new key works only "
            "after its owner opens the link in the email that brings it: "
            "https://api.census.gov/data/key_signup.html"
        )
    try:
        table = json.loads(content)
        width = len(table[0])
    except (ValueError, LookupError, TypeError) as exc:
        raise UpstreamError("Census answered in an unexpected shape.") from exc
    if any(len(row) != width for row in table):
        raise UpstreamError("Census answered with rows of different lengths.")
    return table


def _places(text: str, levels: Sequence[Level], within: str | None) -> str:
    match = PLACES.fullmatch(text.strip())
    if not match:
        raise InvalidInput(
            f"Not a geography: {text[:80]!r}. Write a level and its codes, such as "
            "'state:06' or 'county:*'."
        )
    name = match[1].strip().lower()
    found = [level for level in levels if level.name == name]
    if not found:
        raise InvalidInput(
            f"This dataset has no geography {name!r}. It has: "
            f"{', '.join(dict.fromkeys(level.name for level in levels)) or 'none'}."
        )
    needs = min((level.needs for level in found), key=len)
    if missing := sorted(n for n in needs if f"{n}:" not in (within or "").lower()):
        raise InvalidInput(
            f"A {name} needs its {' and '.join(missing)} in `within`, with a code, such "
            f"as '{missing[0]}:06'."
        )
    return f"{name}:{(match[2] or '*').upper()}"


def _choose(asked: Sequence[str], known: Sequence[Variable]) -> dict[str, str]:
    """Name -> label of each variable, and of the margin of error of each estimate."""
    by_name = {v.name: v for v in known}
    owners = {a: v for v in known for a in v.attributes}
    chosen: dict[str, str] = {}
    for name in asked:
        if variable := by_name.get(name):
            chosen[name] = variable.label
            # "B19013_001E" has its margin of error in "B19013_001M".
            margin = f"{name[:-1]}M"
            if name.endswith("E") and margin in variable.attributes:
                chosen[margin] = f"Margin of error (90%) of {name}"
        elif owner := owners.get(name):
            chosen.setdefault(name, f"Goes with {owner.name}: {owner.label}")
        else:
            raise NotFound(
                f"The dataset has no variable {name[:80]!r}. Names are exact, capital "
                "letters included: take them from census_search_variables."
            )
    return chosen


def _check_required(known: Sequence[Variable], given: set[str]) -> None:
    missing = [v for v in known if v.required and v.name not in given]
    if missing:
        raise InvalidInput(
            "Census needs these in every request to this dataset, as `time`, in "
            f"`variables` or in `filters`: {', '.join(v.name for v in missing)}."
        )


def _value(text: str | None, number: bool, notes: set[str]) -> str | float | None:
    if text is None or not number:
        return text
    try:
        value = float(text)
    except ValueError:
        return text
    if value in NOTES:
        notes.add(NOTES[int(value)])
        return None
    return value


async def _levels(address: str) -> list[Level]:
    return (await files.load(f"{address}/geography.json", parse_levels)).value


async def _ask(address: str, query: dict[str, str]) -> tuple[Answer, bool]:
    async def read() -> Answer:
        assert key is not None
        page = await get_page(address, {**query, "key": key})
        return Answer(parse_answer(page.content), page.retrieved_at)

    # The key is not part of the name, so it is never kept with the data.
    name = f"{address}?{urlencode(query)}"
    return await cache.load(name, read, constants.CACHE_SECONDS)


async def get_data(
    dataset: str,
    names: list[str],
    year: int | None,
    geography: str | None,
    within: str | None,
    time: str | None,
    filters: dict[str, str],
) -> ApiDataResult:
    if key is None:
        raise InvalidInput(
            "This needs a free Census key, in CENSUS_API_KEY, on the computer that runs "
            "the server: https://api.census.gov/data/key_signup.html"
        )
    if not 1 <= len(names) <= MAX_VARIABLES or len(filters) > MAX_FILTERS:
        raise InvalidInput(
            f"Give 1 to {MAX_VARIABLES} variables and up to {MAX_FILTERS} filters."
        )
    edition = await find_edition(dataset, year)
    family, year, address = edition
    if family.microdata:
        raise InvalidInput(
            f"{family.dataset} is not read here. {MICRODATA_NOTE} The records are at "
            f"{address}."
        )
    known = (await variables_of(address)).value.variables
    chosen = _choose(names, known)
    if unknown := sorted(filters.keys() - {v.name for v in known}):
        raise NotFound(f"The dataset has no variable {unknown[0][:80]!r} to filter by.")
    if bad := [v for v in filters.values() if not FILTER_VALUE.fullmatch(v)]:
        raise InvalidInput(f"Not a value to filter by: {bad[0][:80]!r}.")
    if time is not None and not TIME.fullmatch(time):
        raise InvalidInput(
            f"Not a period: {time[:80]!r}. Write '2025-01', '2025-Q1', '2025' or "
            "'from 2024-01 to 2025-06'."
        )
    if time is not None and "time" not in {v.name for v in known}:
        raise InvalidInput("This dataset has a `year`, not a `time`.")
    _check_required(known, {*chosen, *filters, *(["time"] if time else [])})

    query = {"get": ",".join(_with_name(chosen, known))}
    levels = await _levels(address)
    if geography is None and any(level.name == "us" for level in levels):
        geography = "us"
    if geography is not None:
        query["for"] = _places(geography, levels, within)
        if within:
            query["in"] = " ".join(within.split())
    query |= {"time": time} if time else {}
    query |= filters
    answer, cached = await _ask(address, query)
    return _result(edition, chosen, known, query, answer, cached)


def _with_name(chosen: dict[str, str], known: Sequence[Variable]) -> list[str]:
    """The name of each place comes first, in the datasets that have it."""
    named = any(v.name == "NAME" for v in known) and "NAME" not in chosen
    return ["NAME", *chosen] if named else list(chosen)


def _result(
    edition: Edition,
    chosen: dict[str, str],
    known: Sequence[Variable],
    query: dict[str, str],
    answer: Answer,
    cached: bool,
) -> ApiDataResult:
    family, year, address = edition
    numbers = {v.name for v in known if v.number}
    # A margin of error is a number, although the list does not hold it.
    numbers |= {name for name in chosen if f"{name[:-1]}E" in numbers}
    notes: set[str] = set()
    header, *body = answer.table
    rows: list[dict[str, Any]] = [
        {
            str(name): _value(text, name in numbers, notes)
            for name, text in zip(header, row, strict=True)
        }
        for row in body
    ]
    if not rows:
        raise NotFound(f"{family.dataset} has no figures for this request.")
    when = f"{year} " if year else ""
    url = f"{address}?{urlencode(query)}"
    return ApiDataResult(
        dataset=family.dataset,
        title=family.title,
        year=year,
        columns=[ApiColumn(name=n, label=label) for n, label in chosen.items()],
        rows=rows,
        citation=f"U.S. Census Bureau, {when}{family.title}, {url}, retrieved "
        f"{answer.retrieved_at:%Y-%m-%d}.",
        warnings=[
            (
                "These are the figures as the Census data API gives them. Read each "
                "column's label for its units, and say if it is an estimate from a "
                "sample."
            ),
            *sorted(notes),
        ],
        provenance=Provenance(
            source="census-api",
            url=url,
            queried_at=answer.retrieved_at,
            cached=cached,
            limits="The address works with a key of your own added to it.",
            licence=constants.LICENCE,
            notice=f"{constants.API_NOTICE} {constants.NOTICE}",
        ),
    )
