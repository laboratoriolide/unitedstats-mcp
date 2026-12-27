"""Asks the FBI's Crime Data API, and keeps its answers for a few hours.

The key goes in a header, so it is in no address. The API is often unavailable for
seconds, and then writes "upstream connect error" where the figures should be, at times
with the status of a good answer.
"""

import json
import re
from datetime import UTC, datetime
from typing import Any, NamedTuple

from unitedstats.core import cache, keys
from unitedstats.core.errors import (
    InvalidInput,
    Refused,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.http import get_page
from unitedstats.core.models import Provenance
from unitedstats.fbi.constants import (
    AGENCY,
    API,
    CACHE_SECONDS,
    FIRST_YEAR,
    KEY,
    LICENCE,
    NOTICE,
    OFFENSES,
    Crime,
)

REFUSED = (
    f"The FBI's API did not accept the key in {KEY}. Check it, or get a free one at "
    f"{keys.KEYS[KEY].signup}"
)
UNKNOWN_FORM = "The FBI's API sent an answer in a form not known here."


class Answer(NamedTuple):
    body: dict[str, Any]
    url: str
    fetched_at: datetime
    cached: bool = False


class Figures(NamedTuple):
    """One value for each month, written '2026-11'. None if nobody reported."""

    place: str
    offenses: dict[str, int | None]
    clearances: dict[str, int | None]
    rates: dict[str, float | None]
    population: dict[str, int | None]
    covered: dict[str, int | None]
    updated: str | None


def _read(content: bytes) -> dict[str, Any]:
    try:
        body = json.loads(content)
    except ValueError:
        raise UpstreamUnavailable(
            "The FBI's API sent an error message in place of figures. This happens for "
            "moments at a time: try again in a minute."
        ) from None
    if not isinstance(body, dict):
        raise UpstreamError(UNKNOWN_FORM)
    return body


async def ask(path: str) -> Answer:
    """The answer to an address of the API, new or kept."""
    # Asked for even if the answer is kept, so that nobody reads it without a key.
    key = keys.get(KEY)
    if not re.fullmatch(r"[\w-]+", key, re.ASCII):
        # The error of a header that cannot be sent would repeat it.
        raise InvalidInput(REFUSED)
    url = f"{API}/{path}"

    async def make() -> Answer:
        try:
            page = await get_page(url, headers={"X-Api-Key": key})
        except Refused:
            raise InvalidInput(REFUSED) from None
        except (UpstreamError, UpstreamUnavailable) as exc:
            # The text of a failed connection is not written here.
            raise type(exc)(keys.hide(str(exc))) from None
        body = _read(page.content)
        # Before it is kept, so that an answer without figures is not kept for hours.
        if path.startswith("summarized/"):
            figures(body)
        elif not any(isinstance(rows, list) for rows in body.values()):
            raise UpstreamError(UNKNOWN_FORM)
        return Answer(body, url, page.retrieved_at)

    answer, cached = await cache.load(f"fbi:{path}", make, CACHE_SECONDS)
    return answer._replace(cached=cached)


def path_of(crime: Crime, place: str) -> str:
    """`place` is 'national', 'state/TX' or 'agency/RI0040900'.

    Always every month, so that one kept answer serves any period.
    """
    now = datetime.now(UTC)
    return (
        f"summarized/{place}/{OFFENSES[crime].code}?from=01-{FIRST_YEAR}&to={now:%m-%Y}"
    )


def _by_month(values: dict[str, Any] | None) -> dict[str, Any]:
    """'11-2026' -> '2026-11', in order."""
    return dict(sorted((f"{k[3:]}-{k[:2]}", v) for k, v in (values or {}).items()))


def figures(body: dict[str, Any]) -> Figures | None:
    """The figures of the place asked for, or nothing if the FBI has none.

    The rates of an agency come with those of its state and the nation. The counts are
    of the agency alone, so they say which of the names it is.
    """
    try:
        counts, rates = body["offenses"]["actuals"], body["offenses"]["rates"]
        people = body["populations"]
        names = [n.removesuffix(" Offenses") for n in counts if n.endswith(" Offenses")]
        if not names:
            return None
        (place,) = names
        return Figures(
            place,
            _by_month(counts[f"{place} Offenses"]),
            _by_month(counts[f"{place} Clearances"]),
            _by_month(rates[f"{place} Offenses"]),
            _by_month(people["population"].get(place)),
            _by_month(people["participated_population"].get(place)),
            body["cde_properties"]["last_refresh_date"]["UCR"],
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        raise UpstreamError(UNKNOWN_FORM) from None


def provenance(answer: Answer) -> Provenance:
    return Provenance(
        source=f"{AGENCY}, Crime Data API",
        url=answer.url,
        queried_at=answer.fetched_at,
        cached=answer.cached,
        limits="Months from 2021 on. The FBI allows 1,000 requests an hour for a key.",
        licence=LICENCE,
        notice=NOTICE,
    )
