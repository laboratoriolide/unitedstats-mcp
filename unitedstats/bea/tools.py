from fastmcp.tools import tool

from unitedstats.bea import national, regional, tables
from unitedstats.bea.schemas import (
    NationalResult,
    StateResult,
    TableInfo,
    TableSearch,
)
from unitedstats.core.errors import InvalidInput

READ_ONLY = {"readOnlyHint": True}
MAX_MATCHES = 12


@tool(annotations=READ_ONLY)
async def bea_search_tables(
    query: str | None = None, table: str | None = None
) -> TableSearch:
    """Find the BEA table for GDP, income, spending or prices, and list its lines.

    `query` searches the titles of the national accounts tables and of the state tables.
    `table`, such as T10101, 1.1.1 or SAINC1, lists the numbered lines of one of them:
    bea_get_table and bea_get_state_data ask for lines by number.
    Keywords: gross domestic product, economy, national accounts, NIPA, personal income,
    saving rate, consumer spending, corporate profits, investment, exports, PCE
    inflation, regional price parities, cost of living by state, components, industries.
    """
    if (query is None) == (table is None):
        raise InvalidInput("Give a `query` to find tables, or one `table`, not both.")
    if table is not None:
        name = table.strip().upper()
        if name.startswith("S"):
            return await regional.get_lines(tables.state(name))
        return await national.get_lines(tables.national(name))
    return TableSearch(
        matches=[
            TableInfo(table=t, title=title, covers=covers)
            for t, title, covers in tables.search(query or "", MAX_MATCHES)
        ],
        lines=[],
        note="Call this again with `table` for the lines of one. A 'nation' table goes to "
        "bea_get_table, and a 'states' table to bea_get_state_data.",
        provenance=None,
    )


@tool(annotations=READ_ONLY)
async def bea_get_table(
    table: str,
    lines: list[int] | None = None,
    frequency: tables.Frequency = "Q",
    last_n: int = 4,
    start_year: int | None = None,
    end_year: int | None = None,
) -> NationalResult:
    """Get US national accounts figures from BEA: GDP, income, spending, PCE prices.

    `table` is an ID (T10101) or its number (1.1.1), and `lines` the numbers of its
    lines: without them you get the whole table. `frequency` is A (annual), Q
    (quarterly) or M (monthly). You get the newest `last_n` periods, or the years given.
    T10101 line 1 is real GDP growth, T10105 line 1 GDP in dollars, and T20804 the
    monthly PCE price index. These are BEA's current estimates; for past ones use
    phillyfed_get_gdp_revisions.
    Keywords: real GDP growth, economic growth, economy, personal income, saving rate,
    consumer spending, investment, exports, corporate profits, core PCE inflation.
    """
    window = tables.window(last_n, start_year, end_year)
    return await national.get_table(table, lines, frequency, window)


@tool(annotations=READ_ONLY)
async def bea_get_state_data(
    table: str,
    line: int,
    states: list[str] | None = None,
    last_n: int = 1,
    start_year: int | None = None,
    end_year: int | None = None,
    percent_change: bool = False,
) -> StateResult:
    """Get BEA figures by state: GDP, personal income, consumer spending, price levels.

    One line of one table: SAGDP2 line 1 (GDP), SQGDP11 line 1 (growth of real GDP),
    SAINC1 line 1 (personal income) or 3 (per person), SARPI line 1 (income adjusted for
    prices), SARPP line 1 (price level, US = 100). `states` takes names, postal codes,
    US or BEA regions; without it you get every state, from the highest to the lowest.
    You get the newest `last_n` periods, or the years given. `percent_change` adds the
    change from the period before.
    Keywords: state GDP, state economy, per capita income, cost of living by state,
    regional price parity, which state is highest, lowest, richest, most expensive.
    """
    window = tables.window(last_n, start_year, end_year)
    return await regional.get_states(table, line, states, window, percent_change)
