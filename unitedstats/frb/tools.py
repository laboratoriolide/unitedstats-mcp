from fastmcp.tools import tool

from unitedstats.frb import client, wealth
from unitedstats.frb.schemas import DataResult, SearchResult, WealthResult
from unitedstats.frb.wealth import By, Component

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def frb_search_series(query: str = "") -> SearchResult:
    """Find a Federal Reserve Board series on industry, credit, money or market rates.

    Searches every series of five releases. G.17: industrial production, capacity and
    capacity utilization by industry and market group, and motor vehicle assemblies.
    G.19: consumer credit by type and lender, and interest rates on credit cards, car
    loans and personal loans. H.15: Treasury yields by maturity, Treasury bills, the
    prime rate, the discount rate, federal funds and commercial paper. H.6: the money
    stock, M1 and M2, with their parts, and the monetary base. H.10: exchange rates of
    the U.S. dollar with 23 currencies and the dollar indexes. An empty query lists the
    headline series.
    Keywords: factory output, manufacturing, mining, utilities, household debt,
    student loans, auto loans, revolving credit, bond yields, yield curve,
    money supply, currency, dollar index.
    """
    return await client.search(query)


@tool(annotations=READ_ONLY)
async def frb_get_series(
    series_names: list[str],
    start_year: int | None = None,
    end_year: int | None = None,
    latest: int | None = None,
) -> DataResult:
    """Get industrial production, consumer credit, money stock, market or exchange rates.

    Returns observations from the Federal Reserve Board, newest first, with a citation
    for each series. Defaults to the last three calendar years; `latest` returns only
    that many of the newest values, which suits daily rates. Names come from
    frb_search_series, such as IP.B50001.S (industrial production), CAPUTL.B50001.S
    (capacity utilization), DTCTL.M (total consumer credit), RIFLGFCY10_N.B (10-year
    Treasury yield by day; .M by month), RIFSPBLP_N.D (prime rate), M2.M and M1.M
    (money stock), RXI$US_N.B.EU (dollars per euro by day; RXI$US_N.M.EU by month),
    RXI_N.B.JA (yen per dollar) and JRXWTFB_N.B (broad dollar index).
    Keywords: factory output, manufacturing output, car production, credit card debt,
    credit card interest rate, student loan debt, auto loans, Treasury
    bond yields, 10-year yield, yield curve, discount rate, money supply,
    exchange rate, strong dollar, latest, history.
    """
    return await client.get_series(series_names, start_year, end_year, latest)


@tool(annotations=READ_ONLY)
async def frb_get_wealth_distribution(
    by: By = "wealth",
    component: Component = "net_worth",
    start_year: int | None = None,
    end_year: int | None = None,
    latest: int | None = None,
) -> WealthResult:
    """Get how the wealth of U.S. households is divided between groups, by quarter.

    From the Federal Reserve Board's Distributional Financial Accounts, since 1989: the
    level and the share of each group. `by` is wealth (top 0.1%, next 0.9%, next 9%,
    next 40% and bottom 50%, with the top 1% and top 10% added up), income, age,
    generation, education or race. `component` is net worth, or one kind of asset or
    debt. Defaults to the last three calendar years; `latest` returns only that many of
    the newest quarters. For the nation only. For income use census_get_acs.
    Keywords: wealth inequality, wealth gap, richest, top 1 percent, who owns stocks,
    billionaires, net worth of millennials, baby boomers, racial wealth gap.
    """
    return await wealth.get_distribution(by, component, start_year, end_year, latest)
