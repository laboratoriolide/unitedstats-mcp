"""Reads the answers of EIA's API."""

import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from unitedstats.core.errors import UpstreamError
from unitedstats.eia.constants import Frequency

PERIODS: dict[Frequency, re.Pattern[str]] = {
    "daily": re.compile(r"\d{4}-\d\d-\d\d"),
    "weekly": re.compile(r"\d{4}-\d\d-\d\d"),
    "monthly": re.compile(r"\d{4}-\d\d"),
    "quarterly": re.compile(r"\d{4}-Q[1-4]"),
    "annual": re.compile(r"\d{4}"),
}


def read_answer(content: bytes, url: str) -> dict[str, Any]:
    try:
        response = json.loads(content)["response"]
    except (ValueError, KeyError, TypeError):
        # EIA's text may repeat the key.
        raise UpstreamError(f"{url} did not answer as documented.") from None
    if not isinstance(response, dict):
        raise UpstreamError(f"{url} did not answer as documented.")
    return response


def number(text: Any) -> float | None:
    """EIA writes numbers as text, and codes such as 'W' where it has none."""
    try:
        value = float(str(text).replace(",", ""))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def read_rows(
    response: Mapping[str, Any],
    wanted: Mapping[str, Sequence[str]],
    column: str,
    frequency: Frequency,
    url: str,
) -> tuple[dict[tuple[str, ...], dict[str, float | None]], str]:
    """The figures by their facets and period, and their unit as EIA writes it.

    Any row that was not asked for means that EIA read the request in another way.
    """
    rows = response.get("data")
    if not isinstance(rows, list):
        raise UpstreamError(f"{url} answered without data.")
    if int(number(response.get("total")) or 0) > len(rows):
        raise UpstreamError(
            f"{url} has {response['total']} figures for this and gave {len(rows)}. Ask "
            "for fewer places, categories or years."
        )
    found: dict[tuple[str, ...], dict[str, float | None]] = {}
    units = set()
    for row in rows:
        facets = tuple(str(row.get(name)) for name in wanted)
        period = str(row.get("period"))
        asked = all(
            value in known for value, known in zip(facets, wanted.values(), strict=True)
        )
        if not (asked and column in row and PERIODS[frequency].fullmatch(period)):
            raise UpstreamError(
                f"{url} answered with figures that were not asked for, or in another "
                "form than the documented one."
            )
        value = number(row[column])
        months = found.setdefault(facets, {})
        if months.setdefault(period, value) != value:
            raise UpstreamError(f"{url} gave two figures for {facets} in {period}.")
        named = (row.get(n) for n in (f"{column}-units", "units", "unit"))
        units.add(next((str(unit) for unit in named if unit), ""))
    if len(units) > 1:
        raise UpstreamError(f"{url} mixes units: {', '.join(sorted(units))}.")
    return found, next(iter(units), "")
