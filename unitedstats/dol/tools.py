from fastmcp.tools import tool

from unitedstats.dol import claims
from unitedstats.dol.claims import RankBy
from unitedstats.dol.schemas import WeeklyClaimsResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def dol_get_weekly_claims(
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    rank_by: RankBy | None = None,
    top: int | None = None,
    lowest: bool = False,
) -> WeeklyClaimsResult:
    """Get weekly claims for unemployment insurance (jobless claims), US or by state.

    Initial claims, insured unemployment (continuing claims) and its rate, from the
    Department of Labor. Without `states`, the nation, seasonally adjusted as the news
    reports it: about the last year, and no older national weeks. `states` takes names,
    postal codes or 'all states', with Puerto Rico and the Virgin Islands: not
    seasonally adjusted, since 1986. `start` and `end` are a day of the week
    ('2026-12-12'), a month or a year; the default is the 13 newest weeks, or 3 for over
    3 states. `rank_by` gives the `top` states (10) of one week, the newest or that of
    `end`, or the `lowest`. The newest week is an advance figure that gets revised.
    reproduce_code has scripts for the states, and none for the nation.
    Keywords: jobless claims, unemployment claims, unemployment benefits, initial claims,
    continued claims, filed for unemployment, layoffs this week, claims by state.
    """
    return await claims.get_claims(states, start, end, rank_by, top, lowest)
