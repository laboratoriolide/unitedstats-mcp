from fastmcp.tools import tool

from unitedstats.whd import current, history, tipped
from unitedstats.whd.schemas import CurrentResult, HistoryResult, TippedResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def whd_get_minimum_wages(places: list[str] | None = None) -> CurrentResult:
    """Get the minimum wage in force, federal and by state, per hour.

    From the Department of Labor. `places` takes states and territories, by name or
    postal code; "all states" lists them all, the highest first. Always gives the
    federal rate too, and says which states have no law or a lower rate, where the
    federal one applies to most workers. New York, Oregon and others have a row for each
    region or size of employer. Not for cities or counties. Many states change on
    January 1: give the day in `effective_date`, and read the warnings.
    Keywords: minimum wage, lowest legal pay, highest minimum wage by state, federal
    minimum wage, $7.25, states without a minimum wage.
    """
    return await current.get_current(places)


@tool(annotations=READ_ONLY)
async def whd_get_minimum_wage_history(
    places: list[str] | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> HistoryResult:
    """Get past minimum wages: every federal change since 1938, or states since 1968.

    Without `places` you get the federal rate and the date of each change. With states,
    names or postal codes, you get the rate of each year up to 2024; some years before
    2000 are missing. "all states" gives the newest year, unless you give `start_year`.
    In dollars of the time: for inflation use calc_real_values.
    Keywords: minimum wage history, when was the minimum wage raised, last increase,
    minimum wage in 1968, minimum wage over time.
    """
    return await history.get_history(places, start_year, end_year)


@tool(annotations=READ_ONLY)
async def whd_get_tipped_wages(places: list[str] | None = None) -> TippedResult:
    """Get the minimum cash wage of workers who receive tips, federal and by state.

    From the Department of Labor: what the employer must pay before tips, how much of
    the tips can count toward the minimum wage (the tip credit), and the total to reach.
    `places` takes states and territories; "all states" lists them all.
    Keywords: tipped minimum wage, waiters, servers, bartenders, restaurant workers,
    tip credit, $2.13.
    """
    return await tipped.get_tipped(places)
