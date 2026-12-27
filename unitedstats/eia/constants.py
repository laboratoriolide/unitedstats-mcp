"""What the server reads from EIA's open files, which need no key.

EIA lets programs read them: https://www.eia.gov/robots.txt allows all but a few folders
(its archives, reports and tests), and none of these files is in one. They are in the
public domain: https://www.eia.gov/about/copyrights_reuse.php (both read 2026-12-26).
"""

from typing import Literal, NamedTuple

from unitedstats.irs.constants import POSTAL

SITE = "https://www.eia.gov"
# It links the workbooks on electricity, whose names hold the years they cover.
ELECTRICITY = f"{SITE}/electricity/data/state/"
CACHE_SECONDS = 60 * 60
# How long a file itself is kept, for a call that needs another part of it.
FILE_SECONDS = 10 * 60
# Each year of monthly generation is a large sheet, read in a second or more.
MAX_GENERATION_YEARS = 10

LICENCE = "Public domain: https://www.eia.gov/about/copyrights_reuse.php"
NOTICE = "Source: U.S. Energy Information Administration (EIA)."

Frequency = Literal["daily", "weekly", "monthly", "annual"]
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
    # The slowest files come out four months later.
    "monthly": Span(13, 540),
    "annual": Span(5, 2600),
}

NATION = {"United States": "US"}
STATES = NATION | POSTAL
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


class Category(NamedTuple):
    # What stands for it inside the file, and in the file's name if it has its own.
    code: str
    file: str = ""


CUSTOMERS = {
    kind: Category(code)
    for kind, code in {
        "all": "TOTAL", "residential": "RESIDENTIAL", "commercial": "COMMERCIAL",
        "industrial": "INDUSTRIAL", "transportation": "TRANSPORTATION",
    }.items()
}  # fmt: skip
FUELS = {
    kind: Category(code)
    for kind, code in {
        "all": "Total", "coal": "Coal", "natural_gas": "Natural Gas",
        "nuclear": "Nuclear", "wind": "Wind", "solar": "Solar Thermal and Photovoltaic",
        "hydro": "Hydroelectric Conventional", "geothermal": "Geothermal",
        "wood": "Wood and Wood Derived Fuels", "other_biomass": "Other Biomass",
        "petroleum": "Petroleum", "other_gases": "Other Gases",
        "pumped_storage": "Pumped Storage", "other": "Other",
    }.items()
}  # fmt: skip
EMITTERS = {
    "all": Category("Total", "source"),
    "coal": Category("Coal", "source"),
    "natural_gas": Category("Natural gas", "source"),
    "petroleum": Category("Petroleum", "source"),
    "residential": Category("Residential", "sector"),
    "commercial": Category("Commercial", "sector"),
    "industrial": Category("Industrial", "sector"),
    "transportation": Category("Transportation", "sector"),
    "electric_power": Category("Electric power", "sector"),
}


class Change(NamedTuple):
    """What figures before a year count in another way."""

    year: int
    text: str


class Measure(NamedTuple):
    title: str
    units: str
    # How its file is laid out: see read.py.
    layout: Literal["series", "sales", "generation", "emissions"]
    # Its address, with the letter of the frequency or the category to fill in.
    file: str
    # Where a figure is in the file, with the place and the category to fill in.
    key: str
    places: dict[str, str]
    # The first frequency is the usual one.
    frequencies: tuple[Frequency, ...]
    # The first year the file has.
    since: int
    notes: tuple[str, ...]
    # The first ones are given when none is asked for.
    categories: dict[str, Category] = {}  # noqa: RUF012
    usual: tuple[str, ...] = ()
    # The unit as the file writes it, and how many of them are one of ours.
    written: str = ""
    scale: int = 1
    change: Change | None = None


AVERAGE_PRICE = (
    "The price is the revenue of the utilities divided by their sales, so it holds "
    "fixed charges too. It is not the rate of any plan."
)
AT_THE_PUMP = (
    "Prices at the pump include taxes. EIA surveys them on Mondays; a month or a year "
    "is the average of its weeks."
)
NOT_REAL = "Prices are in dollars of each date, not adjusted for inflation."

SECTORS = Change(
    2003,
    "Until 2002 EIA had a kind of customer called Other, which this tool leaves out, and "
    "none for transportation. Compare kinds of customers across that year with care.",
)

EMISSIONS = f"{SITE}/state/seds/sep_sum/html/xls/CO2_{{file}}.xlsx"

MEASURES: dict[MeasureName, Measure] = {
    "electricity_price": Measure(
        "Average retail price of electricity",
        "cents per kilowatthour",
        "sales",
        ELECTRICITY,
        "{place}/{category}/Price",
        STATES,
        ("monthly", "annual"),
        1990,
        (AVERAGE_PRICE,),
        CUSTOMERS,
        ("residential",),
        written="Cents/kWh",
        change=SECTORS,
    ),
    "electricity_sales": Measure(
        "Retail sales of electricity",
        "million kilowatthours",
        "sales",
        ELECTRICITY,
        "{place}/{category}/Sales",
        STATES,
        ("monthly", "annual"),
        1990,
        (
            (
                "Sales are what customers of utilities used. They differ from net "
                "generation, which also covers losses and trade in electricity."
            ),
        ),
        CUSTOMERS,
        ("all",),
        written="Megawatthours",
        scale=1000,
        change=SECTORS,
    ),
    "electricity_generation": Measure(
        "Net generation of electricity",
        "thousand megawatthours",
        "generation",
        ELECTRICITY,
        "{place}/{category}",
        STATES,
        ("monthly", "annual"),
        1990,
        (
            (
                "Net generation leaves out what power plants use themselves. It is what "
                "a place makes, not what it uses: states trade electricity."
            ),
            "'all' and 'solar' leave out small-scale solar, such as panels on roofs.",
        ),
        FUELS,
        ("all", "coal", "natural_gas", "nuclear", "wind", "solar", "hydro"),
        written="(Megawatthours)",
        scale=1000,
    ),
    "gasoline_price": Measure(
        "Retail price of regular gasoline, all formulations",
        "dollars per gallon, taxes included",
        "series",
        f"{SITE}/dnav/pet/xls/PET_PRI_GND_A_EPMR_PTE_DPGAL_{{frequency}}.xls",
        "EMM_EPMR_PTE_{place}_DPG",
        PUMPS,
        ("weekly", "monthly", "annual"),
        1990,
        (AT_THE_PUMP, NOT_REAL),
        written="(Dollars per Gallon)",
    ),
    "diesel_price": Measure(
        "Retail price of on-highway diesel",
        "dollars per gallon, taxes included",
        "series",
        f"{SITE}/dnav/pet/xls/PET_PRI_GND_A_EPD2D_PTE_DPGAL_{{frequency}}.xls",
        "EMD_EPD2D_PTE_{place}_DPG",
        PADDS,
        ("weekly", "monthly", "annual"),
        1994,
        (AT_THE_PUMP, NOT_REAL),
        written="(Dollars per Gallon)",
    ),
    "crude_oil_price": Measure(
        "Spot price of crude oil",
        "dollars per barrel",
        "series",
        f"{SITE}/dnav/pet/xls/PET_PRI_SPT_S1_{{frequency}}.xls",
        "{category}",
        NATION,
        ("monthly", "daily", "weekly", "annual"),
        1986,
        (
            "WTI is the price at Cushing, Oklahoma, and Brent the one in Europe.",
            NOT_REAL,
        ),
        {"wti": Category("RWTC"), "brent": Category("RBRTE")},
        ("wti", "brent"),
        written="(Dollars per Barrel)",
    ),
    "crude_oil_production": Measure(
        "Field production of crude oil",
        "thousand barrels per day",
        "series",
        f"{SITE}/dnav/pet/xls/PET_CRD_CRPDN_ADC_MBBLPD_{{frequency}}.xls",
        "MCRFP{place}2",
        OIL_PLACES,
        ("monthly", "annual"),
        1900,
        (
            (
                "Production by state is EIA's estimate, and can differ from what a "
                "state agency reports. Recent months get revised."
            ),
        ),
        written="(Thousand Barrels per Day)",
    ),
    "crude_oil_stocks": Measure(
        "Commercial stocks of crude oil, without the Strategic Petroleum Reserve",
        "thousand barrels",
        "series",
        f"{SITE}/dnav/pet/xls/PET_STOC_WSTK_DCU_NUS_{{frequency}}.xls",
        "WCESTUS1",
        NATION,
        ("weekly",),
        1982,
        ("Stocks are those at the end of the week, on a Friday.",),
        written="(Thousand Barrels)",
    ),
    "natural_gas_price": Measure(
        "Price of natural gas delivered to customers",
        "dollars per thousand cubic feet",
        "series",
        f"{SITE}/dnav/ng/xls/NG_PRI_SUM_A_EPG0_{{file}}_DMCF_{{frequency}}.xls",
        "N30{category}{place}3",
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
            "residential": Category("10", "PRS"),
            "commercial": Category("20", "PCS"),
            "industrial": Category("35", "PIN"),
            "electric_power": Category("45", "PEU"),
        },
        ("residential",),
        written="(Dollars per Thousand Cubic Feet)",
    ),
    "natural_gas_spot_price": Measure(
        "Spot price of natural gas at the Henry Hub",
        "dollars per million Btu",
        "series",
        f"{SITE}/dnav/ng/xls/NG_PRI_FUT_S1_{{frequency}}.xls",
        "RNGWHHD",
        NATION,
        ("monthly", "daily", "weekly", "annual"),
        1997,
        ("This is a wholesale price in Louisiana, not what homes pay.", NOT_REAL),
        written="(Dollars per Million Btu)",
    ),
    "natural_gas_storage": Measure(
        "Working natural gas in underground storage",
        "billion cubic feet",
        "series",
        f"{SITE}/dnav/ng/xls/NG_STOR_WKLY_S1_{{frequency}}.xls",
        "NW2_EPG0_SWO_{place}_BCF",
        STORAGE_REGIONS,
        ("weekly",),
        2010,
        (
            (
                "Storage is that of a Friday. The national figure covers the 48 states "
                "without Alaska and Hawaii."
            ),
        ),
        written="(Billion Cubic Feet)",
    ),
    "co2_emissions": Measure(
        "Carbon dioxide emissions from energy",
        "million metric tons of CO2",
        "emissions",
        EMISSIONS,
        "{place}/{category}",
        STATES,
        ("annual",),
        1960,
        (
            (
                "They cover carbon dioxide from the use of energy only, not methane or "
                "other gases, and count where the fuel is burned."
            ),
            "The figures come out about a year and a half after the year ends.",
            (
                "EIA's Monthly Energy Review has newer figures for the nation. Its total "
                "is about 0.2 percent higher: do not mix the two."
            ),
        ),
        EMITTERS,
        ("all",),
        written="million metric tons",
    ),
    "co2_emissions_per_person": Measure(
        "Carbon dioxide emissions from energy per person",
        "metric tons of CO2",
        "emissions",
        f"{SITE}/state/seds/sep_sum/html/xls/CO2_total.xlsx",
        "{place}/Per capita",
        STATES,
        ("annual",),
        1960,
        (
            (
                "They cover carbon dioxide from the use of energy only, and count where "
                "the fuel is burned: a state that sells power counts more."
            ),
        ),
        written="metric tons CO2",
    ),
}
