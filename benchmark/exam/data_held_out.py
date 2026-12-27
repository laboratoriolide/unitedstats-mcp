"""Where the server has the answers to the questions of held_out.toml.

Correct a call here only if the run says that a tool gave no figure to compare, which is
a fault of the call. Do not look into a figure that differs: see held_out.toml.
"""

from benchmark.exam.reading import (
    Reading,
    anywhere,
    half_width,
    highest,
    less,
    lowest,
    percent_change,
    percent_of,
    text,
    verdict,
)
from benchmark.wide import one

SALES = "MARTS/44X72/SM/US/SA"
SALES_CHANGE = "MARTS/44X72/MPCSM/US/SA"
STARTS = "RESCONST/ASTARTS/TOTAL/US/SA"
VACANCY = "HV/RATE/RVR/US/NSA"
OUTPUT = "IP.B50001.S"
TEXAS_RAIN = (
    "noaa_get_climate",
    {
        "places": ["TX"],
        "measure": "precipitation",
        "span": "year",
        "start_year": 1895,
        "end_year": 2025,
    },
)
TEXAS_DROUGHT = (
    "usdm_get_drought",
    {"places": ["TX"], "start_date": "2011-10-04", "end_date": "2011-10-04"},
)
RAIN_2011 = ("inches", one("value", period="2011"))
DROUGHT_2011 = ("Percent of the area", one("values.d4", map_date="2011-10-04"))
US_2025 = ("census_get_population", {"geographies": ["US"], "years": [2025]})

READINGS = {
    "fdic-4": Reading(
        [("fdic_get_failures", {"start_year": 2022, "end_year": 2022})],
        says={"none failed": text(one("total"), "{} banks".format)},
    ),
    "fhfa-1": Reading(
        [("fhfa_rank_house_prices", {"level": "state", "period": "2026-Q3"})],
        {"rise": ("change_year", highest("change_year", "change_year"))},
        {"Alaska": highest("name", "change_year")},
    ),
    "fhfa-2": Reading(
        [
            (
                "fhfa_get_house_prices",
                {"places": ["FL"], "start": "2024-Q4", "end": "2025-Q4"},
            )
        ],
        {
            "change": (
                "Index",
                percent_change(
                    one("value", period="2025-Q4"), one("value", period="2024-Q4")
                ),
            )
        },
    ),
    "nyfed-1": Reading(
        [
            (
                "nyfed_get_rates",
                {
                    "rates": ["EFFR"],
                    "start_date": "2023-07-27",
                    "end_date": "2023-07-27",
                },
            )
        ],
        {"rate": ("Percent", one("value", date="2023-07-27"))},
    ),
    "frb-2": Reading(
        [
            (
                "frb_get_series",
                {
                    "series_names": ["RIFLGFCY02_N.B", "RIFLGFCY10_N.B"],
                    "start_year": 2023,
                    "end_year": 2023,
                },
            )
        ],
        {
            "gap": (
                "Percent",
                less(
                    one("value", series_name="RIFLGFCY02_N.B", period="2023-07-03"),
                    one("value", series_name="RIFLGFCY10_N.B", period="2023-07-03"),
                ),
            )
        },
    ),
    "frb-5": Reading(
        [
            (
                "frb_get_series",
                {"series_names": [OUTPUT], "start_year": 2026, "end_year": 2026},
            )
        ],
        {
            "monthly change": (
                "Index",
                percent_change(
                    one("value", period="2026-11"), one("value", period="2026-10")
                ),
            )
        },
        {
            "it fell": text(
                less(one("value", period="2026-11"), one("value", period="2026-10")),
                lambda change: "it fell" if change < 0 else "no fall",
            )
        },
    ),
    "trade-1": Reading(
        [
            (
                "census_get_trade",
                {"partners": ["Vietnam"], "start_year": 2024, "end_year": 2025},
            )
        ],
        {
            "growth of the deficit": (
                "Millions of U.S. dollars",
                less(
                    one("balance", scale=-1e-6, period="2025"),
                    one("balance", scale=-1e-6, period="2024"),
                ),
            )
        },
    ),
    "trade-2": Reading(
        [
            (
                "census_get_trade",
                {"partners": ["Mexico"], "start_year": 2025, "end_year": 2025},
            )
        ],
        {
            "deficit": (
                "Millions of U.S. dollars",
                one("balance", scale=-1e-6, period="2025"),
            )
        },
    ),
    "pop-1": Reading(
        [("census_get_population", {"geographies": ["Florida"], "years": [2026]})],
        {"natural change": ("natural_change", one("natural_change", year=2026))},
        {
            "deaths exceeded births": text(
                one("natural_change", year=2026),
                lambda change: "negative" if change < 0 else "a rise",
            )
        },
    ),
    "pop-4": Reading(
        [("census_get_population", {"geographies": ["Vermont"], "years": [2026]})],
        {"population": ("population", one("population", year=2026))},
    ),
    "saipe-1": Reading(
        [
            (
                "census_get_small_areas",
                {"geographies": ["Holmes County, Mississippi"], "years": [2025]},
            )
        ],
        {
            "poverty rate": (
                "Percent",
                one("estimate", measure="poverty_rate", year=2025),
            )
        },
        margins={
            "poverty rate": half_width("low", "high", measure="poverty_rate", year=2025)
        },
    ),
    "cbp-1": Reading(
        [
            (
                "census_get_county_business",
                {"geographies": ["all counties"], "year": 2023, "rank_by": "jobs"},
            )
        ],
        {"jobs": ("Paid employees", highest("jobs", "jobs"))},
        {"Los Angeles": highest("geography", "jobs")},
    ),
    # Prices come from BLS, so the figure of 2024 in dollars of 2025 does too.
    "acs-2": Reading(
        [
            (
                "census_get_acs",
                {
                    "variables": ["B19013_001"],
                    "geographies": ["New Hampshire"],
                    "years": [2024, 2025],
                },
            ),
            ("calc_real_values", {}),
        ]
    ),
    "ind-1": Reading(
        [
            (
                "census_get_indicators",
                {
                    "indicators": [SALES, SALES_CHANGE],
                    "start_year": 2026,
                    "end_year": 2026,
                },
            )
        ],
        {
            "sales in November": (
                "Millions of dollars",
                one("value", scale=1e-6, indicator=SALES, period="2026-11"),
            ),
            "monthly change": (
                "Percent",
                one("value", indicator=SALES_CHANGE, period="2026-11"),
            ),
        },
        {
            "not a significant change": verdict(
                one("value", indicator=SALES_CHANGE, period="2026-11"),
                one("sampling_error", indicator=SALES_CHANGE, period="2026-11"),
                lambda found: 0,
                lambda found: 0,
            )
        },
    ),
    "ind-2": Reading(
        [
            (
                "census_get_indicators",
                {"indicators": [STARTS], "start_year": 2026, "end_year": 2026},
            )
        ],
        {
            "housing starts": (
                "Thousands of units",
                one("value", scale=1e-3, period="2026-11"),
            )
        },
        {"an annual rate": anywhere},
    ),
    "ind-4": Reading(
        [
            (
                "census_get_indicators",
                {"indicators": [VACANCY], "start_year": 2025, "end_year": 2026},
            )
        ],
        {"rental vacancy rate": ("Percent", one("value", period="2026-Q3"))},
        {
            "a significant change": verdict(
                one("value", period="2026-Q3"),
                one("sampling_error", period="2026-Q3"),
                one("value", period="2025-Q3"),
                one("sampling_error", period="2025-Q3"),
            )
        },
        {"rental vacancy rate": one("sampling_error", period="2026-Q3")},
    ),
    "rep-2": Reading(
        [
            (
                "census_get_report_table",
                {"report": "poverty", "table": 1, "row_contains": "PEOPLE"},
            ),
            (
                "census_get_report_table",
                {"report": "poverty", "table": 7, "row_contains": "PEOPLE"},
            ),
        ],
        {
            "official rate": (
                "Percent",
                one("2025 | Below poverty | Percent", call=0, label="Total"),
            ),
            "supplemental rate": (
                "Percent",
                one("SPM | Percent", call=1, label="All people"),
            ),
        },
    ),
    "irs-1": Reading(
        [("irs_get_state_migration", {"states": ["FL"], "years": [2024]})],
        {"net gain": ("people", one("net.people", period="2023-2024"))},
    ),
    "irs-2": Reading(
        [
            (
                "irs_get_migration_flows",
                {"state": "TX", "other_states": ["CA"], "years": [2024]},
            )
        ],
        {
            "people": (
                "people",
                one("arrived.people", other_state="CA", period="2023-2024"),
            )
        },
    ),
    "bjs-4": Reading(
        [
            (
                "bjs_get_victimization",
                {"measure": "percent_reported", "report_year": 2024},
            )
        ],
        {
            "reported to the police": (
                "percent",
                one("value", year=2024, crime="Total property crime"),
            )
        },
    ),
    "noaa-2": Reading(
        [TEXAS_RAIN],
        {"precipitation": RAIN_2011},
        {"no, 1917 was drier": lowest("period", "value")},
    ),
    "noaa-4": Reading(
        [
            (
                "noaa_get_climate",
                {
                    "places": ["US"],
                    "span": "summer",
                    "start_year": 2026,
                    "end_year": 2026,
                },
            )
        ],
        {"average temperature": ("Fahrenheit", one("value", place_id="US"))},
    ),
    "usdm-1": Reading(
        [
            (
                "usdm_get_drought",
                {
                    "places": ["lower 48"],
                    "start_date": "2012-09-25",
                    "end_date": "2012-09-25",
                },
            )
        ],
        {
            "share in drought": (
                "Percent of the area",
                one("values.d1_or_worse", map_date="2012-09-25"),
            )
        },
    ),
    "usdm-2": Reading([TEXAS_DROUGHT], {"share in D4": DROUGHT_2011}),
    "epa-3": Reading(
        [
            (
                "epa_get_air_quality",
                {
                    "places": ["Multnomah County, OR"],
                    "start_year": 2020,
                    "end_year": 2020,
                },
            )
        ],
        {"highest index": ("max_aqi", one("max_aqi", year=2020))},
    ),
    "cdc-1": Reading(
        [
            (
                "cdc_get_state_death_rates",
                {
                    "states": ["West Virginia"],
                    "causes": ["Drug overdose"],
                    "start": "2024-Q4",
                    "end": "2024-Q4",
                },
            )
        ],
        {
            "rate": (
                "per 100,000 people, age-adjusted",
                one("rate", state="West Virginia", quarter="2024-Q4"),
            )
        },
    ),
    "cdc-3": Reading(
        [("cdc_get_life_expectancy", {"start": "1917", "end": "1918"})],
        {
            "fall": (
                "years",
                less(
                    one("life_expectancy", year="1918", sex="Both sexes"),
                    one("life_expectancy", year="1917", sex="Both sexes"),
                ),
            )
        },
    ),
    "cdc-5": Reading(
        [
            (
                "cdc_get_county_health",
                {
                    "geographies": ["Holmes County, Mississippi"],
                    "measures": ["obesity"],
                },
            )
        ],
        {"obesity": ("Percent", one("percent", measure="obesity", year="2023"))},
        margins={"obesity": half_width("low", "high", measure="obesity", year="2023")},
    ),
    "cms-2": Reading(
        [("cms_get_medicaid_enrollment", {"start": "2026-08", "end": "2026-08"})],
        {"people enrolled": ("total", one("total", period="2026-08"))},
    ),
    "cms-4": Reading(
        [("cms_get_medicaid_enrollment", {"start": "2025-12", "end": "2025-12"})],
        {"updated count": ("total", one("total", period="2025-12"))},
    ),
    "bts-1": Reading(
        [
            (
                "bts_get_transport",
                {"series": ["vehicle_miles"], "start": "2026-08", "end": "2026-08"},
            )
        ],
        {"vehicle miles": ("Miles", one("value", period="2026-08"))},
    ),
    "bts-2": Reading(
        [
            (
                "bts_get_transport",
                {"series": ["traffic_deaths"], "start": "2026-01", "end": "2026-03"},
            )
        ],
        {"deaths": ("deaths|people", one("value", period="2026-Q1"))},
        {"an estimate": anywhere},
    ),
    "bts-3": Reading(
        [
            (
                "bts_get_transport",
                {"series": ["gasoline_price"], "start": "2022-06", "end": "2022-06"},
            )
        ],
        {"price": ("Dollars", one("value", period="2022-06"))},
    ),
    "philly-1": Reading(
        [("phillyfed_get_gdp_revisions", {"quarters": ["2025-Q1"]})],
        {
            "first": ("Percent", one("growth", quarter="2025-Q1", estimate="first")),
            "third": ("Percent", one("growth", quarter="2025-Q1", estimate="third")),
        },
    ),
    "philly-3": Reading(
        [("phillyfed_get_payroll_revisions", {"months": ["2025-06"]})],
        {
            "first report": (
                "Thousands of persons",
                one("change", scale=1e-3, month="2025-06", release_number=1),
            )
        },
        {
            "the first report showed a gain": text(
                one("change", month="2025-06", release_number=1),
                lambda change: "a gain" if change > 0 else "a loss",
            )
        },
    ),
    "multi-1": Reading(
        [
            ("treasury_get_debt", {"start": "2025-12-31", "end": "2025-12-31"}),
            US_2025,
        ],
        {
            "debt per person": (
                "U.S. dollars",
                lambda found: (
                    one("total", call=0, date="2025-12-31")(found)
                    / one("population", call=1, year=2025)(found)
                ),
            )
        },
    ),
    "multi-2": Reading(
        [
            (
                "cms_get_medicare_enrollment",
                {"frequency": "year", "start": "2025", "end": "2025"},
            ),
            US_2025,
        ],
        {
            "share": (
                "beneficiaries",
                percent_of(
                    one("beneficiaries", call=0, period="2025"),
                    one("population", call=1, year=2025),
                ),
            )
        },
    ),
    "multi-3": Reading(
        [TEXAS_RAIN, TEXAS_DROUGHT],
        {"precipitation": RAIN_2011, "share in D4": DROUGHT_2011},
    ),
    "multi-7": Reading(
        [
            ("fdic_get_failures", {"start_year": 2023, "end_year": 2023}),
            ("ncua_get_credit_union_totals", {"start": "2025-Q4", "end": "2025-Q4"}),
        ],
        {
            "bank failures": ("count", one("count", year=2023)),
            "credit unions": ("credit_unions", one("credit_unions", quarter="2025-Q4")),
        },
    ),
}
