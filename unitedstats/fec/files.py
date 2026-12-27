"""Downloads FEC's two-year files and keeps the columns that the tools use."""

import asyncio
import io
import re
import time
import unicodedata
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any, NamedTuple

from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_file
from unitedstats.core.models import Provenance
from unitedstats.fec.constants import (
    BASE,
    CACHE_SECONDS,
    CANDIDATE_AMOUNTS,
    CANDIDATE_TEXTS,
    COMMITTEE_AMOUNTS,
    COMMITTEE_TEXTS,
    CRAWL_SECONDS,
    FIRST_YEAR,
    KINDS,
    LICENCE,
    NOTICE,
)

CANDIDATE_ID = re.compile(r"P\d{8}|[HS]\d[A-Z]{2}\d{5}")
COMMITTEE_ID = re.compile(r"C\d{8}")
# By then most committees have sent the first report of a new period.
FIRST_REPORTS = timedelta(days=120)
_next_turn = 0.0


class Candidate(NamedTuple):
    number: str
    name: str
    status: str
    party: str
    state: str
    district: str
    covers_to: str | None
    raised: float | None
    transfers_in: float | None
    spent: float | None
    transfers_out: float | None
    cash_start: float | None
    cash_left: float | None
    from_candidate: float | None
    candidate_loans: float | None
    debts: float | None
    from_individuals: float | None
    from_pacs: float | None
    from_party: float | None


class Committee(NamedTuple):
    number: str
    name: str
    kind: str
    designation: str
    covers_to: str | None
    raised: float | None
    transfers_in: float | None
    from_individuals: float | None
    from_committees: float | None
    spent: float | None
    transfers_out: float | None
    cash_start: float | None
    cash_left: float | None
    debts: float | None
    to_committees: float | None
    independent_spending: float | None


class Link(NamedTuple):
    candidate: str
    # The year of the election the candidate runs in.
    election: int
    committee: str
    kind: str
    designation: str


class Table[T](NamedTuple):
    rows: tuple[T, ...]
    url: str
    retrieved_at: datetime
    # When FEC last wrote the file.
    edition: date | None
    # Amounts that are 0 on every row: the file of that period does not have them.
    absent: tuple[str, ...] = ()
    cached: bool = False

    @property
    def written(self) -> str:
        return f"file of {self.edition}" if self.edition else "file without a date"

    @property
    def provenance(self) -> Provenance:
        return Provenance(
            source="fec",
            url=self.url,
            queried_at=self.retrieved_at,
            cached=self.cached,
            licence=LICENCE,
            notice=NOTICE,
        )

    def citation(self, title: str, period: int) -> str:
        return (
            f"Federal Election Commission, {title}, {two_years(period)}, {self.url}, "
            f"{self.written}, retrieved {self.retrieved_at:%Y-%m-%d}."
        )


def two_years(period: int) -> str:
    return f"{period - 1}-{period}"


def check_period(year: int | None, first: int = FIRST_YEAR) -> int:
    """The even year that ends the two years."""
    today = datetime.now(UTC)
    if year is None:
        year = (today - FIRST_REPORTS).year
    if not first - 1 <= year <= today.year:
        raise InvalidInput(
            f"FEC's files go from {first - 1} to {today.year}, not {year}."
        )
    return year + year % 2


def words(name: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z0-9]+", plain.lower().replace("'", "")))


def address(name: str, period: int) -> str:
    return f"{BASE}{period}/{name}{period % 100:02}.zip"


async def _take_turn() -> None:
    """Wait until ten seconds after the last request, as FEC's robots.txt asks."""
    global _next_turn
    now = time.monotonic()
    turn = max(now, _next_turn)
    _next_turn = turn + CRAWL_SECONDS
    await asyncio.sleep(turn - now)


def _amount(text: str) -> float | None:
    return float(text) if text.strip() else None


def _day(text: str) -> str | None:
    """'12/31/2024' -> '2024-12-31'."""
    if not text.strip():
        return None
    return datetime.strptime(text, "%m/%d/%Y").date().isoformat()


def _split(content: bytes, columns: int) -> list[list[str]]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        text = archive.read(archive.namelist()[0]).decode("utf-8", "replace")
    rows = [line.split("|") for line in text.splitlines() if line]
    if not rows or any(len(row) != columns for row in rows):
        raise ValueError(f"rows without {columns} columns")
    return rows


def _read[T](
    rows: list[list[str]],
    make: Callable[..., T],
    texts: dict[str, int],
    amounts: dict[str, int],
) -> tuple[tuple[T, ...], tuple[str, ...]]:
    absent = tuple(
        name for name, at in amounts.items() if not any(_amount(r[at]) for r in rows)
    )
    found = []
    for row in rows:
        fields: dict[str, Any] = {name: row[at].strip() for name, at in texts.items()}
        fields |= {
            name: None if name in absent else _amount(row[at])
            for name, at in amounts.items()
        }
        found.append(make(**fields | {"covers_to": _day(fields["covers_to"])}))
    return tuple(found), absent


def _candidates(content: bytes) -> tuple[tuple[Candidate, ...], tuple[str, ...]]:
    return _read(_split(content, 30), Candidate, CANDIDATE_TEXTS, CANDIDATE_AMOUNTS)


def _committees(content: bytes) -> tuple[tuple[Committee, ...], tuple[str, ...]]:
    # Only committees: other filers can be one person.
    rows = [row for row in _split(content, 27) if row[2] in KINDS]
    return _read(rows, Committee, COMMITTEE_TEXTS, COMMITTEE_AMOUNTS)


def _links(content: bytes) -> tuple[tuple[Link, ...], tuple[str, ...]]:
    rows = _split(content, 7)
    return tuple(Link(r[0], int(r[1]), *r[3:6]) for r in rows), ()


async def _load[T](
    name: str,
    period: int,
    parse: Callable[[bytes], tuple[tuple[T, ...], tuple[str, ...]]],
) -> Table[T]:
    url = address(name, period)

    async def make() -> Table[T]:
        await _take_turn()
        try:
            file = await get_file(url)
        except NotFound:
            raise NotFound(f"FEC has no file for {two_years(period)} yet.") from None
        try:
            rows, absent = await asyncio.to_thread(parse, file.content)
        except (ValueError, IndexError, zipfile.BadZipFile) as exc:
            raise UpstreamError(f"{url} has a new layout.") from exc
        edition = file.last_modified.date() if file.last_modified else None
        return Table(rows, url, file.retrieved_at, edition, absent)

    table, cached = await cache.load(url, make, CACHE_SECONDS)
    return table._replace(cached=cached)


async def candidates(period: int) -> Table[Candidate]:
    return await _load("weball", period, _candidates)


async def committees(period: int) -> Table[Committee]:
    return await _load("webk", period, _committees)


async def links(period: int) -> Table[Link]:
    return await _load("ccl", period, _links)


def adds_up(row: Candidate | Committee) -> bool | None:
    """Whether the money at the start, plus in, minus out, is what is left."""
    if None in (row.raised, row.spent, row.cash_start, row.cash_left):
        return None
    raised, spent = row.raised or 0, row.spent or 0
    start, left = row.cash_start or 0, row.cash_left or 0
    largest = max(raised, spent, abs(left))
    return abs(start + raised - spent - left) <= max(1000, largest / 20)
