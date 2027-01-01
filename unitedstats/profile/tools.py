import asyncio
import logging
from collections.abc import Callable, Coroutine
from functools import partial
from typing import Any, NamedTuple

from fastmcp.tools import tool

from unitedstats.bls.catalogue import county_local_id, describe, local_id
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.shared import together, tool_limit
from unitedstats.profile import measures, places
from unitedstats.profile.measures import HEALTH, POVERTY, SURVEYS, Found
from unitedstats.profile.places import DC, Place
from unitedstats.profile.schemas import Missing, PlaceProfile

# A source that has not answered by then is left out. It is short of the time a tool
# has, so that one slow site does not lose the figures of the others.
SECONDS = 60
SPARE_SECONDS = 2
MAX_REASON = 400
RATE = "03"


class Job(NamedTuple):
    # Said in the answer if the source fails.
    label: str
    read: Callable[[], Coroutine[Any, Any, Found]]


def jobs(place: Place) -> list[Job]:
    """What to read for a place: a fixed list, whatever the caller sends.

    Four run at once. Census has most of them, so they come last: if its site hangs, the
    others are done.
    """
    found = []
    if place.is_state:
        # The largest file.
        prices = partial(measures.read_house_prices, place)
        found.append(Job("Change in house prices over a year", prices))
        found += [
            Job(measures.title(m), partial(measures.read_state_health, m, place))
            for m in HEALTH
        ]
    else:
        health = partial(measures.read_county_health, place)
        found.append(Job("Adults with obesity, and adults who smoke", health))
    if not place.is_state or place.fips == DC:
        found.append(Job("Days with good air", partial(measures.read_air, place)))
    found.append(Job("Area in drought", partial(measures.read_drought, place)))

    found.append(
        Job("Population and migration", partial(measures.read_population, place))
    )
    if not place.is_state:
        poverty = partial(measures.read_county_poverty, place)
        found.append(Job("People in poverty (SAIPE)", poverty))
    surveys = [*SURVEYS, POVERTY] if place.is_state else SURVEYS
    found += [
        Job(survey.label, partial(measures.read_survey, survey, place))
        for survey in surveys
    ]
    return found


def _short(reason: str) -> str:
    """Whole sentences of the reason, up to a length. Some list many places."""
    if len(reason) <= MAX_REASON:
        return reason
    cut = reason[:MAX_REASON]
    end = cut.rfind(". ")
    return cut[: end + 1] if end > 0 else f"{cut}..."


async def attempt[T](
    label: str, read: Callable[[], Coroutine[Any, Any, T]], deadline: float
) -> T | Missing:
    """What the source has, or why it gave nothing: the other sources go on."""
    try:
        async with asyncio.timeout_at(deadline):
            return await read()
    except TimeoutError:
        reason = "The agency's site did not answer in time."
    except (InvalidInput, NotFound, UpstreamError, UpstreamUnavailable) as exc:
        reason = _short(str(exc))
    except Exception:
        logging.getLogger(__name__).exception("%s failed", label)
        reason = "This server could not read the agency's answer."
    return Missing(label=label, reason=reason)


def time_left() -> float:
    """When to stop waiting for the sources, on the clock of the loop."""
    deadline = asyncio.get_running_loop().time() + SECONDS
    limit = tool_limit.get()
    if limit is not None and (end := limit.when()) is not None:
        deadline = min(deadline, end - SPARE_SECONDS)
    return deadline


async def _attempt(job: Job, deadline: float) -> Found:
    found = await attempt(job.label, job.read, deadline)
    if isinstance(found, Missing):
        return Found([], [], [], [(found.label, found.reason)])
    return found


def _unemployment(place: Place) -> str:
    series = (
        local_id(RATE, place.fips)
        if place.is_state
        else county_local_id(RATE, place.fips)
    )
    named = f" with {series}" if describe(series) else ""
    return (
        "Unemployment, jobs and wages are left out, because the Bureau of Labor "
        "Statistics limits how many calls a day this server can make. For the "
        f"unemployment rate, call bls_get_series{named}."
    )


def _elsewhere(place: Place) -> list[str]:
    found = [_unemployment(place)]
    if place.is_state:
        if place.fips != DC:
            found.append(
                "EPA gives no air quality index for a state. epa_rank_air_quality has "
                "its counties."
            )
    else:
        found.append(
            "The house price index here has no counties. fhfa_search_places finds the "
            "metro area."
        )
    found.append("plan_query finds the tool for anything else, such as bank deposits.")
    return found


@tool(annotations={"readOnlyHint": True})
async def us_get_place_profile(place: str) -> PlaceProfile:
    """Get the key official figures of one state or county, beside the nation's.

    Use it for "tell me about Cook County": one call gives population, growth,
    migration, household income, poverty, rent, home values, education, foreign-born
    people, homeowners, obesity, smoking and drought, with house prices for a state and
    air quality for a county. Each figure has its own period, citation and margin of
    error if there is one, and says whether the place is really above or below the
    nation. Write `place` as 'Texas', 'TX', 'Cook County, Illinois' or a FIPS code. It
    has no cities, and no unemployment: use bls_get_series for that. For one topic, or
    for several years, use the tool of that topic.
    Keywords: profile, overview, snapshot, quick facts, key facts, at a glance, about a
    state, about a county, compare a place with the country, demographics.
    """
    found = places.find(place)
    deadline = time_left()
    todo = jobs(found)
    results = await together([partial(_attempt, job, deadline) for job in todo])
    figures = [figure for result in results for figure in result.figures]
    missing = [
        Missing(label=label, reason=reason)
        for result in results
        for label, reason in result.missing
    ]
    if not figures:
        reasons = dict.fromkeys(m.reason for m in missing)
        raise UpstreamUnavailable(
            f"No source answered for {found.name}. {_short(' '.join(reasons))}"
        )
    order = {name: number for number, name in enumerate(measures.ORDER)}
    figures.sort(key=lambda figure: order[figure.name])
    warnings = [
        "Each figure has its own period: give it, and do not mix two in one comparison.",
        *dict.fromkeys(w for result in results for w in result.warnings),
    ]
    return PlaceProfile(
        place=found.name,
        level="state" if found.is_state else "county",
        geo_id=found.geo_id,
        figures=figures,
        missing=missing,
        elsewhere=_elsewhere(found),
        warnings=warnings,
        provenance=list(
            {p.url: p for result in results for p in result.provenance}.values()
        ),
    )
