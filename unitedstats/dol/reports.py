"""Reads the states' weekly reports (form ETA 539), one CSV file since the 1980s."""

import asyncio
import csv
import io
from datetime import date, datetime, timedelta
from typing import NamedTuple

from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import get_file
from unitedstats.dol import constants
from unitedstats.dol.constants import FIRST_STATE_WEEK, REPORTS, STATES

HEADER = ["st", "rptdate", *(f"c{n}" for n in range(1, 24))]


class StateWeek(NamedTuple):
    initial: int | None = None
    insured: int | None = None
    # Jobs that unemployment insurance covers.
    covered: int | None = None


class Reports(NamedTuple):
    # State's name -> the Saturday the week ends on -> its figures.
    states: dict[str, dict[date, StateWeek]]
    retrieved_at: datetime


def parse(content: bytes) -> dict[str, dict[date, StateWeek]]:
    """Each figure under its own week.

    A report has the initial claims of its week, and the continued ones of the week
    before. To both, DOL's release adds the workshare equivalents (c7 and c12), and so
    does this. c19 is not the rate of the week but an average of 13, for the Extended
    Benefits program, so it is left out.
    """
    names = {code: name for name, code in STATES.items()}
    states: dict[str, dict[date, StateWeek]] = {name: {} for name in STATES}
    # Each date is in the file 53 times or more, and kept once.
    dates: dict[str, date] = {}
    try:
        rows = csv.reader(io.StringIO(content.decode("ascii"), newline=""))
        if next(rows) != HEADER:
            raise ValueError("other columns")
        for row in rows:
            for text in (row[1], row[3]):
                if text not in dates:
                    dates[text] = date.fromisoformat(text)
            day, before = dates[row[1]], dates[row[3]]
            if day - before != timedelta(days=7):
                raise ValueError(f"a report of {day} with claims of {before}")
            if day < FIRST_STATE_WEEK:
                continue
            weeks = states[names[row[0]]]
            # A zero stands for a report that did not arrive: DOL's release of
            # 2026-12-23 estimates 1,179 for Mississippi where this file has 0.
            initial = int(row[4]) + int(row[8]) if row[4] != "0" else None
            insured = int(row[9]) + int(row[13]) if row[9] != "0" else None
            weeks[day] = weeks.get(day, StateWeek())._replace(initial=initial)
            if before >= FIRST_STATE_WEEK:
                weeks[before] = weeks.get(before, StateWeek())._replace(
                    insured=insured, covered=int(row[19])
                )
    except (ValueError, LookupError, StopIteration) as exc:
        raise UpstreamError(f"{REPORTS} has an unexpected layout: {exc!r}") from exc
    if empty := [name for name, weeks in states.items() if not weeks]:
        raise UpstreamError(f"{REPORTS} has nothing for {', '.join(empty)}.")
    return states


async def load() -> tuple[Reports, bool]:
    async def make() -> Reports:
        file = await get_file(REPORTS)
        states = await asyncio.to_thread(parse, file.content)
        return Reports(states, file.retrieved_at)

    keep = cache.until_release(constants.RELEASE_TIME)
    return await cache.load(REPORTS, make, keep)
