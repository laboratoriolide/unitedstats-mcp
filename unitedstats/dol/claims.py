"""Weekly claims for unemployment insurance: the nation's and the states'."""

import re
from calendar import monthrange
from datetime import date, timedelta
from typing import Literal, NamedTuple, cast, get_args

from unitedstats.core.arguments import rows_to_keep
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.models import Provenance
from unitedstats.core.shared import together
from unitedstats.dol import constants, release, reports
from unitedstats.dol.constants import (
    AGENCY,
    ALL_STATES,
    FIRST_STATE_WEEK,
    MAX_ROWS,
    NATION,
    RELEASE,
    STATES,
)
from unitedstats.dol.release import WEEK, YEAR, Release
from unitedstats.dol.reports import Reports, StateWeek
from unitedstats.dol.schemas import (
    NationUnadjusted,
    NationWeek,
    StateClaims,
    WeeklyClaimsResult,
)

RankBy = Literal["initial_claims", "insured_unemployment", "insured_unemployment_rate"]
INITIAL, INSURED, RATE = get_args(RankBy)

DEFINITION = (
    "Initial claims are new claims after leaving a job. Insured unemployment, which the "
    "news calls continuing claims, is the weeks of benefits claimed: close to the "
    "number of people on unemployment insurance, not a count of them. Both are for "
    "regular state programs."
)
NOT_THE_RATE = (
    "The insured unemployment rate is a percent of the jobs that unemployment insurance "
    "covers. It is not the unemployment rate, which is from BLS and also counts people "
    "without benefits."
)
HEADLINE = (
    "`nation` is seasonally adjusted, as the news reports it. `nation_unadjusted` is "
    "not. Never mix the two, and say which you give."
)
ONLY_THE_RELEASE = (
    "This tool has the nation's weeks of the current release only, about a year. For "
    "older ones, say that it has none. Do not build them from the states."
)
UNADJUSTED = (
    "State claims are not seasonally adjusted: DOL adjusts only the nation. Compare a "
    "week with the same week of a year before, not with another time of the year."
)
NO_SUM = (
    "Do not add the states up for the nation. The national headline is seasonally "
    "adjusted, and these are not. The newest week counts claims by the state that pays "
    "them, and earlier weeks by the state where the person lives. A report that did not "
    "arrive is missing from a sum."
)
INCOMPLETE = (
    "A report can arrive late, incomplete or as a copy of the week before, and DOL's "
    "file does not say so: Puerto Rico has 377 weeks claimed for 2026-08-22 and 17,381 "
    "two weeks later. Do not report a sudden change in one state as real without a check."
)
OWN_RATE = (
    "The states' rates are calculated here as DOL does: insured unemployment over "
    "covered jobs. The release prints them with one decimal."
)
NO_RELEASE = (
    "The news release could not be read now, so these figures are only from the states' "
    "own reports, which are some weeks behind. For the advance figures of the newest "
    f"weeks, see {RELEASE}."
)
SIZE = (
    "The states with most claims are mostly the largest. The insured unemployment rate "
    "compares states of different size."
)
PANDEMIC = (
    "The special programs of the pandemic, such as Pandemic Unemployment Assistance, are "
    "not in these figures."
)


def resolve_states(states: list[str]) -> list[str]:
    """Names as DOL writes them. "all states" stands for all 53 places."""
    by_name = {name.lower(): name for name in STATES}
    by_name |= {code.lower(): name for name, code in STATES.items()}
    by_name |= {"u.s. virgin islands": "Virgin Islands"}
    names: list[str] = []
    for state in states:
        key = " ".join(state.lower().split())
        if key == ALL_STATES:
            names += STATES
        elif key in by_name:
            names.append(by_name[key])
        elif key in ("us", "usa", "u.s.", NATION.lower()):
            raise InvalidInput("For the nation, leave `states` out.")
        else:
            raise InvalidInput(
                f"{state!r} is not in DOL's file. Give a state's name or postal code, "
                f"Puerto Rico, Virgin Islands or {ALL_STATES!r}. It has no counties or "
                "cities."
            )
    if not names:
        raise InvalidInput("Give at least one state, or leave `states` out.")
    return list(dict.fromkeys(names))


def read_date(text: str | None, last: bool) -> date | None:
    """The first or last day of '2026' or '2026-12'. A day stands for its week."""
    if text is None:
        return None
    text = text.strip()
    try:
        if re.fullmatch(r"\d{4}", text):
            return date(int(text), 12, 31) if last else date(int(text), 1, 1)
        if re.fullmatch(r"\d{4}-\d\d", text):
            year, month = map(int, text.split("-"))
            return date(year, month, monthrange(year, month)[1] if last else 1)
        if re.fullmatch(r"\d{4}-\d\d-\d\d", text):
            day = date.fromisoformat(text)
            # Weeks end on Saturday.
            return day + timedelta(days=(5 - day.weekday()) % 7) if last else day
    except (ValueError, OverflowError):
        pass
    raise InvalidInput(
        f"{text!r} is not a date. Write it as '2026-12-12', '2026-12' or '2026'."
    )


class Request(NamedTuple):
    # Empty for the nation.
    names: list[str]
    first: date | None
    last: date | None
    # Newest weeks to give when there is no first date.
    newest_weeks: int
    # Rows a ranking keeps.
    top: int


def read_request(
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    rank_by: RankBy | None = None,
    top: int | None = None,
    lowest: bool = False,
) -> Request:
    kept = rows_to_keep(rank_by, top, lowest, RankBy)
    if states is None and rank_by:
        states = [ALL_STATES]
    names = [] if states is None else resolve_states(states)
    if rank_by and start:
        raise InvalidInput("A ranking is for one week. Give it in `end`, not `start`.")
    first, last = read_date(start, last=False), read_date(end, last=True)
    if first and last and first > last:
        raise InvalidInput("start is after end.")
    if names and last and last < FIRST_STATE_WEEK:
        raise InvalidInput(f"State figures start in the week of {FIRST_STATE_WEEK}.")
    few = len(names) <= constants.FEW_PLACES
    count = constants.DEFAULT_WEEKS if few else constants.MANY_PLACES_WEEKS
    return Request(names, first, last, count, kept)


def _choose(weeks: set[date], asked: Request) -> list[date]:
    """The weeks asked for, newest first."""
    first, last = asked.first or date.min, asked.last or date.max
    chosen = sorted((week for week in weeks if first <= week <= last), reverse=True)
    return chosen if asked.first else chosen[: asked.newest_weeks]


def enough(places: int) -> int:
    """Places that must have reported a week before it is ranked: 50 of 53."""
    return places - min(places // 4, 3)


def _no_reports(read: Release, names: list[str]) -> str:
    late = [
        name
        for name, figures in (read.states or {}).items()
        if name in names and not (figures.initial and figures.insured)
    ]
    if not late:
        return ""
    return (
        f"The release prints 0 for {', '.join(late)} in its newest week: no report "
        "arrived, which is not zero claims. Its national count, not seasonally "
        "adjusted, has nothing for them either."
    )


def _newest(read: Release) -> str:
    return (
        f"From the news release of {read.released}. Its newest figures are advance "
        f"ones, which DOL revises in the next release: initial claims of the week ending "
        f"{read.newest} and insured unemployment of the week ending "
        f"{read.newest - WEEK}. Say so, and give the date of the release."
    )


def _cite(what: str, weeks: list[date], source: str, read: date) -> str:
    span = f"{weeks[0]}" if len(weeks) == 1 else f"{weeks[-1]} to {weeks[0]}"
    return f"{AGENCY}, {what}, weeks ending {span}, {source}, retrieved {read}."


def _cite_release(read: Release, weeks: list[date]) -> str:
    what = f"Unemployment Insurance Weekly Claims, news release of {read.released}"
    return _cite(what, weeks, RELEASE, read.retrieved_at.date())


def provenance(read: Release | Reports, cached: bool) -> Provenance:
    released = isinstance(read, Release)
    return Provenance(
        source="dol-weekly-release" if released else "dol-eta-539",
        url=RELEASE if released else constants.REPORTS,
        queried_at=read.retrieved_at,
        cached=cached,
        licence=constants.LICENCE,
        notice=constants.NOTICE,
    )


async def _nation(asked: Request) -> WeeklyClaimsResult:
    read, cached = await release.load()
    oldest = min(read.nation)
    weeks = _choose(set(read.nation), asked)
    if not weeks:
        raise NotFound(
            f"DOL's current release has no national figure for those dates. It covers the "
            f"weeks ending {oldest} to {read.newest}, and this tool has no older "
            "national weeks. The end of the release links to DOL's own archive: "
            f"{RELEASE}."
        )
    rows = []
    for day in weeks:
        week = read.nation[day]
        rows.append(
            NationWeek(
                week_ending=f"{day}",
                initial_claims=week.initial,
                initial_claims_4_week_average=week.initial_average,
                insured_unemployment=week.insured,
                insured_unemployment_4_week_average=week.insured_average,
                insured_unemployment_rate=week.rate,
                advance={
                    read.newest: [INITIAL, f"{INITIAL}_4_week_average"],
                    read.newest - WEEK: [INSURED, f"{INSURED}_4_week_average", RATE],
                }.get(day, []),
            )
        )
    unadjusted = [
        NationUnadjusted(
            week_ending=f"{day}",
            initial_claims=week.initial,
            insured_unemployment=week.insured,
            insured_unemployment_rate=week.rate,
        )
        for day, week in sorted(read.unadjusted.items(), reverse=True)
        if day in weeks or day + YEAR in weeks
    ]
    warnings = [_newest(read), HEADLINE, ONLY_THE_RELEASE, DEFINITION, NOT_THE_RATE]
    if asked.first and asked.first < oldest - WEEK:
        warnings.insert(0, f"These weeks start on {oldest}, not on the date asked for.")
    if late := _no_reports(read, list(STATES)):
        warnings.append(late)
    return WeeklyClaimsResult(
        release_date=f"{read.released}",
        newest_week=f"{read.newest}",
        nation=rows,
        nation_unadjusted=unadjusted,
        states=[],
        citation=_cite_release(read, weeks),
        warnings=warnings,
        provenance=[provenance(read, cached)],
    )


async def load_release() -> tuple[Release, bool] | None:
    """None when it cannot be read: the states' own reports do not depend on it."""
    try:
        return await release.load()
    except (UpstreamError, UpstreamUnavailable):
        return None


def state_row(
    name: str, day: date, filed: Reports, read: Release | None
) -> StateClaims:
    """A week of a state: its report, or the release for the advance figures.

    The release also fills in a report that did not arrive, with DOL's estimate.
    """
    week = filed.states[name].get(day, StateWeek())
    figures = (read.states or {}).get(name) if read else None
    # The advance figures are of the newest week for initial claims, and of the one
    # before for insured unemployment. The release has the week before each too.
    age = (read.newest - day) // WEEK if read else None
    values: dict[str, int | None] = {}
    advance, estimated = [], []
    for measure, field, reported, newest in (
        (INITIAL, "initial", week.initial, 0),
        (INSURED, "insured", week.insured, 1),
    ):
        values[measure] = reported
        if figures and age is not None and age in (newest, newest + 1):
            field += "_before" if age > newest else ""
            released = getattr(figures, field) or None
            if age == newest:
                advance.append(measure)
                values[measure] = released
            else:
                values[measure] = reported or released
            if released and released == values[measure] and field in figures.estimated:
                estimated.append(measure)
    insured = values[INSURED]
    rate = None
    if insured and week.covered and INSURED not in advance:
        rate = round(insured / week.covered * 100, 2)
    return StateClaims(
        state=name,
        week_ending=f"{day}",
        initial_claims=values[INITIAL],
        insured_unemployment=insured,
        insured_unemployment_rate=rate,
        advance=advance,
        estimated=estimated,
    )


def _missing(rows: list[StateClaims], measures: list[str], ranked: bool) -> str:
    missing = [
        f"{row.state} ({row.week_ending})"
        for row in rows
        if any(getattr(row, measure) is None for measure in measures)
    ]
    if not missing:
        return ""
    more = f" and {len(missing) - 20} more" if len(missing) > 20 else ""
    return (
        f"DOL has no report, which is not zero claims, for {', '.join(missing[:20])}"
        f"{more}." + (" The ranking leaves them out." if ranked else "")
    )


async def _states(
    asked: Request, rank_by: RankBy | None, lowest: bool
) -> WeeklyClaimsResult:
    released, (filed, filed_cached) = cast(
        tuple[tuple[Release, bool] | None, tuple[Reports, bool]],
        await together([load_release, reports.load]),
    )
    read = released[0] if released else None
    known = {day for name in asked.names for day in filed.states[name]}
    if read and read.states:
        known |= {read.newest, read.newest - WEEK}
    weeks = _choose(known, asked)
    if not weeks:
        raise NotFound(
            f"DOL has no state figures for those dates. They cover the weeks ending "
            f"{min(known)} to {max(known)}."
        )
    if not rank_by and len(weeks) * len(asked.names) > MAX_ROWS:
        raise InvalidInput(
            f"That is over {MAX_ROWS} rows, one per state and week. Ask for fewer states "
            "or weeks at a time."
        )
    order = rank_by or INITIAL
    rows: list[StateClaims] = []
    missing = ""
    given = []
    for day in weeks:
        group = [state_row(name, day, filed, read) for name in asked.names]
        have = [row for row in group if getattr(row, order) is not None]
        have.sort(key=lambda row: getattr(row, order), reverse=not lowest)
        if not rank_by:
            rows += have + [row for row in group if row not in have]
            given.append(day)
        elif len(have) >= enough(len(group)):
            rows, given = have[: asked.top], [day]
            missing = _missing(group, [order], ranked=True)
            break
    if not rows:
        raise NotFound(f"Too few places have {rank_by} then to rank them.")
    warnings = [UNADJUSTED, NO_SUM, DEFINITION, NOT_THE_RATE, OWN_RATE, INCOMPLETE]
    if rank_by:
        warnings.insert(0, f"This ranks the states in the week ending {given[0]} only.")
    else:
        newest = f"{max(known)}"
        early = [row for row in rows if row.week_ending == newest]
        others = [row for row in rows if row.week_ending != newest]
        texts = (
            _missing(early, [INITIAL], ranked=False),
            _missing(others, [INITIAL, INSURED], ranked=False),
        )
        missing = " ".join(filter(None, texts))
    if missing:
        warnings.insert(0, missing)
    recent = None
    if read is None:
        warnings.insert(0, NO_RELEASE)
    elif given[0] >= read.newest - WEEK:
        recent = read
        warnings.insert(0, _newest(read))
        if read.states is None:
            warnings.insert(
                0,
                "The table of the states in the newest release could not be read safely. "
                "These figures are from the states' own reports, and the newest week can "
                f"lack some states. For the advance figures, see {RELEASE}.",
            )
        elif late := _no_reports(read, asked.names):
            warnings.append(late)
    if len(asked.names) > constants.FEW_PLACES and rank_by != RATE:
        warnings.append(SIZE)
    if any(date(2020, 3, 1) <= day < date(2021, 10, 1) for day in given):
        warnings.append(PANDEMIC)
    citation = _cite(
        "ETA 539 weekly claims by state",
        given,
        constants.REPORTS,
        filed.retrieved_at.date(),
    )
    sources = [provenance(filed, filed_cached)]
    if released:
        sources.append(provenance(*released))
    if recent:
        citation += f" Newest figures: {_cite_release(recent, given[:2])}"
    return WeeklyClaimsResult(
        release_date=f"{read.released}" if read else None,
        newest_week=f"{read.newest if read else max(known)}",
        nation=[],
        nation_unadjusted=[],
        states=rows,
        citation=citation,
        warnings=warnings,
        provenance=sources,
    )


async def get_claims(
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    rank_by: RankBy | None = None,
    top: int | None = None,
    lowest: bool = False,
) -> WeeklyClaimsResult:
    asked = read_request(states, start, end, rank_by, top, lowest)
    return await (_states(asked, rank_by, lowest) if asked.names else _nation(asked))
