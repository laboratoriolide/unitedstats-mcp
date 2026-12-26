"""Figures of any dataset of the Census data API, read with a person's own key.

The server offers this only in local use, when CENSUS_API_KEY is set. The names and
places asked for are checked against the lists Census opens to everyone, because its
own refusals do not say what is wrong.
"""

import json
import re
from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any, NamedTuple
from urllib.parse import urlencode

from unitedstats.census import constants, files
from unitedstats.census.acs import (
    CODES,
    CONTROLLED,
    CONTROLLED_NOTE,
    OPEN_ENDED,
    open_ended,
)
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
# Notes about single figures, after which only their number is given.
MAX_FIGURE_NOTES = 10
# A level and its codes: "county:*" or "state:06,48".
PLACES = re.compile(
    r"([a-z][a-z0-9 /().'-]*?)(?::(\*|[0-9A-Z]+(?:,[0-9A-Z]+)*))?", re.IGNORECASE
)
PARENT = re.compile(
    r"\s*([a-z][^:]*?):(\*|[0-9A-Z]+(?:,[0-9A-Z]+)*)(?=\s|$)", re.IGNORECASE
)
PERIOD = r"\d{4}(?:-(?:\d\d|Q[1-4]))?"
TIME = re.compile(rf"{PERIOD}|from {PERIOD}(?: to {PERIOD})?|to {PERIOD}")
CODE_LABEL = re.compile(r"\bcodes?\b", re.IGNORECASE)
FILTER_VALUE = re.compile(r"[\w*:. -]{1,60}")
# What Census writes in place of a figure it does not give.
NOTES = {
    **CODES,
    OPEN_ENDED: "No margin of error: the median is in the lowest or highest group.",
    CONTROLLED: CONTROLLED_NOTE,
}
# The business surveys write 0 for a figure they withhold, and the reason in a second
# variable, such as RCPTOT_F for RCPTOT.
FLAGS = {
    "D": "withheld to avoid disclosing data of single companies",
    "N": "not available or not comparable",
    "S": "withheld because it did not meet Census's publication standards",
    "X": "not applicable",
}
# The monthly indicators write these in place of a figure.
SYMBOLS = {
    "(D)": FLAGS["D"],
    "(NA)": "not available",
    "(S)": FLAGS["S"],
    "(X)": "not applicable",
    "(Z)": "less than half of the unit shown",
}

# Set when the server starts.
key: str | None = None


class Level(NamedTuple):
    name: str
    # The levels that hold it, and those of them that may be "all" ("*").
    requires: tuple[str, ...] = ()
    wildcard: frozenset[str] = frozenset()
    # The one that may be left out when every place of this level is asked for.
    optional: str | None = None
    # Whether every place of this level can be asked for at once.
    all_at_once: bool = True


class Column(NamedTuple):
    label: str
    number: bool = False
    # The names of the variables with its margin of error and its flag.
    margin: str | None = None
    flag: str | None = None


class Answer(NamedTuple):
    table: list[list[str | None]]
    retrieved_at: datetime


def parse_levels(content: bytes) -> list[Level]:
    return [
        Level(
            level["name"],
            tuple(level.get("requires") or ()),
            frozenset(level.get("wildcard") or ()),
            level.get("optionalWithWCFor"),
            level.get("wildcard") is not False,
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


def _parents(within: str | None) -> dict[str, str]:
    """Level -> codes, of the places that hold the one asked for."""
    text = (within or "").strip()
    found, end = {}, 0
    while end < len(text):
        match = PARENT.match(text, end)
        if not match:
            raise InvalidInput(
                f"Not a place: {text[end : end + 80]!r}. Write each level in `within` "
                "with its codes, such as 'state:06' or 'state:06 county:001'."
            )
        found[" ".join(match[1].lower().split())] = match[2].upper()
        end = match.end()
    return found


def _missing(level: Level, codes: str, parents: dict[str, str]) -> list[str]:
    """The levels that Census asks for and the request does not name."""
    return [
        name
        for name in level.requires
        if (
            (parents[name] == "*" and name not in level.wildcard)
            if name in parents
            else not (name == level.optional and codes == "*")
        )
    ]


def _places(text: str, levels: Sequence[Level], within: str | None) -> dict[str, str]:
    """The `for` and `in` of a request, by the rules in Census's own list."""
    match = PLACES.fullmatch(text.strip())
    if not match:
        raise InvalidInput(
            f"Not a geography: {text[:80]!r}. Write a level and its codes, such as "
            "'state:06' or 'county:*'."
        )
    name, codes = match[1].strip().lower(), (match[2] or "*").upper()
    found = [level for level in levels if level.name.lower() == name]
    if not found:
        raise InvalidInput(
            f"This dataset has no geography {name!r}. It has: "
            f"{', '.join(dict.fromkeys(level.name for level in levels)) or 'none'}."
        )
    parents = _parents(within)
    fitting = [level for level in found if parents.keys() <= set(level.requires)]
    if not fitting:
        holders = dict.fromkeys(n for level in found for n in level.requires)
        raise InvalidInput(
            f"In this dataset a {name} is not within a "
            f"{' and '.join(parents)}. "
            + (
                f"`within` can name: {', '.join(holders)}."
                if holders
                else "Leave out `within`."
            )
        )
    level = min(fitting, key=lambda one: len(_missing(one, codes, parents)))
    if missing := _missing(level, codes, parents):
        raise InvalidInput(
            f"A {name} needs its {' and '.join(missing)} in `within`, with a code, such "
            f"as '{missing[0]}:06'."
        )
    if codes == "*" and not level.all_at_once and name != "us":
        raise InvalidInput(
            f"This dataset does not give every {name} at once. Name them, such as "
            f"'{name}:06'."
        )
    places = {"for": f"{level.name}:{codes}"}
    if parents:
        # Census reads them from the largest to the smallest.
        order = [n for n in level.requires if n in parents]
        places["in"] = " ".join(f"{n}:{parents[n]}" for n in order)
    return places


def _column(name: str, label: str, number: bool, goes_with: Collection[str]) -> Column:
    margins = (f"{name}_M", re.sub(r"_[A-Z]+$", "_MOE", name))
    if name.endswith("E"):
        # "B19013_001E" has its margin of error in "B19013_001M".
        margins = (f"{name[:-1]}M", *margins)
    return Column(
        label,
        # The codes of places and categories are sometimes listed as numbers.
        number and not CODE_LABEL.search(label),
        next((m for m in margins if m in goes_with and m != name), None),
        f"{name}_F" if f"{name}_F" in goes_with else None,
    )


def _choose(asked: Sequence[str], known: Sequence[Variable]) -> dict[str, Column]:
    """Each variable, and after it its margin of error and its flag."""
    by_name = {v.name: v for v in known}
    owners = {a: v for v in known for a in v.attributes}
    chosen: dict[str, Column] = {}
    for name in asked:
        if variable := by_name.get(name):
            number = variable.number or name == "cell_value"
            column = _column(name, variable.label, number, set(variable.attributes))
        elif (owner := owners.get(name)) and owner.name == f"{name}_M":
            # The migration flows list the margin of error, and the estimate with it.
            label = owner.label.removesuffix(" margin of error")
            column = _column(name, label, owner.number, {owner.name})
        elif owner:
            label = f"Goes with {owner.name}: {owner.label}"
            column = Column(
                label,
                name == _column(owner.name, "", False, set(owner.attributes)).margin,
            )
        else:
            raise NotFound(
                f"The dataset has no variable {name[:80]!r}. Names are exact, capital "
                "letters included: take them from census_search_variables."
            )
        chosen[name] = column
        if column.margin:
            chosen[column.margin] = Column(f"Margin of error (90%) of {name}", True)
        if column.flag:
            chosen[column.flag] = Column(f"Why {name} is withheld, or what limits it")
    return chosen


def _check_required(known: Sequence[Variable], given: set[str]) -> None:
    missing = [v for v in known if v.required and v.name not in given]
    if missing:
        raise InvalidInput(
            "Census needs these in every request to this dataset, as `time`, in "
            f"`variables` or in `filters`: {', '.join(v.name for v in missing)}."
        )


def _number(text: str | None) -> str | float | None:
    try:
        return None if text is None else float(text)
    except ValueError:
        return text


def _read(
    raw: dict[str, str | None], chosen: dict[str, Column]
) -> tuple[dict[str, str | float | None], set[str], list[str]]:
    """A row, the notes that hold for many figures, and those about one."""
    row: dict[str, str | float | None] = dict(raw)
    notes: set[str] = set()
    single: list[str] = []
    for name in raw.keys() & chosen.keys():
        if chosen[name].number:
            row[name] = _number(raw[name])
    for name, column in chosen.items():
        value = row.get(name)
        if isinstance(value, str) and column.number and value in SYMBOLS:
            notes.add(f"{value} means {SYMBOLS[value]}.")
        if not isinstance(value, float):
            continue
        flag = (raw.get(column.flag or "") or "").strip()
        margin = _number(raw.get(column.margin or ""))
        if value in NOTES:
            notes.add(NOTES[int(value)])
            row[name] = None
        elif flag in FLAGS or (flag and value == 0):
            meaning = FLAGS.get(flag, "not a zero: see Census's list of symbols")
            notes.add(f"No figure where the flag is {flag}: {meaning}.")
            row[name] = None
        elif flag:
            notes.add(
                f"A figure with the flag {flag} has a limit: see Census's list of "
                "symbols for this dataset."
            )
        elif margin == OPEN_ENDED:
            place = f" in {raw['NAME']}" if raw.get("NAME") else ""
            single.append(f"{name}{place}: {open_ended(value)}")
            row[name] = None
    return row, notes, single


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
    if within and geography is None:
        raise InvalidInput(
            "`within` needs a `geography` too, such as 'county:*' within 'state:06'."
        )
    if geography is None and any(level.name == "us" for level in levels):
        geography = "us"
    if geography is not None:
        query |= _places(geography, levels, within)
    query |= {"time": time} if time else {}
    query |= filters
    answer, cached = await _ask(address, query)
    return _result(edition, chosen, query, answer, cached)


def _with_name(chosen: dict[str, Column], known: Sequence[Variable]) -> list[str]:
    """The name of each place comes first, in the datasets that have it."""
    # Most datasets list the name only as something that goes with the place's code.
    named = any(v.name == "NAME" or "NAME" in v.attributes for v in known)
    named = named and "NAME" not in chosen
    return ["NAME", *chosen] if named else list(chosen)


def _result(
    edition: Edition,
    chosen: dict[str, Column],
    query: dict[str, str],
    answer: Answer,
    cached: bool,
) -> ApiDataResult:
    family, year, address = edition
    header, *body = answer.table
    rows: list[dict[str, Any]] = []
    notes: set[str] = set()
    single: list[str] = []
    for cells in body:
        raw = {str(name): text for name, text in zip(header, cells, strict=True)}
        row, shared, about_one = _read(raw, chosen)
        rows.append(row)
        notes |= shared
        single += about_one
    if len(single) > MAX_FIGURE_NOTES:
        more = f"{len(single) - MAX_FIGURE_NOTES} more medians are open-ended too."
        single = [*single[:MAX_FIGURE_NOTES], more]
    if not rows:
        raise NotFound(f"{family.dataset} has no figures for this request.")
    when = f"{year} " if year else ""
    url = f"{address}?{urlencode(query)}"
    return ApiDataResult(
        dataset=family.dataset,
        title=family.title,
        year=year,
        columns=[ApiColumn(name=n, label=c.label) for n, c in chosen.items()],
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
            *single,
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
