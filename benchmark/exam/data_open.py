"""Where the server has the answers to the questions of open.toml."""

from collections import Counter
from typing import Any

from benchmark.exam.reading import (
    Reading,
    anywhere,
    around,
    half_width,
    highest,
    less,
    lowest,
    nces_verdict,
    percent_change,
    percent_of,
    scaled,
    text,
    verdict,
)
from benchmark.wide import Row, one
from unitedstats.fdic.constants import STATES

CUSTOMS: dict[str, Any] = {"category": "Customs Duties", "month": "2025-09"}
DAILY = "RIFLGFCY10_N.B"
OWNERS = "HV/RATE/HOR/US/NSA"
YEARLY_DEBT = ("treasury_get_debt", {"frequency": "fiscal_year", "start": "2024"})
MATH = {"subject": "mathematics", "grade": 8, "places": ["MA"]}
READING = {"subject": "reading", "grade": 4, "start_year": 2022, "end_year": 2024}
VIOLENCE = ("bjs_get_violent_crime_trend", {"start_year": 2020, "end_year": 2024})
FEMA_AID = "U.S. dollars"
# Every margin of that table has this heading. A row keeps the last, that of "Uninsured".
LAST_MARGIN = "Margin of error (±)"

lowest_day = lowest("period", "value")


def most_common(found: list[Row]) -> tuple[str, int]:
    """The state with most of the banks in a list of failures."""
    banks = {row["cert"]: row["state"] for row in found if "cert" in row}
    return Counter(banks.values()).most_common(1)[0]


READINGS = {
    "fdic-1": Reading(
        [("fdic_get_failures", {"start_year": 2010, "end_year": 2010})],
        {"failures": ("count", one("count", year=2010))},
    ),
    "fdic-2": Reading(
        [("fdic_get_failures", {"start_year": 2010, "end_year": 2010, "limit": 200})],
        {"failures in Florida": ("count", lambda found: most_common(found)[1])},
        {"Florida": lambda found: STATES[most_common(found)[0]]},
    ),
    "fdic-3": Reading(
        [("fdic_get_failures", {"start_year": 2008, "end_year": 2008, "limit": 50})],
        {
            "assets": (
                "Thousands of U.S. dollars",
                # "failure" keeps the banks and leaves out the total of the year.
                scaled(1000, highest("assets", "assets", kind="failure")),
            )
        },
        {"Washington Mutual": highest("name", "assets", kind="failure")},
    ),
    "ncua-1": Reading(
        [("ncua_get_credit_union_totals", {"start": "2026-Q3"})],
        {"members": ("members", one("members", quarter="2026-Q3"))},
    ),
    "ncua-2": Reading(
        [("ncua_get_credit_union_totals", {"start": "2025-Q3"})],
        {
            "fewer credit unions": (
                "credit_unions",
                less(
                    one("credit_unions", quarter="2025-Q3"),
                    one("credit_unions", quarter="2026-Q3"),
                ),
            )
        },
    ),
    "ncua-3": Reading(
        [("ncua_search_credit_unions", {"quarter": "2026-Q3"})],
        {"assets": ("assets", highest("assets", "assets"))},
        {"Navy Federal": highest("name", "assets")},
    ),
    "hmda-1": Reading(
        [("hmda_get_home_loans", {"start_year": 2024, "end_year": 2024})],
        {"denial rate": ("percent", one("denial_rate", year=2024))},
    ),
    "hmda-2": Reading(
        [("hmda_get_home_loans", {"start_year": 2021, "end_year": 2024})],
        {
            "rise": (
                "percent",
                less(one("denial_rate", year=2024), one("denial_rate", year=2021)),
            )
        },
    ),
    "hmda-3": Reading(
        [
            (
                "hmda_get_home_loans",
                {"places": ["WY"], "start_year": 2024, "end_year": 2024},
            )
        ],
        {
            "loans made": ("originated", one("originated", year=2024)),
            "denial rate": ("percent", one("denial_rate", year=2024)),
        },
    ),
    "fhfa-3": Reading(
        [
            (
                "fhfa_get_house_prices",
                {"places": ["CT"], "start": "2020-Q1", "end": "2026-Q3"},
            )
        ],
        {
            "rise": (
                "Index",
                percent_change(
                    one("value", period="2026-Q3"), one("value", period="2020-Q1")
                ),
            )
        },
    ),
    "fhfa-4": Reading(
        [
            (
                "fhfa_get_house_prices",
                {"places": ["USA"], "start": "2024-Q4", "end": "2025-Q4"},
            )
        ],
        {
            "rise now": (
                "Index",
                percent_change(
                    one("value", period="2025-Q4"), one("value", period="2024-Q4")
                ),
            )
        },
    ),
    "fhfa-6": Reading(
        [
            (
                "fhfa_rank_house_prices",
                {"level": "metro", "period": "2025-Q4", "order": "lowest"},
            )
        ],
        {"change": ("change_year", lowest("change_year", "change_year"))},
        {"Cape Coral": lowest("name", "change_year")},
    ),
    "treasury-1": Reading(
        [("treasury_get_debt", {"start": "2025-12-31", "end": "2025-12-31"})],
        {
            "total public debt outstanding": (
                "U.S. dollars",
                one("total", date="2025-12-31"),
            )
        },
    ),
    "treasury-2": Reading(
        [YEARLY_DEBT, ("treasury_get_budget", {"start": "2025", "end": "2025"})],
        {
            "growth of the debt": (
                "U.S. dollars",
                less(one("total", period="FY2025"), one("total", period="FY2024")),
            ),
            "deficit": ("U.S. dollars", one("deficit", period="FY2025")),
        },
        {
            "they differ": text(
                less(
                    less(one("total", period="FY2025"), one("total", period="FY2024")),
                    one("deficit", period="FY2025"),
                ),
                lambda gap: "they differ" if gap else "the same",
            )
        },
    ),
    "treasury-3": Reading(
        [
            (
                "treasury_get_budget_breakdown",
                {"months": ["2025-09"], "categories": ["Customs Duties"]},
            )
        ],
        {
            "increase": (
                "U.S. dollars",
                less(
                    one("fiscal_year_to_date", **CUSTOMS),
                    one("prior_year_to_date", **CUSTOMS),
                ),
            )
        },
    ),
    "treasury-4": Reading(
        [("treasury_get_budget", {"start": "2026", "end": "2026"})],
        {"deficit now": ("U.S. dollars", one("deficit", period="FY2026"))},
    ),
    "treasury-5": Reading(
        [
            ("treasury_get_interest_expense", {"start": "2025", "end": "2025"}),
            (
                "treasury_get_budget_breakdown",
                {"months": ["2025-09"], "categories": ["Net Interest"]},
            ),
        ],
        {
            "gross interest": ("U.S. dollars", one("total", period="FY2025")),
            "net interest": (
                "U.S. dollars",
                one("fiscal_year_to_date", month="2025-09", category="Net Interest"),
            ),
        },
    ),
    "treasury-6": Reading(
        [
            (
                "treasury_get_budget",
                {"frequency": "month", "start": "2026-11", "end": "2026-11"},
            )
        ],
        {"deficit": ("U.S. dollars", one("deficit", period="2026-11"))},
    ),
    "usaspending-1": Reading(
        [
            (
                "usaspending_rank_awards",
                {"by": "agency", "fiscal_year": 2024, "award_type": "contracts"},
            )
        ],
        {"obligations": ("U.S. dollars", one("amount", rank=1))},
        {"Defense": one("name", rank=1)},
    ),
    "usaspending-2": Reading(
        [
            (
                "usaspending_rank_awards",
                {
                    "by": "state",
                    "fiscal_year": 2025,
                    "award_type": "contracts",
                    "location": "recipient",
                },
            )
        ],
        {"obligations": ("U.S. dollars", one("amount", rank=1))},
        {"Virginia": one("name", rank=1)},
    ),
    "nyfed-2": Reading(
        [
            (
                "nyfed_get_rates",
                {
                    "rates": ["SOFR"],
                    "start_date": "2024-12-30",
                    "end_date": "2024-12-31",
                },
            )
        ],
        {
            "rise": (
                "Percent",
                less(one("value", date="2024-12-31"), one("value", date="2024-12-30")),
            )
        },
    ),
    "nyfed-3": Reading(
        [
            ("nyfed_get_rates", {"rates": ["SOFR"]}),
            ("us_search_docs", {"query": "Secured Overnight Financing Rate SOFR"}),
        ],
        says={"overnight Treasury-backed borrowing": anywhere, "median": anywhere},
    ),
    "frb-1": Reading(
        [
            (
                "frb_get_series",
                {"series_names": [DAILY], "start_year": 2016, "end_year": 2026},
            )
        ],
        {
            "yield": (
                "Percent",
                # Read the lowest value, and only if its day is the one of the key.
                lambda found: one("value", period="2020-08-04")(
                    [r for r in found if r.get("period") == lowest_day(found)]
                ),
            )
        },
    ),
    "frb-3": Reading(
        [
            (
                "frb_get_series",
                {
                    "series_names": ["CAPUTL.B50001.S"],
                    "start_year": 2020,
                    "end_year": 2020,
                },
            )
        ],
        {"capacity utilization": ("Percent", one("value", period="2020-04"))},
    ),
    "frb-4": Reading(
        [
            (
                "frb_get_series",
                {"series_names": ["DTCTL.M"], "start_year": 2026, "end_year": 2026},
            )
        ],
        {
            "consumer credit": (
                "Millions of dollars",
                one("value", scale=1e-6, period="2026-10"),
            )
        },
    ),
    "trade-3": Reading(
        [
            (
                "census_get_trade",
                {"partners": ["all countries"], "start_year": 2025, "end_year": 2025},
            )
        ],
        {
            "imports": (
                "Millions of U.S. dollars",
                one("imports", scale=1e-6, name="Mexico", period="2025"),
            )
        },
        {"Mexico": highest("name", "imports", period="2025")},
    ),
    "trade-4": Reading(
        [
            (
                "census_get_trade",
                {"partners": ["Canada"], "start_year": 2025, "end_year": 2025},
            )
        ],
        {
            "deficit": (
                "Millions of U.S. dollars",
                one("balance", scale=-1e-6, period="2025"),
            )
        },
        {
            "no, it bought more": text(
                one("balance", period="2025"),
                lambda balance: "deficit" if balance < 0 else "surplus",
            )
        },
    ),
    "pop-2": Reading(
        [
            (
                "census_get_population",
                {"geographies": ["all states"], "rank_by": "percent_change"},
            )
        ],
        {
            "growth": (
                "percent_change",
                highest("percent_change", "percent_change", year=2026),
            )
        },
        {"Idaho": highest("geography", "percent_change", year=2026)},
    ),
    "pop-3": Reading(
        [
            (
                "census_get_population",
                {"geographies": ["all states"], "rank_by": "domestic_migration"},
            )
        ],
        {
            "net domestic migration": (
                "domestic_migration",
                highest("domestic_migration", "domestic_migration", year=2026),
            )
        },
        {"North Carolina": highest("geography", "domestic_migration", year=2026)},
    ),
    "saipe-2": Reading(
        [
            (
                "census_get_small_areas",
                {
                    "geographies": ["all counties in Virginia"],
                    "years": [2025],
                    "rank_by": "median_household_income",
                },
            )
        ],
        {
            "median household income": (
                "Dollars",
                highest(
                    "estimate", "estimate", measure="median_household_income", year=2025
                ),
            )
        },
        {
            "Loudoun": highest(
                "geography", "estimate", measure="median_household_income", year=2025
            )
        },
        {
            "median household income": half_width(
                "low",
                "high",
                geography="Loudoun County, Virginia",
                measure="median_household_income",
            )
        },
    ),
    "cbp-2": Reading(
        [
            (
                "census_get_county_business",
                {"geographies": ["Clark County, Nevada"], "year": 2023},
            ),
            (
                "census_get_county_business",
                {
                    "geographies": ["Clark County, Nevada"],
                    "year": 2023,
                    "industry": "accommodation and food services",
                },
            ),
        ],
        {
            "share": (
                "Paid employees",
                percent_of(one("jobs", call=1), one("jobs", call=0)),
            )
        },
    ),
    # Prices come from BLS, so the figure of 2024 in dollars of 2025 does too.
    "acs-1": Reading(
        [
            (
                "census_get_acs",
                {
                    "variables": ["B19013_001"],
                    "geographies": ["Maryland"],
                    "years": [2024, 2025],
                },
            ),
            ("calc_real_values", {}),
        ]
    ),
    "ind-3": Reading(
        [
            (
                "census_get_indicators",
                {"indicators": [OWNERS], "start_year": 2025, "end_year": 2026},
            )
        ],
        {"homeownership rate": ("Percent", one("value", period="2026-Q3"))},
        {
            "not a significant change": verdict(
                one("value", period="2026-Q3"),
                one("sampling_error", period="2026-Q3"),
                one("value", period="2025-Q3"),
                one("sampling_error", period="2025-Q3"),
            )
        },
    ),
    "rep-1": Reading(
        [
            (
                "census_get_report_table",
                {
                    "report": "health_insurance",
                    "table": 2,
                    "row_contains": "All Ages -- Both Sexes > Percent",
                },
            )
        ],
        {"uninsured": ("Percent", one("Uninsured", label="2025"))},
        {
            "not a significant change": verdict(
                one("Uninsured", label="2025"),
                one(LAST_MARGIN, label="2025"),
                one("Uninsured", label="2024"),
                one(LAST_MARGIN, label="2024"),
            )
        },
    ),
    "dhs-1": Reading(
        [
            (
                "dhs_get_refugees_and_asylum",
                {"kind": "refugees", "start_year": 2024, "end_year": 2024},
            )
        ],
        {
            "refugee arrivals": (
                "People admitted",
                one("counts.refugee_arrivals", nationality="Total", period="FY2024"),
            )
        },
    ),
    "dhs-2": Reading(
        [("dhs_get_removals_and_returns", {"start_year": 2023, "end_year": 2023})],
        {
            "removals": (
                "departures",
                one("counts.removals", nationality="Total", period="FY2023"),
            )
        },
    ),
    "dhs-3": Reading(
        [
            (
                "dhs_get_refugees_and_asylum",
                {"kind": "asylum", "start_year": 2024, "end_year": 2024},
            )
        ],
        {
            "people granted asylum": (
                "Individuals|people",
                one("counts.asylum_grants", nationality="Total", period="FY2024"),
            )
        },
    ),
    "dhs-4": Reading(
        [
            (
                "dhs_get_immigration",
                {
                    "measure": "permanent_residents",
                    "start_year": 2024,
                    "end_year": 2024,
                },
            )
        ],
        {
            "new permanent residents": (
                "Persons|people",
                one("persons", country="Total", fiscal_year=2024),
            )
        },
    ),
    "dhs-5": Reading(
        [
            (
                "dhs_get_immigration",
                {
                    "measure": "permanent_residents",
                    "countries": ["Ecuador"],
                    "start_year": 2024,
                    "end_year": 2024,
                },
            )
        ],
        {
            "new permanent residents": (
                "Persons|people",
                one("persons", country="Ecuador", fiscal_year=2024),
            )
        },
    ),
    "fema-1": Reading(
        [
            (
                "fema_search_disasters",
                {
                    "states": ["CA"],
                    "start_year": 2020,
                    "end_year": 2020,
                    "declaration_types": ["major_disaster"],
                },
            )
        ],
        {"major disasters": ("major_disaster", one("matches"))},
    ),
    "fema-2": Reading(
        [("fema_search_disasters", {"query": "Harvey", "states": ["TX"]})],
        {
            "approved for households": (
                FEMA_AID,
                one("individual_assistance", disaster_number=4332),
            )
        },
    ),
    "fema-3": Reading(
        [
            (
                "fema_search_disasters",
                {
                    "query": name,
                    "states": [state],
                    "declaration_types": ["major_disaster"],
                },
            )
            for name, state in (("Katrina", "LA"), ("Sandy", "NY"), ("Maria", "PR"))
        ],
        {
            "public assistance for Maria": (
                FEMA_AID,
                one("public_assistance", state="Puerto Rico"),
            )
        },
        {"Maria": highest("name", "public_assistance")},
    ),
    "irs-3": Reading(
        [
            (
                "irs_get_state_income",
                {
                    "states": ["all states"],
                    "years": [2023],
                    "items": ["agi"],
                    "rank_by": "average",
                },
            )
        ],
        {
            "average income": (
                "average",
                one("average", name="Connecticut", year=2023, item="agi"),
            )
        },
        {
            "Connecticut": lambda found: highest("name", "average", item="agi")(
                [row for row in found if row.get("state") != "DC"]
            )
        },
    ),
    "irs-4": Reading(
        [
            (
                "irs_get_state_income",
                {"states": ["MS"], "years": [2023], "items": ["earned_income_credit"]},
            )
        ],
        {
            "share": (
                "returns",
                percent_of(
                    one("returns_with_item", year=2023), one("all_returns", year=2023)
                ),
            )
        },
    ),
    "nces-1": Reading(
        [("nces_get_test_scores", {**READING, "places": ["MS", "National public"]})],
        {
            "Mississippi": (
                "scale",
                one("value", place="Mississippi", year=2024),
            ),
            "national public": (
                "scale",
                one("value", place="National public", year=2024),
            ),
        },
    ),
    "nces-2": Reading(
        [
            (
                "nces_get_test_scores",
                {**MATH, "start_year": 2022, "end_year": 2024, "compare_year": 2022},
            )
        ],
        {"score in 2024": ("scale", one("value", year=2024))},
        {"not a significant change": nces_verdict(from_year=2022, to_year=2024)},
    ),
    "nces-3": Reading(
        [
            (
                "nces_get_test_scores",
                {**MATH, "start_year": 2019, "end_year": 2024, "compare_year": 2019},
            )
        ],
        {"fall": ("scale", one("change", from_year=2019, to_year=2024))},
        {"a significant change": nces_verdict(from_year=2019, to_year=2024)},
    ),
    "nces-4": Reading(
        [("nces_get_test_scores", {**READING, "places": ["MS"], "compare_year": 2022})],
        says={"not a significant change": nces_verdict(from_year=2022, to_year=2024)},
    ),
    "bjs-1": Reading(
        [VIOLENCE],
        {
            "rate in 2024": ("per 1,000", one("value", year=2024, counted="all")),
            "rate in 2023": ("per 1,000", one("value", year=2023, counted="all")),
        },
        {"not a significant change": one("change_since", year=2023, counted="all")},
    ),
    "bjs-2": Reading(
        [VIOLENCE],
        {
            "rate in 2024": ("per 1,000", one("value", year=2024, counted="all")),
            "rate in 2020": ("per 1,000", one("value", year=2020, counted="all")),
        },
        {"a significant change": one("change_since", year=2020, counted="all")},
    ),
    "bjs-3": Reading([VIOLENCE], says={"no, homicide is left out": anywhere}),
    "noaa-1": Reading(
        [
            (
                "noaa_get_climate",
                {
                    "places": ["US"],
                    "span": "year",
                    "start_year": 2025,
                    "end_year": 2025,
                },
            )
        ],
        {"average temperature": ("Fahrenheit", one("value", period="2025"))},
        {"fourth warmest": text(one("rank_highest", period="2025"), "{:.0f}th".format)},
    ),
    "noaa-3": Reading(
        [
            (
                "noaa_get_climate",
                {
                    "places": ["AK"],
                    "span": "year",
                    "start_year": 2019,
                    "end_year": 2019,
                },
            )
        ],
        {"average temperature": ("Fahrenheit", one("value", period="2019"))},
    ),
    "usdm-3": Reading(
        [
            (
                "usdm_get_drought",
                {
                    "places": ["lower 48"],
                    "start_date": "2026-12-22",
                    "end_date": "2026-12-22",
                },
            )
        ],
        {
            "share in drought": (
                "Percent of the area",
                one("values.d1_or_worse", map_date="2026-12-22"),
            )
        },
    ),
    "usdm-4": Reading(
        [
            (
                "usdm_get_drought",
                {
                    "places": ["UT", "NV", "AZ", "CA"],
                    "start_date": "2021-06-29",
                    "end_date": "2021-06-29",
                },
            )
        ],
        {
            "Utah in D4": (
                "Percent of the area",
                one("values.d4", name="Utah", map_date="2021-06-29"),
            )
        },
        {"Utah": highest("name", "values.d4", map_date="2021-06-29")},
    ),
    "epa-1": Reading(
        [
            (
                "epa_get_air_quality",
                {
                    "places": ["Los Angeles County, CA"],
                    "start_year": 2024,
                    "end_year": 2024,
                },
            )
        ],
        {"days above 100": ("days_over_100", one("days_over_100", year=2024))},
    ),
    "epa-2": Reading(
        [("epa_rank_air_quality", {"year": 2024})],
        {"days above 100": ("days_over_100", one("days_over_100", rank=1))},
        {"Riverside": one("place", rank=1)},
    ),
    "epa-4": Reading(
        [
            (
                "epa_get_air_quality",
                {"places": ["Los Angeles County, CA"], "start_year": 2024},
            ),
            ("us_search_docs", {"query": "air quality index 101 to 150"}),
        ],
        # The name of a field, unhealthy_for_sensitive_days, does not give the range.
        says={"unhealthy for sensitive groups": around(r"\b101\b")},
    ),
    "cdc-2": Reading(
        [("cdc_get_state_health", {"start": "2025", "end": "2025"})],
        says={
            "none": text(
                highest("percent", "percent", year="2025", group="Overall"),
                lambda top: "none" if top < 40 else f"the highest is {top}",
            )
        },
    ),
    "cdc-4": Reading(
        [("cdc_get_infant_maternal_mortality", {"start": "2024-12", "end": "2024-12"})],
        {
            "rate": (
                "per 1,000 live births",
                one(
                    "rate",
                    month="2024-12",
                    topic="Overall",
                    indicator="Infant mortality",
                    race="All races and origins",
                ),
            )
        },
    ),
    # The only tool with this year has the provisional count.
    "cdc-6": Reading(
        [("cdc_get_deaths", {"frequency": "year", "start": "2021", "end": "2021"})],
        {"deaths": ("deaths", one("deaths", period="2021"))},
    ),
    "cms-1": Reading(
        [
            (
                "cms_get_medicare_enrollment",
                {"frequency": "year", "start": "2025", "end": "2025"},
            )
        ],
        {"share": ("percent", one("medicare_advantage_percent", period="2025"))},
    ),
    "cms-3": Reading(
        [
            (
                "cms_get_medicare_enrollment",
                {
                    "places": ["all states"],
                    "start": "2026-08",
                    "end": "2026-08",
                    "rank_by": "medicare_advantage_percent",
                },
            )
        ],
        {
            "share": (
                "percent",
                one("medicare_advantage_percent", place="Michigan", period="2026-08"),
            )
        },
        {
            "Michigan": lambda found: highest("place", "medicare_advantage_percent")(
                [row for row in found if row.get("place") != "Puerto Rico"]
            )
        },
    ),
    "philly-2": Reading(
        [("phillyfed_get_payroll_revisions", {"months": ["2024-08"]})],
        {
            "first": (
                "Thousands of persons",
                one("change", scale=1e-3, month="2024-08", release_number=1),
            ),
            "latest": (
                "Thousands of persons",
                one("change", scale=1e-3, month="2024-08", release="2026-11"),
            ),
        },
    ),
    "philly-4": Reading(
        [("phillyfed_get_gdp_revisions", {"quarters": ["2008-Q4"]})],
        {
            "first": ("Percent", one("growth", quarter="2008-Q4", estimate="first")),
            "latest": ("Percent", one("growth", quarter="2008-Q4", vintage="2026-12")),
        },
    ),
    "cal-1": Reading(
        [("us_get_release_calendar", {"query": "retail", "from_date": "2026-12-26"})],
        says={
            "January 15, 2027": one(
                "date",
                title="Advance Monthly Sales for Retail and Food Services",
                period="December 2026",
            )
        },
    ),
    "cal-2": Reading(
        [
            (
                "us_get_release_calendar",
                {"query": "housing starts", "from_date": "2026-12-26"},
            )
        ],
        says={"January 20, 2027": one("date", period="December 2026")},
    ),
    "multi-4": Reading(
        [
            ("irs_get_state_migration", {"states": ["FL"], "years": [2024]}),
            (
                "irs_get_migration_flows",
                {"state": "FL", "other_states": ["NY"], "years": [2024]},
            ),
        ],
        {
            "net gain": ("people", one("net.people", call=0, period="2023-2024")),
            "from New York": (
                "people",
                one("arrived.people", call=1, other_state="NY", period="2023-2024"),
            ),
        },
    ),
    "multi-5": Reading(
        [
            (
                "census_get_trade",
                {"partners": ["Vietnam"], "start_year": 2025, "end_year": 2025},
            ),
            (
                "treasury_get_budget_breakdown",
                {"months": ["2025-09"], "categories": ["Customs Duties"]},
            ),
        ],
        {
            "deficit with Vietnam": (
                "Millions of U.S. dollars",
                one("balance", scale=-1e-6, period="2025"),
            ),
            "customs duties": ("U.S. dollars", one("fiscal_year_to_date", **CUSTOMS)),
        },
    ),
    "multi-6": Reading(
        [
            (
                "bts_get_transport",
                {
                    "series": ["vehicle_miles", "gasoline_price"],
                    "start": "2026-08",
                    "end": "2026-08",
                },
            )
        ],
        {
            "vehicle miles": (
                "Miles",
                one("value", series="vehicle_miles", period="2026-08"),
            ),
            "price of regular gasoline": (
                "Dollars",
                one("value", series="gasoline_price", period="2026-08"),
            ),
        },
    ),
    "def-1": Reading(
        [("us_search_docs", {"query": "FHFA house price index", "top": 5})],
        says={"repeat sales of the same homes": anywhere},
    ),
    "def-2": Reading(
        [
            ("usdm_get_drought", {"places": ["US"]}),
            ("us_search_docs", {"query": "exceptional drought D4"}),
        ],
        says={"the driest 2 percent": anywhere},
    ),
}
