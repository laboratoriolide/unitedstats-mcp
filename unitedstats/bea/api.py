"""Calls to BEA's data API, with the key in BEA_API_KEY.

BEA takes the key only in the address, and repeats the whole request in its answer. So
only the results leave this module.
"""

import asyncio
import json
import math
import re
import time
from collections import deque
from collections.abc import Callable, Coroutine
from datetime import datetime
from datetime import time as Clock
from typing import Any, NamedTuple

from unitedstats.core import cache, keys
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.http import get_page
from unitedstats.core.models import Provenance

KEY = "BEA_API_KEY"
API_URL = "https://apps.bea.gov/api/data"

# Each minute BEA grants a key 100 requests, 100 MB and 30 errors, and blocks it if it
# goes over. One call here can be three requests, because core/http.py tries again.
MINUTE = 60
MAX_CALLS = 30
MAX_FAILED = 9
# The next answer has to fit too.
MAX_BYTES = 60 * 1024**2
# BEA's guide says a block lasts about a minute, and its own program says an hour.
LONGEST_BLOCK = 60 * MINUTE

# 8:30 is BEA's hour, and some releases come at 10:00.
RELEASES = (Clock(8, 30), Clock(10, 0))
# How long to remember that BEA has nothing for a request. Asking again is an error more.
NOTHING_SECONDS = 10 * MINUTE

# bea.gov/help/faq/145, read 2026-12-22.
LICENCE = "Public domain. BEA asks to be cited as the source."
# apps.bea.gov/API/_pdf/bea_api_tos.pdf, read 2026-12-26.
NOTICE = (
    "This product uses the Bureau of Economic Analysis (BEA) Data API but is not "
    "endorsed or certified by BEA."
)
UNEXPECTED = "BEA answered in an unexpected shape."


class Reply(NamedTuple):
    results: dict[str, Any]
    retrieved_at: datetime


class Call(NamedTuple):
    at: float
    size: int
    failed: bool


class Allowance:
    """What the key was used for in the last minute, by everyone on this server."""

    def __init__(self) -> None:
        # BEA asks for one request at a time.
        self.turn = asyncio.Lock()
        self.calls: deque[Call] = deque()
        self.blocked_until = 0.0
        self.blocks = 0

    def check(self) -> None:
        now = time.monotonic()
        while self.calls and self.calls[0].at <= now - MINUTE:
            self.calls.popleft()
        wait = self.blocked_until - now
        if (
            len(self.calls) >= MAX_CALLS
            or sum(call.failed for call in self.calls) >= MAX_FAILED
            or sum(call.size for call in self.calls) >= MAX_BYTES
        ):
            wait = max(wait, self.calls[0].at + MINUTE - now)
        if wait > 0:
            raise UpstreamUnavailable(
                "BEA limits what a key may ask for each minute, and this server has "
                f"reached its share. Try again in {math.ceil(wait)} seconds."
            )

    def block(self) -> None:
        """BEA said that the key went over. Each time in a row, wait twice as long."""
        wait = min(MINUTE * 2**self.blocks, LONGEST_BLOCK)
        self.blocks += 1
        self.blocked_until = time.monotonic() + wait
        self.check()


allowance = Allowance()


async def call(method: str, **params: str) -> Reply:
    key = keys.get(KEY)
    query = {"UserID": key, "method": method, "ResultFormat": "JSON", **params}
    async with allowance.turn:
        allowance.check()
        size, failed = 0, True
        try:
            page = await get_page(API_URL, query)
            size = len(page.content)
            results = await asyncio.to_thread(_results, page.content, key)
            failed = False
        except UpstreamUnavailable as exc:
            if "HTTP 429" in str(exc):
                allowance.block()
            # The reason of a failed connection could hold the address.
            raise UpstreamUnavailable(keys.hide(str(exc))) from None
        finally:
            allowance.calls.append(Call(time.monotonic(), size, failed))
        allowance.blocks = 0
    return Reply(results, page.retrieved_at)


def _results(content: bytes, key: str) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # BEA's own program reads its answers this way.
        text = content.decode("latin-1")
    try:
        body = json.loads(text)["BEAAPI"]
        results = body.get("Results")
        if isinstance(results, list):
            results = results[0]
        error = body.get("Error") or (results or {}).get("Error")
    except (ValueError, LookupError, TypeError, AttributeError):
        # The first error holds the answer, and the answer the key.
        raise UpstreamError(UNEXPECTED) from None
    if error:
        _refuse(error, key)
    if not isinstance(results, dict):
        raise UpstreamError(UNEXPECTED)
    return results


def _refuse(error: Any, key: str) -> None:
    if isinstance(error, list):
        error = error[0]
    fields = error if isinstance(error, dict) else {}
    code = str(fields.get("APIErrorCode", ""))
    said = str(fields.get("APIErrorDescription") or fields.get("error") or "no reason")
    # BEA may write the key in capitals.
    said = re.sub(re.escape(key), f"<{KEY}>", said, flags=re.IGNORECASE).strip(" .")
    if code == "1":
        raise UpstreamUnavailable(
            f"BEA did not accept the key in {KEY}. A new key works only after its owner "
            f"opens the link in the email that brings it: {keys.KEYS[KEY].signup}"
        )
    if code == "7":
        allowance.block()
    raise NotFound(f"BEA gave no figures for this request. It says: {said}.")


async def load[T](
    name: str, make: Callable[[], Coroutine[Any, Any, T]]
) -> tuple[T, bool]:
    """Like `cache.load`, until BEA's next release. It also keeps that there is nothing.

    `name` never holds the key.
    """

    async def attempt() -> T | NotFound:
        try:
            return await make()
        except NotFound as exc:
            return exc

    name = f"bea|{name}"
    found, cached = await cache.load(name, attempt, cache.until_release(*RELEASES))
    if isinstance(found, NotFound):
        if not cached:
            cache.put(name, found, NOTHING_SECONDS)
        raise NotFound(str(found))
    return found, cached


def rows(results: dict[str, Any], name: str) -> list[dict[str, str]]:
    """A list in the answer, with the names of its fields in small letters.

    BEA sends a single item without the list around it, and its guide and its answers
    differ in the capitals of some names.
    """
    found = results.get(name) or []
    items = [found] if isinstance(found, dict) else found
    return [
        {k.lower(): "" if v is None else str(v).strip() for k, v in item.items()}
        for item in items
    ]


def period(text: str) -> str:
    """'2026Q3' -> '2026-Q3', '2026M11' -> '2026-11', '2026' as it is."""
    match = re.fullmatch(r"(\d{4})(?:Q([1-4])|M(\d{1,2}))?", text)
    if not match:
        raise UpstreamError(UNEXPECTED)
    year, quarter, month = match.groups()
    if quarter:
        return f"{year}-Q{quarter}"
    return f"{year}-{int(month):02d}" if month else year


def number(text: str) -> float | None:
    """None for what BEA writes where it gives no number, such as (NA) or (D)."""
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def why_missing(text: str) -> str:
    return CODES.get(
        text, f"BEA writes {text!r} and gives no number" if text else NO_ROW
    )


NO_ROW = "BEA has no row for this period"
# From BEA's own program, github.com/us-bea/beaapi, read 2026-12-26.
CODES = {
    "(NA)": "(NA): not available",
    "(D)": "(D): withheld to avoid disclosing data of single companies",
    "(NM)": "(NM): not meaningful",
}

SCALES = {3: "Thousands", 6: "Millions", 9: "Billions"}


def scaled(units: str, power: str) -> str:
    """The unit with the scale of the numbers. BEA gives it as a power of ten."""
    try:
        exponent = int(float(power or 0))
    except ValueError:
        raise UpstreamError(UNEXPECTED) from None
    word = SCALES.get(exponent, f"10^{exponent}")
    if exponent == 0 or word.lower().rstrip("s") in units.lower():
        return units
    return f"{word} of {units[:1].lower()}{units[1:]}"


Notes = list[tuple[str, str]]


def notes(results: dict[str, Any]) -> Notes:
    """Each note with the mark that points to it."""
    return [
        (row.get("noteref", ""), " ".join(row.get("notetext", "").split()))
        for row in rows(results, "Notes")
        if row.get("notetext")
    ]


def marks(text: str) -> set[str]:
    """'2 *' or 'T20305,T20305.4' -> the notes that a figure points to."""
    return set(re.split(r"[\s,]+", text)) - {""}


def notes_on(known: Notes, used: dict[str, set[str]], chosen: list[str]) -> list[str]:
    """The notes on what was chosen, saying which they are for when not for all.

    `used`: the marks on each line or place.
    """
    texts = []
    for mark, text in known:
        here = [name for name in chosen if mark in used.get(name, ())]
        if not here and any(mark in others for others in used.values()):
            continue
        if here and len(here) < len(chosen):
            names = ", ".join(here) if len(here) <= 6 else f"{len(here)} of them"
            text = f"{names}: {text}"
        texts.append(text)
    return list(dict.fromkeys(texts))


def require_key() -> None:
    """For check_answer: without the key a figure is not wrong, only not checked."""
    try:
        keys.get(KEY)
    except InvalidInput as exc:
        raise UpstreamUnavailable(str(exc)) from None


def provenance(retrieved_at: datetime, cached: bool) -> Provenance:
    return Provenance(
        source="bea-data-api",
        url=API_URL,
        queried_at=retrieved_at,
        cached=cached,
        limits="BEA grants a key 100 requests and 100 MB a minute. Everyone who uses "
        "this server shares them.",
        licence=LICENCE,
        notice=NOTICE,
    )
