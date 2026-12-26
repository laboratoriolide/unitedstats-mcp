from fastmcp.tools import tool

from unitedstats.eia import energy, routes
from unitedstats.eia.constants import Frequency, MeasureName
from unitedstats.eia.schemas import EnergyResult, RouteResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def eia_get_energy(
    measure: MeasureName,
    places: list[str] | None = None,
    categories: list[str] | None = None,
    frequency: Frequency | None = None,
    start: str | None = None,
    end: str | None = None,
) -> EnergyResult:
    """Get US energy figures by state or region: electricity, oil, natural gas, CO2.

    From the Energy Information Administration (EIA), with your own key. Places are
    'US', a state, 'all states' or a region. Categories depend on the measure:
    electricity_price and electricity_sales by customer (all, residential, commercial,
    industrial, transportation); electricity_generation by fuel (all, coal, natural_gas,
    nuclear, wind, solar, hydro, geothermal, wood, other_biomass, petroleum_liquids,
    petroleum_coke, small_scale_solar); crude_oil_price (wti, brent); natural_gas_price
    (residential, commercial, industrial, electric_power); co2_emissions by fuel or
    sector (all, coal, petroleum, residential, commercial, industrial, transportation,
    electric_power).
    gasoline_price and diesel_price are weekly, for petroleum regions; gasoline also for
    nine states and ten cities. For their national monthly average, bts_get_transport
    needs no key. Dates are '2025', '2025-Q3', '2025-08' or '2025-08-31'; without them
    you get the newest periods.
    Keywords: power bill, kilowatt hour, kWh, utility rates, renewable energy, solar and
    wind power, nuclear plants, WTI, Brent, barrel, oil output, drilling, crude stocks,
    Henry Hub, gas storage, carbon dioxide, greenhouse gas, climate.
    """
    request = energy.resolve(measure, places, categories, frequency, start, end)
    return await energy.get_energy(request)


@tool(annotations=READ_ONLY)
async def eia_search_routes(query: str | None = None, route: str = "") -> RouteResult:
    """Find what else the Energy Information Administration (EIA) publishes.

    Lists the parts of EIA's data, with the columns, units and dates of each, but no
    figures. Give words such as 'coal exports', or a `route` from a result, such as
    'petroleum/stoc', to look inside it. Use it when eia_get_energy lacks the measure.
    Keywords: energy datasets, coal, refineries, imports, forecasts, power plants, API.
    """
    return await routes.search_routes(query, route)
