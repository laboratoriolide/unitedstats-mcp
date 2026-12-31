"""Where each tool's answer keeps its periods, places, figures, units and margins.

A tool is drawn only if it is listed here, because a chart needs a title and a unit for
each figure, and many answers give them only in the description of a field.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, NamedTuple

from unitedstats.epa import checks as epa
from unitedstats.fna import checks as fna
from unitedstats.hmda import checks as hmda
from unitedstats.irs import checks as irs
from unitedstats.ncua import checks as ncua

Row = dict[str, Any]
# A 95 percent interval is this many standard errors on each side.
Z_95 = 1.96
MARGIN_90 = "90% margin of error"
MARGIN_95 = "95% margin of error"
INTERVAL_90 = "90% confidence interval"
INTERVAL_95 = "95% confidence interval"
FROM_ERROR = "95% confidence interval, computed as 1.96 standard errors"


class Figure(NamedTuple):
    """One figure of an answer.

    Text in braces comes from the answer. Of several titles split by '|', the first
    whose words the answer has is used. `field` is where the value is, with a dot for a
    value inside another.
    """

    title: str
    units: str
    field: str
    low: str = ""
    high: str = ""
    margin: str = ""  # half of the interval
    margin_times: float = 1
    interval: str = ""  # what the interval is


Figures = dict[str, Figure]


@dataclass(frozen=True)
class Shape:
    rows: (
        str  # the list, and the list inside each of its entries: 'series.observations'
    )
    names: tuple[str, ...]  # the columns that tell one series from another
    figures: Figures | Callable[[Row], Figures]
    period: str = "period"
    split: str = ""  # the column that says which figure is in the row
    melt: str = ""  # a column with several figures by kind, each drawn by itself
    about: str = ""  # goes under the title
    of: str = ""  # how many places there were before the answer kept some


def _same(units: str, titles: dict[str, str]) -> Figures:
    return {field: Figure(title, units, field) for field, title in titles.items()}


SERIES = {"value": Figure("{title}", "{units}", "value")}


DEBT_MEASURES = {
    "balance": "Household debt",
    "debt_per_person": "Debt per person with a credit report",
    "delinquent": "Household debt late by 30 days or more",
    "seriously_delinquent": "Household debt late by 90 days or more",
    "mortgage_seriously_delinquent": "Mortgage debt late by 90 days or more",
    "new_delinquent": "Household debt newly late by 30 days, in four quarters",
    "new_seriously_delinquent": "Household debt newly late by 90 days, in four quarters",
}
LOANS = {
    "total": "all loans",
    "mortgage": "mortgages",
    "home_equity_line": "home equity lines",
    "auto_loan": "auto loans",
    "credit_card": "credit cards",
    "student_loan": "student loans",
    "other": "other loans",
}


def _household_debt(data: Row) -> Figures:
    title = DEBT_MEASURES[data["measure"]]
    return _same("{units}", {loan: f"{title}: {name}" for loan, name in LOANS.items()})


def _state_debt(data: Row) -> Figures:
    return {"value": Figure(DEBT_MEASURES[data["measure"]], "{units}", "value")}


def _estimates(data: Row) -> Figures:
    lines = data["variables"]
    title = lines[0]["label"] if len(lines) == 1 else lines[0]["title"]
    return {
        "estimate": Figure(
            title,
            "{line_unit}",
            "estimate",
            margin="margin_of_error",
            interval=MARGIN_90,
        )
    }


def _split(field: str, interval: str) -> Callable[[Row], Figures]:
    """For answers with a dictionary of units, such as 'Percent: People in poverty'."""

    def figures(data: Row) -> Figures:
        found = {}
        for name, text in data["units"].items():
            unit, _, title = text.partition(": ")
            if not title:
                title = name.replace("_", " ").capitalize()
            found[name] = Figure(title, unit, field, "low", "high", interval=interval)
        return found

    return figures


def _drought(data: Row) -> Figures:
    places = data.get("places") or data["rows"]
    values = (places[0]["weeks"][0] if "weeks" in places[0] else places[0])["values"]
    levels = {key.lower(): text.split(":")[0] for key, text in data["levels"].items()}
    found = {}
    # d1 first: it is what the news calls drought.
    for key in sorted(values, key=lambda k: ("d1" not in k, k)):
        level, _, counting = key.partition("_")
        title = "No drought and not dry"
        if level in levels:
            worse = " or worse" if counting == "or_worse" else ""
            title = f"{levels[level]}{worse} ({level.upper()})"
        found[key] = Figure(title, "{units}", f"values.{key}")
    return found


def _flows(units: str) -> Callable[[Row], Figures]:
    def figures(data: Row) -> Figures:
        return {
            kind: Figure(
                f"{{title}}: {kind.replace('_', ' ')}", units, f"counts.{kind}"
            )
            for kind in data["definitions"]
        }

    return figures


def _money(data: Row) -> Figures:
    return _same(
        "Thousands of U.S. dollars",
        {
            "assets": "Bank assets",
            "deposits": "Bank deposits",
            "domestic_deposits": "Domestic deposits of banks",
            "net_loans": "Loans and leases of banks, after allowances",
            "equity": "Equity of banks",
            "net_income": "Net income of banks in the period",
        },
    )


NOAA = {
    "value": Figure("{description}", "{units}", "value"),
    "departure": Figure(
        "{description}: difference from the 1901-2000 average", "{units}", "departure"
    ),
    "percent_of_normal": Figure(
        "{description}: percent of the 1901-2000 average",
        "Percent of normal",
        "percent_of_normal",
    ),
}
AIR = {
    field: Figure(title, epa.UNITS[field], field)
    for field, title in {
        "days_over_100": "Days with air unhealthy at least for sensitive groups",
        "median_aqi": "Median air quality index",
        "max_aqi": "Air quality index on the worst day of the year",
        "percentile_90_aqi": "Air quality index, 90th percentile of the days",
        "percent_good": "Days with good air",
        "good_days": "Days with good air",
        "moderate_days": "Days with moderate air",
        "unhealthy_for_sensitive_days": "Days unhealthy for sensitive groups",
        "unhealthy_days": "Days with air unhealthy for everyone",
        "very_unhealthy_days": "Days with very unhealthy air",
        "hazardous_days": "Days with hazardous air",
    }.items()
}
NAEP = "NAEP {subject}, grade {grade}: {measure}"
# NCES asks to report the whole number that it prints.
SCORE = {
    "score": Figure(
        NAEP,
        "{units}",
        "published_as",
        margin="standard_error",
        margin_times=Z_95,
        interval=FROM_ERROR,
    )
}
VICTIMS = {
    "value": Figure(
        "Criminal victimization | Violent victimization",
        "{unit}",
        "value",
        margin="margin_of_error",
        interval=MARGIN_95,
    )
}
HOUSE_CHANGES = {
    f"change_{key}": Figure(
        f"Change in house prices over {words} ({{index}} index)",
        "Percent",
        f"change_{key}",
    )
    for key, words in {
        "five_years": "five years",
        "year": "a year",
        "quarter": "a quarter",
    }.items()
}
MOVES = {
    f"{flow}_{unit}": Figure(f"{what}: {title}", irs.FLOW_UNITS[unit], f"{flow}.{unit}")
    for flow, what in {
        "net": "Moves, arrivals minus departures",
        "arrived": "Moved in",
        "left": "Moved out",
    }.items()
    for unit, title in {
        "people": "people on the tax returns",
        "returns": "tax returns",
        "agi": "income on the tax returns",
    }.items()
}
FLOWS = {
    key: figure._replace(title=f"{{name}}, {figure.title}")
    for key, figure in MOVES.items()
}

SHAPES: dict[str, Shape] = {
    "bls_get_series": Shape("series.observations", ("title",), SERIES),
    "bls_get_latest": Shape("series.observations", ("title",), SERIES),
    "frb_get_series": Shape("series.observations", ("title",), SERIES),
    "bts_get_transport": Shape("series.observations", ("title",), SERIES),
    "eia_get_energy": Shape("series.observations", ("place", "category"), SERIES),
    "census_get_indicators": Shape("series.observations", ("title",), SERIES),
    "ers_get_farm_finances": Shape(
        "series.observations", ("title", "place"), SERIES, "year"
    ),
    "us_get_vintage": Shape("values", ("title",), SERIES),
    "nyfed_get_rates": Shape(
        "rates.observations",
        ("title",),
        SERIES
        | {
            "volume_billions": Figure(
                "{title}: volume", "Billions of U.S. dollars", "volume_billions"
            )
        },
        "date",
    ),
    "nyfed_get_household_debt": Shape("rows", (), _household_debt),
    "nyfed_get_state_debt": Shape("rows", ("state",), _state_debt),
    "frb_get_wealth_distribution": Shape(
        "groups.observations",
        ("group",),
        {
            "share": Figure(
                "{component}: share of each group", "{share_units}", "share"
            ),
            "level": Figure("{component} of each group", "{level_units}", "level"),
        },
    ),
    "calc_real_values": Shape(
        "figures",
        (),
        {
            "real": Figure(
                "{title}, adjusted for inflation",
                "{units}, in prices of {price_index[dollars_of]}",
                "real",
                margin="real_margin_of_error",
                interval=MARGIN_90,
            ),
            "published": Figure(
                "{title}",
                "{units}, not adjusted for inflation",
                "published",
                margin="margin_of_error",
                interval=MARGIN_90,
            ),
        },
        about="{place}",
    ),
    "calc_per_person": Shape(
        "figures",
        (),
        {
            "per_person": Figure(
                "{title}, per person", "{per_person_units}", "per_person"
            )
        },
        about="{place}",
    ),
    "census_get_trade": Shape(
        "partners.observations",
        ("name",),
        _same(
            "{units}",
            {
                "imports": "U.S. imports of goods",
                "exports": "U.S. exports of goods",
                "balance": "U.S. trade balance in goods, exports minus imports",
            },
        ),
    ),
    "census_get_trade_by_product": Shape(
        "products",
        ("name",),
        {
            "value": Figure("U.S. {flow} of goods by product", "{units}", "value"),
            "average_duty_rate": Figure(
                "Average duty rate on U.S. imports, calculated duty over value",
                "Percent",
                "average_duty_rate",
            ),
        },
        about="{partner}",
        of="total_products",
    ),
    "census_get_acs": Shape("observations", ("geography", "line"), _estimates),
    "census_get_population": Shape(
        "places.observations",
        ("geography",),
        _same(
            "People",
            {
                "population": "Population on July 1",
                "change": "Change in population over the year",
                "births": "Births",
                "deaths": "Deaths",
                "natural_change": "Births minus deaths",
                "international_migration": "Net international migration",
                "domestic_migration": "Net domestic migration",
                "net_migration": "Net migration",
            },
        )
        | {
            "percent_change": Figure(
                "Change in population over the year", "Percent", "percent_change"
            )
        },
        "year",
        about="Vintage {vintage} estimates",
        of="total_places",
    ),
    "census_get_small_areas": Shape(
        "places.estimates",
        ("geography",),
        _split("estimate", INTERVAL_90),
        "year",
        split="measure",
        about="{source}",
        of="total_places",
    ),
    "census_get_county_business": Shape(
        "places",
        ("geography",),
        {
            "jobs": Figure("Jobs", "Paid employees in mid-March", "jobs"),
            "annual_payroll": Figure(
                "Payroll of the year", "Thousands of dollars", "annual_payroll"
            ),
            "pay_per_job": Figure(
                "Payroll divided by jobs", "Dollars per job", "pay_per_job"
            ),
            "establishments": Figure("Workplaces", "Workplaces", "establishments"),
        },
        "year",
        about="Industry: {industry}. {source}",
        of="total_places",
    ),
    "cdc_get_birth_rates": Shape(
        "rows",
        ("topic", "indicator", "race"),
        {"rate": Figure("Birth indicators", "{unit}", "rate")},
        "month",
    ),
    "cdc_get_death_rates": Shape(
        "rows",
        ("indicator", "race"),
        {"rate": Figure("Death rate", "{unit}", "rate")},
        "month",
    ),
    "cdc_get_infant_maternal_mortality": Shape(
        "rows",
        ("topic", "indicator", "race"),
        {"rate": Figure("Infant or maternal mortality", "{unit}", "rate")},
        "month",
    ),
    "cdc_get_birth_death_counts": Shape(
        "rows", ("state",), {"count": Figure("{units}", "{units}", "count")}, "month"
    ),
    "cdc_get_deaths": Shape(
        "rows",
        ("state",),
        _same(
            "Deaths",
            {
                "deaths": "Deaths from all causes",
                "covid_19": "Deaths from COVID-19",
                "pneumonia": "Deaths from pneumonia",
                "influenza": "Deaths from influenza",
            },
        ),
    ),
    "cdc_get_state_death_rates": Shape(
        "rows",
        ("state", "cause"),
        {"rate": Figure("Death rate", "{units}", "rate")},
        "quarter",
    ),
    "cdc_get_leading_causes": Shape(
        "rows",
        ("state", "cause"),
        {
            "deaths": Figure("Deaths by cause", "Deaths", "deaths"),
            "age_adjusted_rate": Figure(
                "Death rate by cause, age-adjusted",
                "Deaths per 100,000 people",
                "age_adjusted_rate",
            ),
        },
        "year",
    ),
    "cdc_get_life_expectancy": Shape(
        "rows",
        ("state", "sex"),
        life := {
            "life_expectancy": Figure(
                "Life expectancy at birth",
                "Years",
                "life_expectancy",
                margin="standard_error",
                margin_times=Z_95,
                interval=FROM_ERROR,
            )
        },
        "year",
    ),
    "cdc_get_state_life_expectancy": Shape("rows", ("state", "sex"), life, "year"),
    "cdc_get_state_health": Shape(
        "rows",
        ("state", "group"),
        {
            "percent": Figure(
                "{units}", "Percent", "percent", "low", "high", interval=INTERVAL_95
            )
        },
        "year",
        about="{rate_type} rate",
    ),
    "cdc_get_county_health": Shape(
        "rows",
        ("place",),
        lambda data: {
            name: Figure(
                text, "Percent", "percent", "low", "high", interval=INTERVAL_95
            )
            for name, text in data["units"].items()
        },
        "year",
        split="measure",
        about="{rate_type} rate, estimated with a model",
        of="total_places",
    ),
    "cms_get_medicare_enrollment": Shape(
        "rows",
        ("place",),
        _same(
            "People",
            {
                "beneficiaries": "People enrolled in Medicare",
                "original_medicare": "People in Original Medicare",
                "medicare_advantage": "People in Medicare Advantage",
                "aged": "People 65 or older in Medicare",
                "disabled": "People under 65 in Medicare",
                "part_d": "People with Medicare drug coverage",
                "dual_eligible": "People in both Medicare and Medicaid",
            },
        )
        | {
            "medicare_advantage_percent": Figure(
                "People in Medicare who chose Medicare Advantage",
                "Percent of beneficiaries",
                "medicare_advantage_percent",
            )
        },
        of="total_places",
    ),
    "cms_get_medicaid_enrollment": Shape(
        "rows",
        ("place",),
        _same(
            "People",
            {
                "total": "People enrolled in Medicaid and CHIP",
                "preliminary_total": "People enrolled in Medicaid and CHIP, as first "
                "reported each month",
                "medicaid": "People enrolled in Medicaid",
                "chip": "People enrolled in CHIP",
                "children": "Children enrolled in Medicaid or CHIP",
                "adults": "Adults enrolled in Medicaid",
            },
        ),
    ),
    "treasury_get_debt": Shape(
        "rows",
        (),
        _same(
            "{units}",
            {
                "total": "Federal debt",
                "held_by_public": "Federal debt held by the public",
                "intragovernmental": "Federal debt owed to federal funds and accounts",
            },
        ),
    ),
    "treasury_get_budget": Shape(
        "rows",
        (),
        _same(
            "{units}",
            {
                "deficit": "Federal deficit (a negative number is a surplus)",
                "receipts": "Federal receipts",
                "outlays": "Federal spending",
            },
        ),
    ),
    "treasury_get_budget_breakdown": Shape(
        "rows",
        ("side", "category"),
        _same(
            "{units}",
            {
                "fiscal_year_to_date": "Federal budget since the fiscal year began",
                "month_amount": "Federal budget in the month",
            },
        ),
        "month",
    ),
    "treasury_get_interest_rates": Shape(
        "rows",
        ("security_type", "security"),
        {
            "rate": Figure(
                "Average interest rate on the federal debt", "{units}", "rate"
            )
        },
        "month",
    ),
    "treasury_get_interest_expense": Shape(
        "rows",
        (),
        _same(
            "{units}",
            {
                "total": "Interest on the federal debt",
                "public_issues": "Interest on federal debt held by the public",
                "government_accounts": "Interest paid to federal funds and accounts",
            },
        ),
    ),
    "usaspending_get_awards": Shape(
        "rows",
        (),
        _same(
            "{units}",
            {
                "total": "Federal awards",
                "contracts": "Federal contracts",
                "grants": "Federal grants",
                "direct_payments": "Federal direct payments",
                "loans": "Expected cost of federal loans",
                "contract_vehicles": "Money put on federal contract vehicles",
                "other": "Federal insurance and other assistance",
            },
        ),
        about="{scope}",
    ),
    "usaspending_rank_awards": Shape(
        "rows",
        ("name",),
        {"amount": Figure("Federal awards", "{units}", "amount")},
        "fiscal_year",
        about="{scope}",
        of="count",
    ),
    "fhfa_get_house_prices": Shape(
        "places.observations",
        ("name",),
        {
            "value": Figure(
                "House prices ({index} index)",
                "{units}",
                "value",
                margin="standard_error",
                margin_times=Z_95,
                interval=FROM_ERROR,
            ),
            "change_year": Figure(
                "Change in house prices from a year earlier ({index} index)",
                "Percent",
                "change_year",
            ),
        },
    ),
    "fhfa_rank_house_prices": Shape(
        "rows", ("name",), HOUSE_CHANGES, of="places_ranked"
    ),
    "fdic_get_bank_financials": Shape(
        "rows",
        ("name",),
        lambda data: (
            _money(data)
            | _same(
                "Percent",
                {
                    "return_on_assets": "Return on assets, at an annual rate",
                    "return_on_equity": "Return on equity, at an annual rate",
                    "net_interest_margin": "Net interest margin, at an annual rate",
                    "noncurrent_loan_rate": "Loans 90 days past due or not accruing",
                    "net_charge_off_rate": "Loans written off, at an annual rate",
                    "cet1_ratio": "Common equity tier 1 capital ratio",
                },
            )
        ),
        "quarter",
    ),
    "fdic_get_industry": Shape(
        "rows",
        (),
        lambda data: _money(data) | _same("Banks", {"institutions": "Number of banks"}),
        about="{coverage}",
    ),
    "fdic_get_failures": Shape(
        "years",
        (),
        _same("Banks", {"count": "Bank failures and assistance"})
        | _same(
            "Thousands of U.S. dollars",
            {
                "assets": "Assets of failed banks",
                "deposits": "Deposits of failed banks",
                "estimated_loss": "Estimated loss of the insurance fund",
            },
        ),
        "year",
    ),
    "fdic_get_local_deposits": Shape(
        "banks",
        ("name",),
        {
            "deposits": Figure(
                "Bank deposits in {area}", "Thousands of U.S. dollars", "deposits"
            ),
            "share": Figure(
                "Share of bank deposits in {area}", "Percent of deposits", "share"
            ),
        },
        "date",
        of="institutions",
    ),
    "hmda_get_home_loans": Shape(
        "rows",
        ("place", "group"),
        {
            field: Figure(title, hmda.UNITS[field], field)
            for field, title in {
                "originated": "Home loans made",
                "originated_amount": "Amount of the home loans made",
                "applications": "Applications for home loans",
                "denied": "Applications for home loans denied",
            }.items()
        }
        | {
            "denial_rate": Figure(
                "Denial rate of home loan applications",
                "Percent of the applications decided by the lender",
                "denial_rate",
            )
        },
        "year",
    ),
    "ncua_get_credit_union_totals": Shape(
        "rows",
        ("place",),
        {
            field: Figure(title, ncua.UNITS[field], field)
            for field, title in {
                "members": "Members of credit unions",
                "assets": "Assets of credit unions",
                "loans": "Loans of credit unions",
                "shares_and_deposits": "Savings in credit unions",
                "credit_unions": "Number of credit unions",
                "net_income_annual_rate": "Net income of credit unions",
            }.items()
        },
        "quarter",
    ),
    "dhs_get_immigration": Shape(
        "countries.values",
        ("country",),
        {"persons": Figure("{title}", "People", "persons")},
        "fiscal_year",
    ),
    "dhs_get_green_card_classes": Shape(
        "countries",
        ("country", "kind"),
        {"persons": Figure("{title}", "People", "amount")},
        "fiscal_year",
        melt="persons",
    ),
    "dhs_get_border_encounters": Shape(
        "citizenships.observations",
        ("citizenship",),
        _same(
            "Encounters",
            {
                "encounters": "Encounters at the border",
                "apprehensions": "Apprehensions by the Border Patrol",
                "inadmissibles": "People found inadmissible at ports of entry",
                "expulsions": "Expulsions under Title 42",
            },
        ),
        about="Border: {border}",
    ),
    "dhs_get_refugees_and_asylum": Shape(
        "nationalities.periods", ("nationality",), _flows("People")
    ),
    "dhs_get_removals_and_returns": Shape(
        "nationalities.periods", ("nationality",), _flows("Number of events")
    ),
    "fema_get_disaster_totals": Shape(
        "rows",
        ("state", "incident_type"),
        _same(
            "{units}",
            {
                "total_assistance": "Federal disaster aid",
                "individual_assistance": "Disaster aid approved for people",
                "public_assistance": "Disaster aid for governments and nonprofits",
                "hazard_mitigation": "Aid to reduce the damage of future disasters",
            },
        )
        | _same("Declarations", {"declarations": "Disaster declarations"}),
        "year",
        about="By year of the declaration",
    ),
    "irs_get_state_income": Shape(
        "rows",
        ("name", "income_class", "item"),
        {
            "amount": Figure(
                "Amount on tax returns", irs.INCOME_UNITS["amount"], "amount"
            ),
            "average": Figure(
                "Average for each tax return that has the item",
                "U.S. dollars",
                "average",
            ),
            "percent_of_agi": Figure(
                "Amount as a share of income", "Percent of income", "percent_of_agi"
            ),
            "returns_with_item": Figure(
                "Tax returns with the item", "Tax returns", "returns_with_item"
            ),
        },
        "year",
        of="total_states",
    ),
    "irs_get_state_migration": Shape("rows", ("name",), MOVES, of="total_states"),
    "irs_get_migration_flows": Shape("rows", ("name",), FLOWS, of="total_states"),
    "ers_get_food_prices": Shape(
        "items.annual",
        ("item",),
        {
            "percent_change": Figure(
                "Change in the yearly average price", "Percent", "percent_change"
            )
        },
        "year",
    ),
    "ers_get_food_price_forecasts": Shape(
        "forecasts",
        (),
        {
            "midpoint": Figure(
                "Forecasts of the change in prices in {year}: {item}",
                "Percent",
                "midpoint",
                "lower_bound",
                "upper_bound",
                interval="95% prediction interval",
            )
        },
        "made",
        about="By the month of the forecast",
    ),
    "ers_get_food_security": Shape(
        "rows",
        ("place", "group"),
        {
            "food_insecure_percent": Figure(
                "Households with food insecurity",
                "Percent of households or people in the group",
                "food_insecure_percent",
                margin="food_insecure_margin_of_error",
                interval=MARGIN_90,
            ),
            "very_low_food_security_percent": Figure(
                "Households with very low food security",
                "Percent of households or people in the group",
                "very_low_food_security_percent",
                margin="very_low_margin_of_error",
                interval=MARGIN_90,
            ),
        },
    ),
    "fna_get_snap": Shape(
        "rows",
        ("place",),
        {
            field: Figure(title, fna.SNAP[field].units, field)
            for field, title in {
                "persons": "People in SNAP (food stamps)",
                "households": "Households in SNAP (food stamps)",
                "benefits": "SNAP (food stamp) benefits",
                "benefit_per_person": "SNAP (food stamp) benefit per person",
                "benefit_per_household": "SNAP (food stamp) benefit per household",
            }.items()
        },
    ),
    "fna_get_snap_costs": Shape(
        "rows",
        (),
        {
            field: Figure(title, fna.COSTS[key].units, field)
            for key, field, title in (
                ("total_costs", "total_costs", "Federal cost of SNAP (food stamps)"),
                ("benefits", "benefits", "SNAP (food stamp) benefits"),
                ("other_costs", "other_costs", "Other federal costs of SNAP"),
                ("persons", "persons_thousands", "People in SNAP (food stamps)"),
                (
                    "benefit_per_person",
                    "benefit_per_person",
                    "SNAP (food stamp) benefit per person",
                ),
            )
        },
    ),
    "nces_get_test_scores": Shape("rows", ("place",), SCORE, "year"),
    "nces_compare_states": Shape("rows", ("place",), SCORE, "year"),
    "bjs_get_victimization": Shape("rows", ("crime",), VICTIMS, "year"),
    "bjs_get_violent_crime_trend": Shape(
        "rows",
        ("counted",),
        {"value": VICTIMS["value"]._replace(title="Violent victimization")},
        "year",
    ),
    "bjs_get_victimization_by_group": Shape(
        "rows", ("crime", "group"), VICTIMS, "year"
    ),
    "fbi_get_yearly_crime": Shape(
        "years",
        ("place",),
        {
            "rate": Figure("{title}", "Offenses per 100,000 people", "rate"),
            "offenses": Figure("{title}", "Offenses known to police", "offenses"),
        },
        "year",
    ),
    "fbi_get_city_crime": Shape(
        "rows",
        ("city", "title"),
        {
            "rate": Figure("Crimes", "Offenses per 100,000 people", "rate"),
            "offenses": Figure("Crimes", "Offenses reported by police", "offenses"),
        },
        "year",
    ),
    "noaa_get_climate": Shape("places.observations", ("name",), NOAA, about="{covers}"),
    "noaa_rank_places": Shape(
        "rows", ("name",), NOAA, about="{covers}", of="places_ranked"
    ),
    "usdm_get_drought": Shape("places.weeks", ("name",), _drought, "map_date"),
    "usdm_rank_places": Shape(
        "rows", ("name",), _drought, "map_date", of="places_ranked"
    ),
    "epa_get_air_quality": Shape("rows", ("place",), AIR, "year"),
    "epa_rank_air_quality": Shape("rows", ("place",), AIR, "year", of="places_ranked"),
}

_VERSIONS = "Its figures are versions of the same number, which a table shows better."
_UNTRIED = "Its charts have not been tried with real figures yet."
# Data tools that are not drawn, and why.
NOT_DRAWN = {
    "fbi_get_reported_crime": (
        "Few agencies have reported some of its months, and a line would show that as a "
        "change in crime. fbi_get_yearly_crime gives a series by year."
    ),
    "census_get_report_table": "Each of its columns has another unit.",
    "census_get_api_data": "It does not say the unit of each variable.",
    "calc_acs_total": "It returns one figure. Write it with its margin of error.",
    "calc_difference_test": "It returns the result of a test, not a series.",
    "bea_get_table": _UNTRIED,
    "bea_get_state_data": _UNTRIED,
    "scorecard_get_colleges": "Its measures have different units and years.",
    "scorecard_compare_state": (
        "One figure does not rank colleges by quality, and a chart would look like it."
    ),
    "dol_get_weekly_claims": (
        "The nation is adjusted for season and the states are not, and the newest weeks "
        "are advance figures. Write them with those words."
    ),
    "whd_get_minimum_wages": (
        "Some states have several rates, by region or employer, and one bar would hide "
        "that."
    ),
    "whd_get_minimum_wage_history": (
        "Some of its rates are ranges, or per day or week, and others are missing."
    ),
    "whd_get_tipped_wages": (
        "The cash wage and the tip credit only make sense together, with their rule."
    ),
    "nces_get_graduation_rates": (
        "Some rates come only as 'at least 90 percent', and a chart would leave them out."
    ),
    "nces_compare_graduation_rates": (
        "Some rates come only as 'at least 90 percent', and a chart would leave them out."
    ),
    "nyfed_get_target_changes": (
        "It lists only the days of a change. nyfed_get_rates with EFFR gives a series."
    ),
    "phillyfed_get_payroll_revisions": _VERSIONS,
    "phillyfed_get_gdp_revisions": _VERSIONS,
    "fec_get_candidate_money": (
        "Part of the money can be in `linked_pacs`, and bars of `candidates` alone would "
        "hide it. Write both."
    ),
    "fec_get_committee_money": (
        "Committees pass money on to each other, so bars side by side would count it "
        "twice. Write the figures."
    ),
    "fema_search_disasters": (
        "It returns a list. fema_get_disaster_totals gives figures by year or state."
    ),
}
