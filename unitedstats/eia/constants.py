"""What the server reads from EIA's API, and how EIA writes it.

The codes and units were read on 2026-12-26 in EIA's bulk files, which hold the same
series (https://www.eia.gov/opendata/bulk/manifest.txt), and the routes in its list of
them (https://www.eia.gov/opendata/eia-api-swagger.zip). EIA's API asks for a personal
key, so its answers were not seen: README.md lists what that leaves open.
"""

from typing import Literal, NamedTuple

from unitedstats.irs.constants import POSTAL

API = "https://api.eia.gov/v2"
# The person's own key, from `core/keys.py`.
KEY = "EIA_API_KEY"
# Most rows in an answer: https://www.eia.gov/opendata/documentation.php
MAX_ROWS = 5000
CACHE_SECONDS = 60 * 60
ROUTES_SECONDS = 24 * 60 * 60

LICENCE = "Public domain: https://www.eia.gov/about/copyrights_reuse.php"
NOTICE = (
    "Source: U.S. Energy Information Administration (EIA). UnitedStats uses EIA's API "
    "and is not endorsed by EIA."
)

Frequency = Literal["daily", "weekly", "monthly", "quarterly", "annual"]
MeasureName = Literal[
    "electricity_price",
    "electricity_sales",
    "electricity_generation",
    "gasoline_price",
    "diesel_price",
    "crude_oil_price",
    "crude_oil_production",
    "crude_oil_stocks",
    "natural_gas_price",
    "natural_gas_spot_price",
    "natural_gas_storage",
    "co2_emissions",
    "co2_emissions_per_person",
]


class Span(NamedTuple):
    """What a call without dates gives: the newest periods, sought in the last days."""

    periods: int
    days: int


SPANS: dict[Frequency, Span] = {
    "daily": Span(10, 45),
    "weekly": Span(13, 150),
    "monthly": Span(13, 760),
    "quarterly": Span(8, 1100),
    "annual": Span(5, 3300),
}

NATION = {"United States": "US"}
STATES = NATION | POSTAL
# Census divisions, as EIA groups states for electricity.
DIVISIONS = {
    "New England": "NEW", "Middle Atlantic": "MAT", "East North Central": "ENC",
    "West North Central": "WNC", "South Atlantic": "SAT", "East South Central": "ESC",
    "West South Central": "WSC", "Mountain": "MTN", "Pacific Contiguous": "PCC",
    "Pacific Noncontiguous": "PCN",
}  # fmt: skip
# Regions of the petroleum market (PADDs), as EIA groups states for fuel.
PADDS = {
    "United States": "NUS", "East Coast": "R10", "New England": "R1X",
    "Central Atlantic": "R1Y", "Lower Atlantic": "R1Z", "Midwest": "R20",
    "Gulf Coast": "R30", "Rocky Mountain": "R40", "West Coast": "R50",
    "West Coast except California": "R5XCA", "California": "SCA",
}  # fmt: skip
PUMPS = PADDS | {
    "Colorado": "SCO", "Florida": "SFL", "Massachusetts": "SMA", "Minnesota": "SMN",
    "New York": "SNY", "Ohio": "SOH", "Texas": "STX", "Washington": "SWA",
    "Boston": "YBOS", "Chicago": "YORD", "Cleveland": "YCLE", "Denver": "YDEN",
    "Houston": "Y44HO", "Los Angeles": "Y05LA", "Miami": "YMIA",
    "New York City": "Y35NY", "San Francisco": "Y05SF", "Seattle": "Y48SE",
}  # fmt: skip
OIL_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "FL", "IL", "IN", "KS", "KY", "LA", "MS", "MO",
    "MT", "NE", "NV", "NM", "NY", "ND", "OH", "OK", "PA", "SD", "TN", "TX", "UT", "VA",
    "WV", "WY",
}  # fmt: skip
OIL_PLACES = (
    NATION
    | {name: code for name, code in POSTAL.items() if code in OIL_STATES}
    # Its code is written in another way than the other states'.
    | {"Michigan": "_SMI_", "Gulf of America, federal offshore": "3FM"}
)
STORAGE_REGIONS = {
    "United States": "R48", "East": "R31", "Midwest": "R32", "South Central": "R33",
    "Mountain": "R34", "Pacific": "R35",
}  # fmt: skip

CUSTOMERS = {
    "all": "ALL", "residential": "RES", "commercial": "COM", "industrial": "IND",
    "transportation": "TRA",
}  # fmt: skip
FUELS = {
    "all": "ALL", "coal": "COW", "natural_gas": "NG", "nuclear": "NUC",
    "wind": "WND", "solar": "SUN", "hydro": "HYC", "geothermal": "GEO", "wood": "WWW",
    "other_biomass": "WAS", "petroleum_liquids": "PEL", "petroleum_coke": "PC",
    "small_scale_solar": "DPV",
}  # fmt: skip
EMITTERS = {
    "all": "TETCE", "coal": "CLTCE", "petroleum": "PMTCE", "residential": "TERCE",
    "commercial": "TECCE", "industrial": "TEICE", "transportation": "TEACE",
    "electric_power": "TEEIE",
}  # fmt: skip


class Measure(NamedTuple):
    title: str
    # In words, and then as EIA may write them, in small letters.
    units: str
    written: tuple[str, ...]
    route: str
    # EIA's facets, with the place and the category still to fill in.
    facets: dict[str, str]
    places: dict[str, str]
    # The first frequency is the usual one.
    frequencies: tuple[Frequency, ...]
    # The first year EIA has.
    since: int
    notes: tuple[str, ...]
    # What each code stands for. The first ones are given when none is asked for.
    categories: dict[str, str] = {}  # noqa: RUF012
    usual: tuple[str, ...] = ()
    column: str = "value"


PRELIMINARY = (
    "Monthly and quarterly figures of the newest year are preliminary estimates from a "
    "sample, until EIA publishes the final ones for the whole year."
)
AVERAGE_PRICE = (
    "The price is the revenue of the utilities divided by their sales, so it holds "
    "fixed charges too. It is not the rate of any plan."
)
AT_THE_PUMP = (
    "Prices at the pump include taxes. EIA surveys them on Mondays; a month or a year "
    "is the average of its weeks."
)
NOT_REAL = "Prices are in dollars of each date, not adjusted for inflation."

DOLLARS_A_GALLON = ("dollars per gallon", "$/gal")
DOLLARS_A_BARREL = ("dollars per barrel", "$/bbl")

MEASURES: dict[MeasureName, Measure] = {
    "electricity_price": Measure(
        "Average retail price of electricity",
        "cents per kilowatthour",
        ("cents per kilowatthour",),
        "electricity/retail-sales",
        {"stateid": "{place}", "sectorid": "{category}"},
        STATES | DIVISIONS,
        ("monthly", "quarterly", "annual"),
        2001,
        (AVERAGE_PRICE, PRELIMINARY),
        CUSTOMERS,
        ("residential",),
        "price",
    ),
    "electricity_sales": Measure(
        "Retail sales of electricity",
        "million kilowatthours",
        ("million kilowatthours", "million kilowatt hours"),
        "electricity/retail-sales",
        {"stateid": "{place}", "sectorid": "{category}"},
        STATES | DIVISIONS,
        ("monthly", "quarterly", "annual"),
        2001,
        (
            (
                "Sales are what customers of utilities used. They differ from net "
                "generation, which also covers losses and trade in electricity."
            ),
            PRELIMINARY,
        ),
        CUSTOMERS,
        ("all",),
        "sales",
    ),
    "electricity_generation": Measure(
        "Net generation of electricity",
        "thousand megawatthours",
        ("thousand megawatthours", "thousand megawatt hours"),
        "electricity/electric-power-operational-data",
        # 99 is every kind of producer.
        {"location": "{place}", "fueltypeid": "{category}", "sectorid": "99"},
        STATES | DIVISIONS,
        ("monthly", "quarterly", "annual"),
        2001,
        (
            (
                "Net generation leaves out what power plants use themselves. It is what "
                "a place makes, not what it uses: states trade electricity."
            ),
            (
                "'all' and 'solar' leave out small-scale solar, such as panels on "
                "roofs. 'small_scale_solar' has EIA's estimate of it."
            ),
            PRELIMINARY,
        ),
        FUELS,
        ("all", "coal", "natural_gas", "nuclear", "wind", "solar", "hydro"),
        "generation",
    ),
    "gasoline_price": Measure(
        "Retail price of regular gasoline, all formulations",
        "dollars per gallon, taxes included",
        DOLLARS_A_GALLON,
        "petroleum/pri/gnd",
        {"series": "EMM_EPMR_PTE_{place}_DPG"},
        PUMPS,
        ("weekly", "monthly", "annual"),
        1990,
        (AT_THE_PUMP, NOT_REAL),
    ),
    "diesel_price": Measure(
        "Retail price of on-highway diesel",
        "dollars per gallon, taxes included",
        DOLLARS_A_GALLON,
        "petroleum/pri/gnd",
        {"series": "EMD_EPD2D_PTE_{place}_DPG"},
        PADDS,
        ("weekly", "monthly", "annual"),
        1994,
        (AT_THE_PUMP, NOT_REAL),
    ),
    "crude_oil_price": Measure(
        "Spot price of crude oil",
        "dollars per barrel",
        DOLLARS_A_BARREL,
        "petroleum/pri/spt",
        {"series": "{category}"},
        NATION,
        ("monthly", "daily", "weekly", "annual"),
        1986,
        (
            "WTI is the price at Cushing, Oklahoma, and Brent the one in Europe.",
            NOT_REAL,
        ),
        {"wti": "RWTC", "brent": "RBRTE"},
        ("wti", "brent"),
    ),
    "crude_oil_production": Measure(
        "Field production of crude oil",
        "thousand barrels per day",
        ("thousand barrels per day", "mbbl/d"),
        "petroleum/crd/crpdn",
        {"series": "MCRFP{place}2"},
        OIL_PLACES,
        ("monthly", "annual"),
        1859,
        (
            (
                "Production by state is EIA's estimate, and can differ from what a "
                "state agency reports. Recent months get revised."
            ),
        ),
    ),
    "crude_oil_stocks": Measure(
        "Commercial stocks of crude oil, without the Strategic Petroleum Reserve",
        "thousand barrels",
        ("thousand barrels", "mbbl"),
        "petroleum/stoc/wstk",
        {"series": "WCESTUS1"},
        NATION,
        ("weekly",),
        1982,
        ("Stocks are those at the end of the week, on a Friday.",),
    ),
    "natural_gas_price": Measure(
        "Price of natural gas delivered to customers",
        "dollars per thousand cubic feet",
        ("dollars per thousand cubic feet", "$/mcf"),
        "natural-gas/pri/sum",
        {"series": "N30{category}{place}3"},
        STATES,
        ("monthly", "annual"),
        1967,
        (
            (
                "This is what customers paid on average for gas and its delivery. The "
                "wholesale price is natural_gas_spot_price."
            ),
            NOT_REAL,
            "EIA withholds or lacks some figures by state.",
        ),
        {
            "residential": "10",
            "commercial": "20",
            "industrial": "35",
            "electric_power": "45",
        },
        ("residential",),
    ),
    "natural_gas_spot_price": Measure(
        "Spot price of natural gas at the Henry Hub",
        "dollars per million Btu",
        ("dollars per million btu", "$/mmbtu"),
        "natural-gas/pri/fut",
        {"series": "RNGWHHD"},
        NATION,
        ("monthly", "daily", "weekly", "annual"),
        1997,
        ("This is a wholesale price in Louisiana, not what homes pay.", NOT_REAL),
    ),
    "natural_gas_storage": Measure(
        "Working natural gas in underground storage",
        "billion cubic feet",
        ("billion cubic feet", "bcf"),
        "natural-gas/stor/wkly",
        {"series": "NW2_EPG0_SWO_{place}_BCF"},
        STORAGE_REGIONS,
        ("weekly",),
        2010,
        (
            (
                "Storage is that of a Friday. The national figure covers the 48 states "
                "without Alaska and Hawaii."
            ),
        ),
    ),
    "co2_emissions": Measure(
        "Carbon dioxide emissions from energy",
        "million metric tons of CO2",
        ("million metric tons co2", "million metric tons of co2"),
        "seds",
        {"seriesId": "{category}", "stateId": "{place}"},
        STATES,
        ("annual",),
        1960,
        (
            (
                "They cover carbon dioxide from the use of energy only, not methane or "
                "other gases, and count where the fuel is burned."
            ),
            "The figures come out about a year and a half after the year ends.",
        ),
        EMITTERS,
        ("all",),
    ),
    "co2_emissions_per_person": Measure(
        "Carbon dioxide emissions from energy per person",
        "metric tons of CO2",
        ("metric tons co2", "metric tons of co2"),
        "seds",
        {"seriesId": "CDTPR", "stateId": "{place}"},
        STATES,
        ("annual",),
        1960,
        (
            (
                "They cover carbon dioxide from the use of energy only, and count where "
                "the fuel is burned: a state that sells power counts more."
            ),
        ),
    ),
}
