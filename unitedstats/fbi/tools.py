from fastmcp.tools import tool

from unitedstats.fbi import crime as reports
from unitedstats.fbi.constants import Crime
from unitedstats.fbi.schemas import AgencySearchResult, ReportedCrimeResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def fbi_get_reported_crime(
    crime: Crime,
    state: str | None = None,
    agency: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ReportedCrimeResult:
    """Get crimes reported to police by month: the nation, a state or a police agency.

    From the FBI, since January 2021: number of offenses, rate per 100,000 people, how
    many were solved (clearances), and the share of the population whose police
    reported. Without `state` (Texas or TX) or `agency` (a code from
    fbi_search_agencies, for a city) you get the nation. `start` and `end` are months
    such as 2025-01; without them you get the newest 24 with enough reports. It gives no
    yearly totals, because the months do not add up to the FBI's own.
    Keywords: FBI crime statistics, murder, homicide, rape, robbery, assault, burglary,
    theft, larceny, car theft, arson, crime in my city, solved, clearance rate, UCR.
    """
    return await reports.get_reported_crime(crime, state, agency, start, end)


@tool(annotations=READ_ONLY)
async def fbi_search_agencies(
    state: str, name: str | None = None
) -> AgencySearchResult:
    """Find the code (ORI) of a police department or sheriff, for fbi_get_reported_crime.

    `state` is Texas or TX, and `name` a city or county, such as Houston.
    Keywords: police department, sheriff, state police, university police, city, town,
    law enforcement agency.
    """
    return await reports.search_agencies(state, name)
