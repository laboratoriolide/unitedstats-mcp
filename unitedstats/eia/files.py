"""Finds EIA's files, and downloads and reads the ones that a request needs."""

import asyncio
import re
from collections.abc import Callable
from contextlib import nullcontext
from datetime import UTC, datetime
from functools import partial
from typing import NamedTuple
from urllib.parse import quote, urljoin

from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, UpstreamError
from unitedstats.core.http import get_file, get_page
from unitedstats.core.shared import large_file, together
from unitedstats.eia import read
from unitedstats.eia.constants import (
    CACHE_SECONDS,
    ELECTRICITY,
    FILE_SECONDS,
    MAX_GENERATION_YEARS,
    Category,
    Frequency,
    Measure,
)
from unitedstats.eia.read import Contents

# The years are in the names: HS861M 2010-.xlsx is by month, and HS861 2010-.xlsx by year.
SALES = {"monthly": r"HS861M", "annual": r"HS861"}
GENERATION = {
    "monthly": "generation_monthly.xlsx",
    "annual": "annual_generation_state.xlsx",
}


class File(NamedTuple):
    url: str
    contents: Contents
    retrieved_at: datetime
    last_modified: datetime | None
    cached: bool

    @property
    def edition(self) -> str:
        """The day that the file gives for itself, or that EIA's site gives for it."""
        if self.contents.released:
            return self.contents.released
        if self.last_modified:
            return f"{self.last_modified:%Y-%m-%d}"
        return "not dated"


async def _load(url: str, part: str, reader: Callable[[bytes], Contents]) -> File:
    """A file, or its part: a year of generation by month is one, in a large file."""

    async def make() -> File:
        async with large_file() if part.isdecimal() else nullcontext():
            download, _ = await cache.load(url, lambda: get_file(url), FILE_SECONDS)
            contents = await asyncio.to_thread(reader, download.content)
        return File(
            url, contents, download.retrieved_at, download.last_modified, cached=False
        )

    file, cached = await cache.load(f"eia {url} {part}", make, CACHE_SECONDS)
    return file._replace(cached=cached)


async def _electricity(name: str) -> list[tuple[re.Match[str], str]]:
    """The files on EIA's page whose name matches, and their addresses."""

    async def make() -> str:
        return (await get_page(ELECTRICITY)).content.decode("utf-8", "replace")

    page, _ = await cache.load(ELECTRICITY, make, CACHE_SECONDS)
    found = {}
    for link in re.findall(r'href="([^"]+)"', page):
        if match := re.fullmatch(name, link.rsplit("/", 1)[-1]):
            found[urljoin(ELECTRICITY, quote(link, safe="/:%"))] = match
    if not found:
        raise UpstreamError(f"{ELECTRICITY} no longer links to the file this reads.")
    return [(match, url) for url, match in found.items()]


async def load(
    measure: Measure, frequency: Frequency, categories: list[str], first: int, last: int
) -> list[File]:
    """The files with these categories and years, or their part with them."""
    if measure.layout == "sales":
        name = SALES[frequency] + r"(?: |%20)(\d{4})-(\d{4})?\.xlsx"
        urls = [
            url
            for years, url in await _electricity(name)
            if int(years[1]) <= last and int(years[2] or last) >= max(first, 1990)
        ]
        reader = partial(read.read_sales, frequency=frequency)
        return await together([lambda u=u: _load(u, "", reader) for u in sorted(urls)])
    if measure.layout == "generation":
        [(_, url), *_] = await _electricity(re.escape(GENERATION[frequency]))
        if frequency == "annual":
            return [await _load(url, "", partial(read.read_generation, year=None))]
        years = range(max(first, 2001), min(last, datetime.now(UTC).year) + 1)
        if len(years) > MAX_GENERATION_YEARS:
            raise InvalidInput(
                f"Ask for at most {MAX_GENERATION_YEARS} years of generation by month, "
                "or for annual figures."
            )
        return [
            await _load(url, str(year), partial(read.read_generation, year=year))
            for year in years
        ]
    # A measure without categories has one file, and one figure for each place.
    kinds = [measure.categories[c] for c in categories] or [Category("")]
    keys = {
        measure.key.format(place=place, category=kind.code)
        for place in measure.places.values()
        for kind in list(measure.categories.values()) or kinds
    }
    urls = [
        measure.file.format(frequency=frequency[0].upper(), file=kind.file)
        for kind in kinds
    ]
    if measure.layout == "series":
        reader = partial(
            read.read_series, frequency=frequency, keys=keys, unit=measure.written
        )
    else:
        reader = partial(read.read_emissions, keys=keys, unit=measure.written)
    part = measure.key
    return await together(
        [lambda u=u: _load(u, part, reader) for u in dict.fromkeys(urls)]
    )
