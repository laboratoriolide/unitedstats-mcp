from fastmcp.tools import tool

from unitedstats.fbi import crime as reports
from unitedstats.fbi import yearly
from unitedstats.fbi.constants import Crime, YearlyCrime
from unitedstats.fbi.schemas import (
    AgencySearchResult,
    CityCrimeResult,
    ReportedCrimeResult,
    YearlyCrimeResult,
)

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def fbi_get_yearly_crime(
    crime: YearlyCrime,
    state: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> YearlyCrimeResult:
    """Get crimes known to police by year since 1979: the nation or a state.

    The FBI's estimates of murder (homicide), rape, robbery, aggravated assault,
    burglary, larceny, car theft, and all violent or property crime, with the rate per
    100,000 people. `state` is Texas or TX; without it you get the nation. Without years
    you get the newest 20. It has no months, arson, or crimes nobody reported.
    Keywords: FBI crime statistics, murder rate, homicides, crime rate, UCR, is crime
    going up or down, crime by state.
    """
    return await yearly.get_yearly_crime(crime, state, start_year, end_year)


@tool(annotations=READ_ONLY)
async def fbi_get_city_crime(
    city: str, state: str, years: list[int] | None = None
) -> CityCrimeResult:
    """Get the crimes that a city's police reported to the FBI, by year since 2022.

    Murder (homicide), rape, robbery, aggravated assault, burglary, larceny, car theft,
    and all violent and property crime, with rates per 100,000 people. `state` is Texas
    or TX. `years` takes up to four; without it you get the newest.
    Keywords: FBI crime statistics, crime in my city, murders in Chicago, crime rate of
    a town, police department.
    """
    return await yearly.get_city_crime(city, state, years)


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
    such as 2025-01; without them you get the newest 24 with enough reports. Never add
    them into a year: use fbi_get_yearly_crime or fbi_get_city_crime.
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
