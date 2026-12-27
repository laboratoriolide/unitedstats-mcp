"""Reads DOL's weekly news release, a PDF, and checks every table it takes from it.

A PDF has no columns, only text in some order. So each number is compared with another
that the release prints: changes, averages, totals and the first paragraph. One that
does not agree is an error, never a figure.
"""

import asyncio
import io
import re
from datetime import date, datetime, timedelta
from typing import NamedTuple

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import get_file
from unitedstats.dol import constants
from unitedstats.dol.constants import RELEASE, STATES

WEEK = timedelta(days=7)
YEAR = 52 * WEEK


class NationFigures(NamedTuple):
    initial: int
    initial_average: int
    insured: int | None
    insured_average: int | None
    rate: float | None


class Unadjusted(NamedTuple):
    initial: int | None = None
    insured: int | None = None
    rate: float | None = None


class StateFigures(NamedTuple):
    """The advance figures, and those of the week before each."""

    initial: int
    insured: int
    initial_before: int
    insured_before: int
    # Which of the four, by name, are estimates.
    estimated: frozenset[str]


class Release(NamedTuple):
    released: date
    # By the Saturday the week ends on, oldest first. Seasonally adjusted.
    nation: dict[date, NationFigures]
    unadjusted: dict[date, Unadjusted]
    # None when the table of the states cannot be read safely.
    states: dict[str, StateFigures] | None
    retrieved_at: datetime

    @property
    def newest(self) -> date:
        return max(self.nation)


N = r"[+-]?[\d,]*\.?\d+%?"
DAY = r"[A-Z][a-z]+ \d{1,2}"
ROW = re.compile(
    rf"({DAY}, \d{{4}}) ({N}) ({N}) ({N})(?: ({N}) ({N}) ({N}) ({N}))?(?= {DAY},|$)"
)
# The longest first, so that West Virginia is not taken for Virginia.
NAME = f"({'|'.join(sorted(STATES, key=len, reverse=True))})"
ADVANCE_ROW = re.compile(rf"{NAME} ?(\**)" + rf" ({N})" * 6)
# Initial claims and two changes, two federal programs, insured unemployment, its rate.
STATE_ROW = re.compile(
    rf"{NAME} ?(\**) ({N}) ?(\**) {N} {N} \d+ \d+ ({N}) ?(\**) \d+\.\d\b"
)


def _need(true: bool, what: str) -> None:
    if not true:
        raise ValueError(what)


def _number(text: str) -> float:
    return float(text.replace(",", "").rstrip("%"))


def _whole(text: str) -> int:
    return int(text.replace(",", ""))


def _thousands(text: str) -> int:
    return round(_number(text) * 1000)


def _date(text: str) -> date:
    return datetime.strptime(text, "%B %d, %Y").date()


def _says(day: date) -> str:
    """As the tables name a week, without its year."""
    return f"{day:%B} {day.day}"


def _find(pattern: str, text: str, what: str) -> re.Match[str]:
    found = re.search(pattern, text)
    if not found:
        raise ValueError(f"no {what}")
    return found


def _page(pages: list[str], heading: str) -> str:
    found = [page for page in pages if heading in page]
    _need(len(found) == 1, f"{len(found)} pages with the heading {heading!r}")
    return found[0]


def _nation(page: str) -> dict[date, NationFigures]:
    rows = ROW.findall(page)
    _need(len(rows) > 50, f"{len(rows)} weeks in the national table")
    _need(len(rows) == len(re.findall(rf"{DAY}, \d{{4}}", page)), "an unread week")
    weeks: dict[date, NationFigures] = {}
    for day, initial, _, average, insured, _, insured_average, rate in rows:
        weeks[_date(day)] = NationFigures(
            _thousands(initial),
            _thousands(average),
            _thousands(insured) if insured else None,
            _thousands(insured_average) if insured else None,
            _number(rate) if insured else None,
        )
    days = list(weeks)
    first = days[0]
    _need(days == [first + WEEK * n for n in range(len(rows))], "weeks out of order")
    late = [day for day, week in weeks.items() if week.insured is None]
    _need(late == days[-1:], "insured unemployment missing in other weeks")
    # Column of the figure, and of its change and its average.
    for at, change_at, average_at in ((1, 2, 3), (4, 5, 6)):
        kept = [row for row in rows if row[at]]
        values = [_thousands(row[at]) for row in kept]
        for n, row in enumerate(kept):
            if n >= 1:
                agrees = values[n] - values[n - 1] == _thousands(row[change_at])
                _need(agrees, f"the change to {row[0]} does not fit")
            if n >= 3:
                mean = sum(values[n - 3 : n + 1]) / 4
                agrees = mean == _thousands(row[average_at])
                _need(agrees, f"the average of {row[0]} does not fit")
    return weeks


def _summary(page: str, nation: dict[date, NationFigures]) -> dict[date, Unadjusted]:
    """The unadjusted figures, once the adjusted ones agree with the national table."""
    newest = max(nation)
    found: dict[date, Unadjusted] = {}

    def row(label: str) -> list[float]:
        cells = _find(
            re.escape(label) + rf"\d? ({N}) ({N}) ({N}) ({N}) ({N})", page, label
        ).groups()
        now, before, change, earlier, year_ago = map(_number, cells)
        # Rates are rounded, so their change can differ in the last digit.
        _need(abs(now - before - change) < 0.11, f"the change in {label} does not fit")
        return [now, before, earlier, year_ago]

    for field, title, last in (
        ("initial", "Initial Claims", newest),
        ("insured", "Insured Unemployment", newest - WEEK),
    ):
        days = [last, last - WEEK, last - 2 * WEEK, last - YEAR]
        heading = (
            f"WEEK ENDING {_says(days[0])} {_says(days[1])} Change {_says(days[2])} "
            f"Prior Year1 {title} (SA)"
        )
        _need(heading in page, f"the heading {heading!r}")
        adjusted = row(f"{title} (SA)")
        rates = [
            row(f"{title} Rate ({a})") for a in ("SA", "NSA") if field != "initial"
        ]
        for n, day in enumerate(days):
            week = nation.get(day)
            _need(week is not None, f"the week of {day}")
            _need(getattr(week, field) == adjusted[n], f"{title} of {day} differs")
            if rates:
                _need(week is not None and week.rate == rates[0][n], f"rate of {day}")
        for n, (day, value) in enumerate(zip(days, row(f"{title} (NSA)"), strict=True)):
            known = found.get(day, Unadjusted())._replace(**{field: int(value)})
            found[day] = known._replace(rate=rates[1][n]) if rates else known
    return found


def _headline(page: str, nation: dict[date, NationFigures]) -> date:
    """The date of the release, once its first paragraph agrees with the table."""
    *_, before, newest = nation
    for text, value in (
        (
            (
                rf"In the week ending {_says(newest)}, the advance figure for "
                rf"seasonally adjusted initial claims was ({N}),? "
            ),
            nation[newest].initial,
        ),
        (
            (
                r"seasonally adjusted insured unemployment during the week ending "
                rf"{_says(before)} was ({N}),? "
            ),
            nation[before].insured,
        ),
    ):
        stated = _whole(_find(text, page, "headline sentence")[1])
        _need(stated == value, f"the headline says {stated:,}, and the table {value:,}")
    released = _date(
        _find(rf"\(Eastern\) \w+day, ({DAY}, \d{{4}})", page, "release date")[1]
    )
    _need(newest < released, "a release from before its newest week")
    return released


def _states(
    advance: str, table: str, unadjusted: dict[date, Unadjusted], newest: date
) -> dict[str, StateFigures]:
    heading = (
        f"Initial Claims Filed During Week Ended {_says(newest)} Insured Unemployment "
        f"For Week Ended {_says(newest - WEEK)}"
    )
    _need(heading in advance, f"the heading {heading!r}")
    rows = {row[0]: row[1:] for row in ADVANCE_ROW.findall(advance)}
    before = {row[0]: row[1:] for row in STATE_ROW.findall(table)}
    _need(rows.keys() == before.keys() == STATES.keys(), "a place without its row")
    found = {}
    for name, (star, *cells) in rows.items():
        now, last, change, insured, insured_last, insured_change = map(_whole, cells)
        _need(now - last == change, f"the change of {name} does not fit")
        _need(insured - insured_last == insured_change, f"the change of {name}")
        name_star, initial, initial_star, claimed, claimed_star = before[name]
        same = (_whole(initial), _whole(claimed)) == (last, insured_last)
        _need(same, f"the two tables differ on {name}")
        marks = {
            "initial": star,
            "insured": star,
            "initial_before": name_star or initial_star,
            "insured_before": name_star or claimed_star,
        }
        estimated = frozenset(figure for figure, mark in marks.items() if mark)
        found[name] = StateFigures(now, insured, last, insured_last, estimated)
    last_week = newest - WEEK
    for field, total in (
        ("initial", unadjusted[newest].initial),
        ("insured", unadjusted[last_week].insured),
        ("initial_before", unadjusted[last_week].initial),
        ("insured_before", unadjusted[last_week - WEEK].insured),
    ):
        whole = sum(getattr(figures, field) for figures in found.values())
        _need(whole == total, f"the states add up to {whole:,}, and not to {total:,}")
    return found


def parse(pages: list[str], retrieved_at: datetime) -> Release:
    """`pages` is the text of each. Tables are found by heading, not by page number."""
    pages = [" ".join(page.split()) for page in pages]
    try:
        nation = _nation(_page(pages, "Seasonally Adjusted US Weekly UI Claims (in th"))
        summary = _page(pages, "UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS")
        unadjusted = _summary(summary, nation)
        released = _headline(_page(pages, "SEASONALLY ADJUSTED DATA In the"), nation)
    except (ValueError, LookupError) as exc:
        raise UpstreamError(
            f"DOL's weekly release ({RELEASE}) has an unexpected layout, so no figure "
            f"was taken from it: {exc}. Read it there."
        ) from exc
    # Some releases, such as those of 2026-01-08 and 2026-11-25, have this page as a
    # picture of a sheet, whose numbers come out apart from the states' names. It was so
    # in 2 of 6 releases read, so this is not rare.
    states: dict[str, StateFigures] | None
    try:
        states = _states(
            _page(pages, "Advance State Claims - Not Seasonally Adjusted"),
            _page(pages, "INITIAL CLAIMS FILED DURING WEEK ENDED"),
            unadjusted,
            max(nation),
        )
    except (ValueError, LookupError):
        states = None
    return Release(released, nation, unadjusted, states, retrieved_at)


def read(content: bytes, retrieved_at: datetime) -> Release:
    try:
        pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
    except (PyPdfError, ValueError, LookupError) as exc:
        raise UpstreamError(f"{RELEASE} cannot be read as a PDF: {exc}") from exc
    return parse(pages, retrieved_at)


async def load() -> tuple[Release, bool]:
    async def make() -> Release:
        file = await get_file(RELEASE)
        return await asyncio.to_thread(read, file.content, file.retrieved_at)

    keep = cache.until_release(constants.RELEASE_TIME)
    return await cache.load(RELEASE, make, keep)
