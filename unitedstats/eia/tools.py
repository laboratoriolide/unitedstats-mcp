from fastmcp.tools import tool

from unitedstats.eia import energy
from unitedstats.eia.constants import Frequency, MeasureName
from unitedstats.eia.schemas import EnergyResult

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

    From the Energy Information Administration (EIA). Places are 'US', a state, 'all
    states' or a region. Categories depend on the measure: electricity_price and
    electricity_sales by customer (all, residential, commercial, industrial,
    transportation); electricity_generation by fuel (all, coal, natural_gas, nuclear,
    wind, solar, hydro, geothermal, wood, other_biomass, petroleum, other_gases,
    pumped_storage, other); crude_oil_price (wti, brent); natural_gas_price
    (residential, commercial, industrial, electric_power); co2_emissions by fuel or
    sector (all, coal, natural_gas, petroleum, residential, commercial, industrial,
    transportation, electric_power).
    gasoline_price and diesel_price are weekly, for petroleum regions; gasoline also for
    nine states and ten cities. Their national monthly average is in bts_get_transport
    too. Figures start in 1990 for electricity (2001 for generation by month) and
    gasoline, 1994 for diesel, 1986 and 1900 for the price and production of crude oil,
    1967 for natural gas prices, 1997 at the Henry Hub, 2010 for storage and 1960 for
    CO2. Dates are '2025', '2025-08' or '2025-08-31'; without them you get the newest
    periods.
    Keywords: power bill, kilowatt hour, kWh, utility rates, renewable energy, solar and
    wind power, nuclear plants, WTI, Brent, barrel, oil output, drilling, crude stocks,
    Henry Hub, gas storage, carbon dioxide, greenhouse gas, climate.
    """
    request = energy.resolve(measure, places, categories, frequency, start, end)
    return await energy.get_energy(request)
