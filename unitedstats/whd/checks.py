"""Reads minimum wages again for check_answer and calc_real_values."""

from calendar import monthrange
from datetime import date, timedelta

from unitedstats.answer_check.periods import parts
from unitedstats.answer_check.reading import read_each
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.errors import InvalidInput, UpstreamError
from unitedstats.core.models import Provenance
from unitedstats.whd import current, history, tipped
from unitedstats.whd.constants import NATION, NOT_IN_HISTORY
from unitedstats.whd.pages import Page, day, provenance

FORM = (
    "'state/Texas' for the rate now, 'history/Texas' by year, 'tipped/Texas' for the "
    "cash wage of tipped workers, or 'federal'"
)
UNITS = "U.S. dollars per hour"
# Months in which a page can already have the rates of January 1 or July 1.
BEFORE_A_CHANGE = ("12", "06")
Read = tuple[ReadSeries, list[Provenance]]


def _in_force(page: Page, effective: str) -> set[str]:
    """The day, month and year that the rates are for, and those up to the day read.

    It says nothing of the time after a New Year that came later than the rates.
    """
    read = day(page)
    if not effective and page.updated[5:7] in BEFORE_A_CHANGE:
        raise UpstreamError(
            f"{page.url} was updated in {page.updated[:7]}, and it is not clear whether "
            "its rates are those of then or of the month after. Read the page itself."
        )
    if len(page.updated) == 7:  # a month without its day
        year, month = map(int, page.updated.split("-"))
        first = min(read, date(year, month, monthrange(year, month)[1]))
    else:
        first = date.fromisoformat(page.updated)
    if effective:
        first = max(first, date.fromisoformat(effective))
    last = max(first, min(read, date(first.year, 12, 31)))
    days = {first + timedelta(days=n) for n in range((last - first).days + 1)}
    return {f"{d:{form}}" for d in days for form in ("%Y-%m-%d", "%Y-%m", "%Y")}


def _choose(place: str, group: str, rates: list[tuple[str | None, float]]) -> float:
    """The one rate of a place, or the one whose region or employers `group` names."""
    if group:
        rates = [r for r in rates if group.lower() in (r[0] or "").lower()]
    if len(rates) != 1:
        raise InvalidInput(
            f"{place} has a rate for each group. Add words that only one has, as in "
            f"'state/New York/remainder'. They are: "
            f"{'; '.join(f'{name} (${rate:.2f})' for name, rate in rates) or 'none'}."
        )
    return rates[0][1]


def _now(
    page: Page, effective: str, place: str, value: float, title: str, note: str | None
) -> Read:
    series = ReadSeries(
        {period: ReadObservation(value) for period in _in_force(page, effective)},
        units=UNITS,
        place=place,
        title=title,
        yearly="unknown",
        note=note,
    )
    return series, [provenance(page)]


async def _state(place: str, group: str) -> Read:
    found, _, _ = await current.read()
    rows = current.rows_of(place, found)
    if rows[0].rate is None:
        if rows[0].rate_with_federal is None:
            raise InvalidInput(f"{place} has rates by industry, not a single one.")
        return _now(
            found.page,
            found.effective,
            place,
            found.federal,
            f"federal minimum wage, as {place} has no law of its own",
            f"{place} has no minimum wage law. The answer must say that this is the "
            "federal rate, for the workers that federal law covers.",
        )
    value = _choose(place, group, [(r.applies_to, r.rate or 0) for r in rows])
    note = (
        f"This is the state's own rate, below the federal ${found.federal:.2f} that "
        "applies to most workers. The answer must say so."
        if value < found.federal
        else None
    )
    title = "minimum wage in force"
    return _now(found.page, found.effective, place, value, title, note)


async def _tipped(place: str, group: str) -> Read:
    found = await tipped.read()
    rows = [r for r in found.rows if r.place == place and r.cash_wage is not None]
    if not rows:
        raise InvalidInput(f"The Division gives no cash wage for {place}.")
    value = _choose(place, group, [(r.applies_to, r.cash_wage or 0) for r in rows])
    title = "minimum cash wage of tipped workers"
    return _now(found.page, found.page.effective, place, value, title, None)


async def _history(place: str, wanted: Wanted) -> Read:
    if place == NATION or place in NOT_IN_HISTORY:
        raise InvalidInput(f"There is no such history of {place}. Write {FORM}.")
    states = await history.read_states()
    wages = states.wages[place]
    two = [
        f"{year} ({wage.printed})"
        for year, wage in wages.items()
        if f"{year}" in wanted.periods and wage.lowest != wage.highest
    ]
    note = "These are the rates on January 1 of each year, as the page has them."
    if two:
        note += f" It has two rates for {', '.join(two)}; the higher was compared."
    series = ReadSeries(
        {
            f"{year}": ReadObservation(
                wage.highest if wage.per in ("hour", None) else None,
                footnotes=(f"The page prints {wage.printed!r}.",),
            )
            for year, wage in wages.items()
        },
        units=UNITS,
        place=place,
        title="minimum wage by year",
        note=note,
    )
    return series, [provenance(states.page)]


async def _federal(wanted: Wanted) -> Read:
    """Each year and month has the rate at its end, and each day cited its own."""
    federal = await history.read_federal()
    read = day(federal.page)
    ends: dict[str, date] = {}
    for year in range(1938, read.year + 1):
        ends[f"{year}"] = date(year, 12, 31)
        for month in range(1, 13):
            following = date(year + month // 12, month % 12 + 1, 1)
            if following <= read or (year, month) == (read.year, read.month):
                ends[f"{year}-{month:02d}"] = following - timedelta(days=1)
    for period in [p for p in wanted.periods if parts(p).kind == "D"]:
        cited = date.fromisoformat(period)
        for one in (cited, cited - timedelta(days=1)):
            if one <= read:
                ends[f"{one}"] = one
    changed = {c.effective_date[:4] for c in federal.changes if c.rate}
    during = sorted(changed & wanted.periods)
    note = None
    if during:
        note = (
            f"The rate changed during {', '.join(during)}; the one at the end of the "
            "year was compared. The answer must give the date."
        )
    observations = {
        period: ReadObservation(
            change.rate,
            # calc_real_values then takes the last full month as the latest.
            partial=f"the days to {read}"
            if period in (f"{read:%Y}", f"{read:%Y-%m}")
            else None,
        )
        for period, end in ends.items()
        if (change := history.in_force(federal, f"{end}"))
    }
    series = ReadSeries(
        observations,
        units=UNITS,
        place=NATION,
        title="federal minimum wage",
        note=note,
    )
    return series, [provenance(federal.page)]


async def _read(series_id: str, wanted: Wanted) -> Read:
    kind, _, rest = series_id.partition("/")
    kind, (place, _, group) = kind.strip().lower(), rest.partition("/")
    if kind == "federal" and not rest:
        return await _federal(wanted)
    if kind not in ("state", "history", "tipped") or not place.strip():
        raise InvalidInput(f"{series_id!r} is not a series_id. Write it as {FORM}.")
    names = current.resolve([place])
    if len(names) > 1:
        raise InvalidInput(f"Give one place, not {place!r}.")
    if kind == "history":
        return await _history(names[0], wanted)
    read = _state if kind == "state" else _tipped
    return await read(names[0], group.strip())


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    return await read_each(wanted, _read)
