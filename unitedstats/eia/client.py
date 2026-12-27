"""Calls to EIA's API, which asks for a personal key in the address of each one.

EIA repeats the key in its answers, so only the part with the data is kept.
https://www.eia.gov/opendata/documentation.php
"""

from datetime import datetime
from typing import Any, NamedTuple
from urllib.parse import urlencode

from unitedstats.core import cache, keys
from unitedstats.core.errors import NotPublic, UpstreamError, UpstreamUnavailable
from unitedstats.core.http import get_page
from unitedstats.eia.constants import API, KEY
from unitedstats.eia.parse import read_answer

type Query = dict[str, str | list[str]]


class Answer(NamedTuple):
    # What EIA calls the response, without the request it repeats.
    response: dict[str, Any]
    url: str
    retrieved_at: datetime
    cached: bool


def address(route: str, query: Query) -> str:
    """The address of a request, without the key."""
    url = f"{API}/{route}".rstrip("/")
    return f"{url}?{urlencode(query, doseq=True)}" if query else url


async def ask(route: str, query: Query, keep_seconds: float) -> Answer:
    keys.get(KEY)
    name = address(route, query)
    plain = address(route, {})

    async def read() -> tuple[dict[str, Any], datetime]:
        sent: dict[str, Any] = {**query, "api_key": keys.get(KEY)}
        try:
            page = await get_page(plain, sent)
        except (UpstreamError, UpstreamUnavailable) as exc:
            # The original error holds the whole address, so it is left out.
            raise explain(exc, plain) from None
        return read_answer(page.content, plain), page.retrieved_at

    (response, retrieved_at), cached = await cache.load(name, read, keep_seconds)
    return Answer(response, name, retrieved_at, cached)


def explain(exc: Exception, url: str) -> Exception:
    text = keys.hide(str(exc))
    if text.endswith(("HTTP 403.", "(HTTP 401).")):
        return NotPublic(
            f"EIA did not accept the key in {KEY}. Check it, or get another at "
            f"{keys.KEYS[KEY].signup}"
        )
    if text.endswith("HTTP 429."):
        return UpstreamUnavailable(
            "EIA has paused this key for a while, because of too many calls. Try later."
        )
    if text.endswith("HTTP 400."):
        return UpstreamError(f"EIA did not accept this request to {url} (HTTP 400).")
    return type(exc)(text)
