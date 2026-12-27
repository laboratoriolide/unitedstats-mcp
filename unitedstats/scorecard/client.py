"""Asks the College Scorecard API, with the person's own key, and reads its dictionary.

The key goes in a header, so no address holds it.
"""

import asyncio
import io
import json
import re
from collections.abc import Sequence
from datetime import datetime
from typing import Any, NamedTuple
from urllib.parse import urlencode
from zipfile import BadZipFile

from openpyxl import load_workbook

from unitedstats.core import cache, keys
from unitedstats.core.errors import InvalidInput, UpstreamError, UpstreamUnavailable
from unitedstats.core.http import get_file, get_page
from unitedstats.core.models import Provenance
from unitedstats.core.shared import together
from unitedstats.scorecard import constants
from unitedstats.scorecard.constants import ABOUT, KEY, SCHOOL_FIELDS

Row = dict[str, Any]

ALL_FIELDS = (
    *SCHOOL_FIELDS,
    *(
        field
        for about in ABOUT.values()
        for source in about.sources
        for field in (source.field, source.students)
        if field
    ),
)


class Page(NamedTuple):
    rows: list[Row]
    total: int
    retrieved_at: datetime


class Reply(NamedTuple):
    rows: list[Row]
    url: str
    retrieved_at: datetime
    cached: bool

    @property
    def provenance(self) -> Provenance:
        return Provenance(
            source="College Scorecard API",
            url=self.url,
            queried_at=self.retrieved_at,
            cached=self.cached,
            limits="The address works with a key of your own: &api_key=YOUR_KEY.",
            licence=constants.LICENCE,
        )


def address(query: dict[str, str]) -> str:
    return f"{constants.SCHOOLS}?{urlencode(query, safe=',')}"


def _parse(content: bytes) -> tuple[list[Row], int]:
    try:
        reply = json.loads(content)
        rows, total = reply["results"], int(reply["metadata"]["total"])
        complete = all(isinstance(row["id"], int) for row in rows)
    except (KeyError, TypeError, ValueError) as exc:
        raise UpstreamError(
            f"{constants.SCHOOLS} did not answer in the expected form."
        ) from exc
    if not complete:
        raise UpstreamError(f"{constants.SCHOOLS} gave a college without an ID.")
    return rows, total


async def _ask(query: dict[str, str]) -> tuple[Page, bool]:
    key = keys.get(KEY)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise InvalidInput(
            f"{KEY} is not a key: it has characters that no key of api.data.gov has. "
            "Copy it again."
        )

    async def read() -> Page:
        try:
            page = await get_page(constants.SCHOOLS, query, {"X-Api-Key": key})
        except UpstreamUnavailable as exc:
            if "HTTP 429" in str(exc):
                raise UpstreamUnavailable(
                    f"The key in {KEY} has used its requests for now. api.data.gov "
                    "allows 1,000 an hour: try again later."
                ) from None
            raise UpstreamUnavailable(keys.hide(str(exc))) from None
        except UpstreamError as exc:
            if "HTTP 403" in str(exc) or "HTTP 401" in str(exc):
                raise InvalidInput(
                    f"api.data.gov did not accept the key in {KEY}. Check it, or get a "
                    f"free one at {keys.KEYS[KEY].signup}"
                ) from None
            raise UpstreamError(keys.hide(str(exc))) from None
        return Page(*_parse(page.content), page.retrieved_at)

    # The key is not part of the name, so it is never kept with the data.
    return await cache.load(address(query), read, constants.CACHE_SECONDS)


async def fetch(query: dict[str, str]) -> Reply:
    """Every college that fits, from as many pages as it takes."""
    query = {
        **query,
        "fields": ",".join(ALL_FIELDS),
        "per_page": str(constants.PER_PAGE),
    }
    first, cached = await _ask(query)
    pages = -(-first.total // constants.PER_PAGE)
    if pages > constants.MAX_PAGES:
        raise InvalidInput(f"{first.total} colleges fit, too many. Ask for fewer.")

    async def more(number: int) -> tuple[Page, bool]:
        return await _ask({**query, "page": str(number)})

    rest = await together([lambda n=n: more(n) for n in range(1, pages)])
    rows = [row for page in (first, *(p for p, _ in rest)) for row in page.rows]
    if len({row["id"] for row in rows}) != len(rows) or len(rows) != first.total:
        raise UpstreamError(
            f"{constants.SCHOOLS} gave {len(rows)} of {first.total} colleges."
        )
    return Reply(rows, address(query), first.retrieved_at, cached)


def ids_query(ids: Sequence[int]) -> dict[str, str]:
    return {"id": ",".join(map(str, sorted(set(ids))))}


async def fetch_ids(ids: Sequence[int]) -> Reply:
    return await fetch(ids_query(ids))


def read_cohorts(content: bytes) -> dict[str, str]:
    """For each variable, the students and years behind its newest figure."""
    book = load_workbook(io.BytesIO(content), read_only=True)
    rows = book[constants.DICTIONARY_SHEET].iter_rows(values_only=True)
    found = {str(row[0]): " ".join(str(row[1]).split()) for row in rows if row[0]}
    return {s.variable: found[s.variable] for a in ABOUT.values() for s in a.sources}


async def cohorts() -> dict[str, str]:
    async def read() -> dict[str, str]:
        file = await get_file(constants.DICTIONARY)
        try:
            return await asyncio.to_thread(read_cohorts, file.content)
        except (BadZipFile, LookupError, OSError, TypeError, ValueError) as exc:
            raise UpstreamError(
                f"{constants.DICTIONARY} is not laid out as expected: {exc}"
            ) from exc

    return (await cache.load(constants.DICTIONARY, read, constants.CACHE_SECONDS))[0]
