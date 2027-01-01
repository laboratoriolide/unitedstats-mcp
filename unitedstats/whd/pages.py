"""Reads the Division's web pages. Anything unexpected in one is an error."""

import calendar
import re
from datetime import date, datetime
from html.parser import HTMLParser
from typing import NamedTuple

from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import get_page
from unitedstats.core.models import Provenance
from unitedstats.whd.constants import (
    CACHE_SECONDS,
    LICENCE,
    NATION,
    NOTICE,
    OTHER_NAMES,
    PLACES,
)

MONTHS = "|".join(calendar.month_name[1:])
UPDATED = re.compile(
    rf"(?:Updated |last revised (?:on|in)? ?|^)((?:{MONTHS})(?: \d{{1,2}},)? \d{{4}})\.?$"
)
# The day that the rates of a page are for, in the title of a table or on its own line.
EFFECTIVE = re.compile(
    rf"\(?Effective(?: Date:)? ((?:{MONTHS}) \d{{1,2}}, \d{{4}})\)?$"
)
DOLLARS = re.compile(r"\$(\d{1,2}\.\d\d)")
# More than this for an hour is a misreading.
HIGHEST = 60


class Block(NamedTuple):
    """A paragraph or heading outside the tables."""

    tag: str
    kind: str  # its class
    section: str  # the id of the element it is in
    text: str


class Cell(NamedTuple):
    text: str
    notes: tuple[str, ...]  # numbers of its footnotes
    span: int


class Table(NamedTuple):
    caption: str
    rows: list[list[Cell]]


class Page(NamedTuple):
    url: str
    blocks: list[Block]
    tables: list[Table]
    updated: str  # '2026-11-05', or '2025-01' if the page gives no day
    retrieved_at: datetime
    cached: bool = False
    effective: str = ""  # the day its rates are for, if the page says it


def clean(text: str) -> str:
    return " ".join(text.replace("\ufffd", "").split())


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[Block] = []
        self.tables: list[Table] = []
        self.sections: list[str] = []
        self.open: tuple[str, str] | None = None  # tag and class of the block
        self.text = ""
        self.notes: list[str] = []
        self.in_table = self.in_note = False
        self.span = 1

    def _end_block(self) -> None:
        if self.open and (text := clean(self.text)):
            section = next((s for s in reversed(self.sections) if s), "")
            self.blocks.append(Block(*self.open, section, text))
        self.open, self.text = None, ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = {name: value or "" for name, value in attrs}
        if tag == "div":
            self.sections.append(given.get("id", ""))
        if tag == "table":
            self._end_block()
            self.in_table = True
            self.tables.append(Table("", []))
        elif tag == "tr" and self.in_table:
            self.tables[-1].rows.append([])
        elif tag in ("td", "th", "caption") and self.in_table:
            self.text, self.notes = "", []
            self.span = int(given.get("colspan") or 1)
        elif tag in ("p", "h2", "h3") and not self.in_table:
            self._end_block()
            self.open = (tag, given.get("class", ""))
        elif tag == "sup" and self.in_table:
            self.in_note = True
        if tag in ("br", "p"):
            self.text += " "

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.in_table and self.tables[-1].rows:
            cell = Cell(clean(self.text), tuple(self.notes), self.span)
            self.tables[-1].rows[-1].append(cell)
        elif tag == "caption" and self.in_table:
            self.tables[-1] = self.tables[-1]._replace(caption=clean(self.text))
        elif tag == "table":
            self.in_table, self.text = False, ""
        elif tag in ("p", "h2", "h3", "div") and not self.in_table:
            self._end_block()
        elif tag == "sup":
            self.in_note = False
        if tag == "div" and self.sections:
            self.sections.pop()

    def handle_data(self, data: str) -> None:
        if self.in_note:
            self.notes += data.split()
        else:
            self.text += data


def broken(url: str, what: str) -> UpstreamError:
    return UpstreamError(
        f"{url} no longer has the layout this server knows: {what}. No wage is given, "
        "because it could be wrong. Read the page itself."
    )


def _date(text: str) -> str:
    form = "%B %d, %Y" if "," in text else "%B %Y"
    found = datetime.strptime(text, form)
    return f"{found:%Y-%m-%d}" if "," in text else f"{found:%Y-%m}"


async def load(url: str, dated: bool = True) -> Page:
    """`dated` is False for the one page that does not say when it was revised."""

    async def make() -> Page:
        download = await get_page(url)
        reader = _Reader()
        reader.feed(download.content.decode("utf-8", "replace"))
        dates = {
            _date(match[1])
            for block in reader.blocks
            if (match := UPDATED.search(block.text))
        }
        if dated and not dates:
            raise broken(url, "it does not say when it was updated")
        titles = [table.caption for table in reader.tables]
        titles += [b.text for b in reader.blocks if b.text.startswith("Effective")]
        effective = {_date(m[1]) for t in titles if (m := EFFECTIVE.search(t))}
        if len(effective) > 1:
            raise broken(url, "it gives two days for its rates")
        return Page(
            url,
            reader.blocks,
            reader.tables,
            max(dates, default=""),
            download.retrieved_at,
            effective=max(effective, default=""),
        )

    page, cached = await cache.load(f"whd:{url}", make, CACHE_SECONDS)
    return page._replace(cached=cached)


def provenance(page: Page) -> Provenance:
    return Provenance(
        source="WHD web page",
        url=page.url,
        queried_at=page.retrieved_at,
        cached=page.cached,
        licence=LICENCE,
        notice=NOTICE,
    )


def day(page: Page) -> date:
    """When the page was read."""
    return page.retrieved_at.date()


def place_named(text: str) -> str | None:
    """The place a page or a caller names, as this server writes it."""
    key = clean(text).strip("*: ").lower()
    if key in OTHER_NAMES:
        return OTHER_NAMES[key]
    names = {NATION.lower(): NATION}
    for name, code in PLACES.items():
        names |= {name.lower(): name, code.lower(): name}
    return names.get(key)


class Rate(NamedTuple):
    rate: float
    applies_to: str | None


def read_rates(url: str, where: str, text: str) -> list[Rate]:
    """'$17.00 (New York City); $16.00 (remainder of the state)', or one rate alone."""
    rates = []
    for part in re.split(r"; ?(?=\$)", text):
        match = re.fullmatch(r"\$(\d{1,2}\.\d\d)(?: \((.+)\))?", part.strip())
        if not match or not 0 < float(match[1]) < HIGHEST:
            raise broken(url, f"the rate of {where} reads {text!r}")
        rates.append(Rate(float(match[1]), match[2]))
    if len(rates) > 1 and not all(rate.applies_to for rate in rates):
        raise broken(url, f"the rate of {where} reads {text!r}")
    return rates


def check_places(url: str, found: set[str], expected: set[str]) -> None:
    if missing := expected - found:
        raise broken(url, f"it has nothing for {', '.join(sorted(missing))}")
