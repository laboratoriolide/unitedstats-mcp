"""Curated map from everyday words to the calls that answer them.

A term matches whole words, singular or plural. tests/test_planner.py checks that
every tool named here exists and that this server can describe every series ID.
"""

import re
from calendar import month_name
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any, NamedTuple

from unitedstats.bjs import constants as bjs
from unitedstats.bls import search
from unitedstats.bls.catalogue import (
    ANNUAL_PAY,
    ESTABLISHMENTS,
    JOBS,
    PAYROLL,
    WEEKLY_WAGE,
)
from unitedstats.bls.constants import V1
from unitedstats.bls.series import BY_ID
from unitedstats.calc.adjust import LATEST, MAX_PERIODS
from unitedstats.cdc import health_measures
from unitedstats.cdc.life import FIRST_NATION, FIRST_STATES, LAST_NATION, LAST_STATES
from unitedstats.census import county_business, questions
from unitedstats.census.acs import MAX_OBSERVATIONS
from unitedstats.census.constants import ACS_FIRST_YEAR, REPORT_YEAR, STATE_FIPS
from unitedstats.census.population import COUNTY_KNOWN_YEAR
from unitedstats.census.population import FIRST_YEAR as POPULATION_FIRST_YEAR
from unitedstats.census.population import KNOWN_YEAR as POPULATION_KNOWN_YEAR
from unitedstats.census.questions import Unit
from unitedstats.census.small_area import FIRST_YEAR as SMALL_AREA_FIRST_YEAR
from unitedstats.census.small_area import KNOWN_YEAR as SMALL_AREA_KNOWN_YEAR
from unitedstats.dhs.constants import DEMONYMS, EDITION
from unitedstats.dhs.flow_tables import PROTECTION_EDITION
from unitedstats.eia.constants import MEASURES, MeasureName
from unitedstats.fbi import constants as fbi
from unitedstats.fdic.constants import FIRST_YEAR as BANKS_FIRST_YEAR
from unitedstats.fec.constants import FIRST_YEAR as CAMPAIGNS_FIRST_YEAR
from unitedstats.fec.constants import NO_TRAINING, Office
from unitedstats.hmda.constants import FIRST_YEAR as HOME_LOANS_FIRST_YEAR
from unitedstats.irs.constants import (
    INCOME_FIRST_YEAR,
    INCOME_KNOWN_YEAR,
    MIGRATION_FIRST_YEAR,
    MIGRATION_KNOWN_YEAR,
    STATES,
)
from unitedstats.nces.constants import NATION, SCALES, Grade, Subject
from unitedstats.nces.graduation_table import Group
from unitedstats.ncua.constants import FIRST_YEAR as CREDIT_UNIONS_FIRST_YEAR
from unitedstats.nyfed import debt_constants
from unitedstats.phillyfed.constants import MAX_MONTHS as MAX_REVISED_MONTHS
from unitedstats.phillyfed.constants import MAX_QUARTERS as MAX_REVISED_QUARTERS
from unitedstats.planner import currencies, wording
from unitedstats.planner.dates import Source, write
from unitedstats.planner.wording import said
from unitedstats.usaspending import places
from unitedstats.usaspending.client import fiscal_year, today
from unitedstats.usaspending.constants import FIRST_YEAR as AWARDS_FIRST_YEAR


class PlanStep(NamedTuple):
    tool: str
    purpose: str
    arguments: dict[str, Any]
    # What the question asks for that this step cannot give. Goes to the guidance.
    note: str = ""


class Topic(NamedTuple):
    label: str
    terms: tuple[str, ...]
    steps: tuple[PlanStep, ...]
    caveats: tuple[str, ...] = ()
    # For steps whose arguments depend on the question. Added after `steps`.
    build: Callable[[str], tuple[PlanStep, ...]] | None = None
    # Takes the place of `steps` and `build` when it gives any: the series of a county.
    by_county: Callable[[str], tuple[PlanStep, ...]] | None = None
    # Finds a question that has none of the terms, and returns the words it went by.
    asks: Callable[[str], str] | None = None
    # A pattern of words that hold a term and mean something else here.
    unless: str = ""
    # Places the caller can add to the steps by hand: "state", "city" or one by name.
    takes: tuple[str, ...] = ()
    # The steps give one total, even if the question names a group or an industry.
    overall: bool = False
    # The key of `core/keys.py` that its tools need. Without it, the plan says so.
    key: str = ""
    # As in Gap, for when there is no key.
    on_fred: bool = False
    # The agency and its page, if its site refuses cloud machines. Web servers leave out
    # its tools, and the plan says so.
    local_only: tuple[str, str] | None = None


class Gap(NamedTuple):
    label: str
    terms: tuple[str, ...]
    agency: str
    url: str
    # As in Topic.
    asks: Callable[[str], str] | None = None
    unless: str = ""
    # FRED has series on it, seen on its site.
    on_fred: bool = False


def _series(purpose: str, *series_ids: str) -> PlanStep:
    return PlanStep("bls_get_series", purpose, {"series_ids": list(series_ids)})


# The first year of each source, and the last one if a plan has to name it.
TRADE = Source("census_get_trade", 1985)
PRODUCT_TRADE = Source("census_get_trade_by_product", 2016, 2025)
DUTIES = Source("census_get_import_duties", 2010)
STATE_CLAIMS = Source("dol_get_weekly_claims", 1986)
IMMIGRATION = Source("dhs_get_immigration", 2015, EDITION)
ENCOUNTERS = Source("dhs_get_border_encounters", 2021)
REFUGEES = Source("dhs_get_refugees_and_asylum", 1980, PROTECTION_EDITION)
ASYLUM = Source("dhs_get_refugees_and_asylum", 1990, PROTECTION_EDITION)
# The last fiscal year has only October and November 2024 (read 2026-12-25).
REMOVALS = Source("dhs_get_removals_and_returns", 1892, 2025)
ACS = Source("census_get_acs", ACS_FIRST_YEAR, REPORT_YEAR)
INCOME_REPORT = Source("census_get_report_table", 1967, REPORT_YEAR)
POPULATION = Source(
    "census_get_population", POPULATION_FIRST_YEAR, POPULATION_KNOWN_YEAR
)
SMALL_AREAS = Source(
    "census_get_small_areas", SMALL_AREA_FIRST_YEAR, SMALL_AREA_KNOWN_YEAR
)
COUNTY_BUSINESS = Source(
    "census_get_county_business", county_business.FIRST_YEAR, county_business.KNOWN_YEAR
)
DISASTERS = Source("The FEMA tools", 1953)
TAX_RETURNS = Source("irs_get_state_income", INCOME_FIRST_YEAR, INCOME_KNOWN_YEAR)
MOVES = Source("The IRS migration tools", MIGRATION_FIRST_YEAR, MIGRATION_KNOWN_YEAR)
CAMPAIGNS = Source("The FEC tools", CAMPAIGNS_FIRST_YEAR - 1)
BANK_FAILURES = Source("fdic_get_failures", BANKS_FIRST_YEAR)
BANKS = Source("fdic_get_industry", BANKS_FIRST_YEAR)
LOCAL_DEPOSITS = Source("fdic_get_local_deposits", 1994)
HOME_LOANS = Source("hmda_get_home_loans", HOME_LOANS_FIRST_YEAR)
CREDIT_UNIONS = Source("ncua_get_credit_union_totals", CREDIT_UNIONS_FIRST_YEAR)
CLIMATE = Source("The NOAA tools", 1895)
DROUGHT = Source("The Drought Monitor tools", 2000)
AIR_QUALITY = Source("The EPA tools", 1980)
BIRTH_RATES = Source("cdc_get_birth_rates", 2019)
BIRTH_COUNTS = Source("cdc_get_birth_death_counts", 2023, 2024)
DEATHS = Source("cdc_get_deaths", 2020)
DEATH_RATES = Source("cdc_get_death_rates", 2019)
STATE_DEATH_RATES = Source("cdc_get_state_death_rates", 2023, 2025)
FARM_FINANCES = Source("ers_get_farm_finances", 1910)
FOOD_SECURITY = Source("ers_get_food_security", 2001, 2024)
LIFE = Source("cdc_get_life_expectancy", FIRST_NATION, LAST_NATION)
STATE_LIFE = Source("cdc_get_state_life_expectancy", FIRST_STATES, LAST_STATES)
STATE_HEALTH = Source(
    "cdc_get_state_health", health_measures.FIRST_YEAR, health_measures.KNOWN_YEAR
)
LEADING_CAUSES = Source("cdc_get_leading_causes", 1999, 2017)
INFANT_RATES = Source("cdc_get_infant_maternal_mortality", 2019)
FOOD_PRICES = Source("ers_get_food_prices", 1974)
SNAP = Source("fna_get_snap", 1989)
SNAP_COSTS = Source("fna_get_snap_costs", 1969)
FEDERAL_MINIMUM = Source("whd_get_minimum_wage_history", 1938)
# Its page ends in 2024 (read 2026-12-25).
STATE_MINIMUMS = Source("whd_get_minimum_wage_history", 1968, 2024)
CRASH_DEATHS = Source("bts_get_transport", 2008)
CRASH_RATE = Source("This rate", 2013)
TRAVEL = Source("bts_get_transport", 2000)
FUEL = Source("bts_get_transport", 1991)
# The newest year of emissions when this was written.
EMISSIONS_KNOWN_YEAR = 2024
TEST_SCORES = Source("nces_get_test_scores", 1990)
# By the year in which the school year ends (read 2026-12-25).
GRADUATION = Source("The graduation rate tools", 2012, 2022)
MEDICARE = Source("cms_get_medicare_enrollment", 2013)
MEDICAID = Source("cms_get_medicaid_enrollment", 2017)
REPORTED_CRIME = Source("fbi_get_reported_crime", fbi.FIRST_YEAR)
YEARLY_CRIME = Source("fbi_get_yearly_crime", fbi.FIRST_ESTIMATE)
CITY_CRIME = Source("fbi_get_city_crime", fbi.FIRST_CITY_YEAR)
CRIME = Source("bjs_get_victimization", bjs.FIRST_EDITION - 4, bjs.NEWEST)
VIOLENCE = Source("bjs_get_violent_crime_trend", bjs.FIRST_TREND_YEAR, bjs.LAST_EARLIER)
HOUSE_PRICES = Source("fhfa_get_house_prices", 1991)
DEBT = Source("treasury_get_debt", 1789)
BUDGET = Source("treasury_get_budget", 2014)
STATEMENTS = Source("treasury_get_budget_breakdown", 2015)
INTEREST_PAID = Source("treasury_get_interest_expense", 2011)
DEBT_RATES = Source("treasury_get_interest_rates", 2001)
FED = Source("The New York Fed tools", 2000)
HOUSEHOLD_DEBT = Source("The report on household debt", debt_constants.FIRST_YEAR)
MARKET_RATES = Source("frb_get_series", 1919)
EXCHANGE_RATES = Source("The exchange rates", 1971)
DOLLAR_INDEX = Source("The dollar index", 2006)
WEALTH = Source("frb_get_wealth_distribution", 1989)
POVERTY_REPORT = Source("The poverty report", 1959, REPORT_YEAR)
SUPPLEMENTAL_REPORT = Source("The supplemental measure", 2009, REPORT_YEAR)
INSURANCE_REPORT = Source("The health insurance report", 2013, REPORT_YEAR)
PER_PERSON = Source("calc_per_person", POPULATION_FIRST_YEAR)
HOURLY_EARNINGS = Source("The series of hourly earnings", 2006)
# Tools that take the years the same way in every topic: see `steps_for`.
SERIES_TOOLS = {
    "bls_get_series": Source("bls_get_series", 1913),
    "frb_get_series": Source("frb_get_series", 1919),
    "census_get_indicators": Source("census_get_indicators", 1956),
}
# The newest year of state unemployment when this was written.
LOCAL_KNOWN_YEAR = 2026


def _calendar(question: str) -> tuple[PlanStep, ...]:
    return (
        PlanStep(
            "us_get_release_calendar",
            "The dates of the next releases. Shorten the query to the topic, or leave "
            "it out to list them all",
            {"query": " ".join(question.split())[:300]},
        ),
    )


def _place_profile(question: str) -> tuple[PlanStep, ...]:
    _, place = wording.about_a_place(question.lower())
    return (
        PlanStep(
            "us_get_place_profile",
            "The key figures of the place beside those of the nation, from several "
            "agencies",
            {"place": place},
        ),
    )


def _country_profile(question: str) -> tuple[PlanStep, ...]:
    _, country = wording.about_a_country(question.lower())
    return (
        PlanStep(
            "us_get_country_profile",
            "Trade in goods, duties on imports and the people from the country who "
            "live in the United States",
            {"country": country},
        ),
    )


def _products(question: str) -> tuple[PlanStep, ...]:
    """What is bought from each country named, or sold to it."""
    sells = re.search(
        r"\bexports? to\b|\b(?:us|u\.s\.|states|we|american) (?:exports?|sells?)\b"
        r"|\b(?:exports?|sells?|sold)\b.*\bto\b",
        question.lower(),
    )
    flow = "exports" if sells else "imports"
    years, note = PRODUCT_TRADE.one_year(question)
    when = {"year": years["years"][0]} if years else {}
    return tuple(
        PlanStep(
            "census_get_trade_by_product",
            f"The largest {flow} by product",
            {"partner": country, "flow": flow} | when,
            note,
        )
        for country in questions.countries(question)[:3]
    )


def _import_duties(question: str) -> tuple[PlanStep, ...]:
    years, note = DUTIES.one_year(question)
    when = {"year": years["years"][0]} if years else {}
    return (
        PlanStep(
            "census_get_import_duties",
            "The duty calculated on the imports of each country and its average rate, "
            "beside that of all countries",
            {"partners": [*questions.countries(question), "World"]} | when,
            note,
        ),
    )


def _documentation(question: str) -> tuple[PlanStep, ...]:
    return (
        PlanStep(
            "us_search_docs",
            "The agency's own definition or method. Shorten the query to the concept",
            {"query": " ".join(question.split())[:300]},
        ),
    )


def _within_a_year(question: str) -> bool:
    """Whether it names a month, a quarter or a day."""
    asked = questions.dates(question)
    return asked is not None and asked.unit != "year"


LEADING_PARTNER = re.compile(
    r"\b(?:who|whom|(?:which|what) (?:countr|nation|partner)\w*)\b"
    r"|\b(?:\w+est|top|main|most important) (?:\w+ )?(?:partner|countr|customer|supplier)"
)


def _trade(question: str) -> tuple[PlanStep, ...]:
    when, note = TRADE.span(question)
    partners = questions.partners(question)
    # "Who do we have the biggest gap with?" needs them all.
    if partners == ["World"] and LEADING_PARTNER.search(question.lower()):
        partners = ["all countries"]
    arguments = {"partners": partners} | when
    if when and _within_a_year(question):
        arguments["frequency"] = "monthly"
    return (PlanStep("census_get_trade", "Goods trade by partner", arguments, note),)


def _countries(question: str) -> list[str] | None:
    for people, country in DEMONYMS.items():
        question = re.sub(rf"\b{people}s?\b", country, question, flags=re.IGNORECASE)
    return questions.countries(question) or None


def _immigration(question: str) -> tuple[PlanStep, ...]:
    chosen = _countries(question)
    # The total too: "how many green cards, and how many to people from Mexico?"
    where: dict[str, Any] = {"countries": ["Total", *chosen]} if chosen else {}
    when, note = IMMIGRATION.span(questions.in_fiscal_years(question))
    cards = PlanStep(
        "dhs_get_immigration",
        "New green cards by country of birth",
        {"measure": "permanent_residents"} | where | when,
        note,
    )
    citizens = PlanStep(
        "dhs_get_immigration",
        "New citizens by country of birth",
        {"measure": "naturalizations"} | where | when,
        note,
    )
    classes = PlanStep(
        "dhs_get_green_card_classes",
        "Only if the question asks how they got the green card",
        {"countries": chosen} if chosen else {},
    )
    text = question.lower()
    if (
        re.search(rf"citizen|naturaliz|{wording.NEW_CITIZENS}", text)
        and "green card" not in text
    ):
        return (citizens,)
    return (cards, citizens, classes)


def _encounters(question: str) -> tuple[PlanStep, ...]:
    # On this topic Mexico is usually the border, not the citizenship.
    question = re.sub(
        r"\b(us|u\.s\.)?[- ]?mexic(o|an) border",
        "southwest border",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\bcanad(a|ian) border", "northern border", question, flags=re.IGNORECASE
    )
    text = question.lower()
    chosen = _countries(question)
    arguments: dict[str, Any] = {"citizenships": chosen} if chosen else {}
    if re.search(r"south(west|ern)? (land )?border", text):
        arguments["border"] = "southwest"
    elif re.search(r"north(ern)? (land )?border", text):
        arguments["border"] = "northern"
    monthly = _within_a_year(question)
    question = questions.in_fiscal_years(question)
    when, note = ENCOUNTERS.span(question, fiscal_year(today()))
    if when:
        arguments["start_fiscal_year"] = when["start_year"]
    if not (when and monthly):
        purpose = "By fiscal year"
        return (PlanStep("dhs_get_border_encounters", purpose, arguments, note),)
    # Every month of the ten main citizenships is too long an answer.
    arguments = {"citizenships": ["Total"]} | arguments | {"frequency": "month"}
    purpose = "By month, from the first month of that fiscal year"
    return (PlanStep("dhs_get_border_encounters", purpose, arguments, note),)


def _protection(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    chosen = _countries(question)
    where: dict[str, Any] = {"nationalities": ["Total", *chosen]} if chosen else {}
    fiscal = questions.in_fiscal_years(question)
    steps = []
    for kind, source, purpose in (
        ("refugees", REFUGEES, "People who arrived as refugees"),
        ("asylum", ASYLUM, "People granted asylum, affirmatively and defensively"),
    ):
        if not re.search(r"refugee|resettle" if kind == "refugees" else "asyl", text):
            continue
        # Nationalities start later than the totals.
        when, note = (source._replace(first=2015) if chosen else source).span(fiscal)
        arguments = {"kind": kind} | where | when
        steps.append(PlanStep("dhs_get_refugees_and_asylum", purpose, arguments, note))
    return tuple(steps)


def _removals(question: str) -> tuple[PlanStep, ...]:
    chosen = _countries(question)
    arguments: dict[str, Any] = {}
    if chosen:
        arguments["nationalities"] = ["Total", *chosen]
    monthly = _within_a_year(question)
    first = 2010 if monthly else 2014 if chosen else REMOVALS.first
    source = REMOVALS._replace(first=first)
    when, note = source.span(questions.in_fiscal_years(question))
    if when and monthly:
        # Every month of the ten largest nationalities is a long answer.
        arguments = {"nationalities": ["Total"]} | arguments | {"frequency": "month"}
    elif when and when["start_year"] == REMOVALS.known:
        # With the last whole year beside it, two months are not taken for a year.
        when["start_year"] -= 1
    purpose = "Removals, returns and expulsions, each with its definition"
    return (PlanStep("dhs_get_removals_and_returns", purpose, arguments | when, note),)


# How many places a group can hold: the counties are those of Texas.
LISTED = {"all states": 52, "all counties": 254}


def _acs(purpose: str, variables: list[str], question: str) -> PlanStep:
    places = questions.survey_places(question)
    when, note = ACS.years(question)
    if questions.cities(question):
        note += (
            " The ACS has a city only if 65,000 people or more live there. If "
            "census_get_acs does not find it, look at the names it suggests: Census "
            "may call it a town. Do not give the state's figure instead."
        )
    arguments: dict[str, Any] = {
        "variables": variables,
        "geographies": places or ["United States"],
    }
    # The 1-year files leave out counties under 65,000 people, and the 5-year ones cities.
    local = re.search(r"\b(?:County|Parish|counties)\b", " ".join(places))
    if local and not questions.cities(question):
        arguments["dataset"] = "5-year"
    figures = sum(LISTED.get(" ".join(place.split()[:2]), 1) for place in places)
    figures *= len(variables) * len(when.get("years", [""]))
    if figures > MAX_OBSERVATIONS:
        note += (
            f" census_get_acs gives up to {MAX_OBSERVATIONS} figures per call. If it "
            "refuses, ask for one or two variables, or one year, at a time."
        )
    return PlanStep("census_get_acs", purpose, arguments | when, note.strip())


def _acs_search(words: str, question: str) -> PlanStep:
    """For a figure whose ACS line this map does not hold."""
    figure = _acs("", [], question)
    then = {k: v for k, v in figure.arguments.items() if k != "variables"}
    year = {"year": then["years"][-1]} if "years" in then else {}
    return PlanStep(
        "census_search_acs",
        "Finds the line of the ACS that has it. Then call census_get_acs with that "
        f"line in `variables` and {then}. For a percent, get the line of the total "
        "too, and say that you computed it",
        {"query": words, **year},
        figure.note,
    )


def _acs_facts(question: str) -> tuple[PlanStep, ...]:
    return (_acs_search(wording.acs_words(question.lower()), question),)


# Words that ask whether two figures differ, and not only for the two.
COMPARES = re.compile(
    r"\b(?:higher|lower|more|less|fewer|better|worse|poorer|differ\w*|chang\w*|ris\w+|rose"
    r"|fall\w*|fell|drop\w*|declin\w*|gr[eo]w\w*|increas\w*|decreas\w*)\b"
)


def _acs_counts(
    purpose: str, lines: list[str], everyone: str, question: str
) -> PlanStep:
    """The counts behind a rate, and how to get it with its margin of error."""
    survey = _acs(purpose, [everyone, *lines], question)
    share = {"variables": lines, "of_variables": [everyone]}
    share |= {k: v for k, v in survey.arguments.items() if k == "dataset"}
    how = f"For a rate and its margin of error, call calc_acs_total with {share}"
    return survey._replace(purpose=f"{purpose}. {how}, one place and one `year`")


def _with_test(survey: PlanStep, question: str) -> tuple[PlanStep, ...]:
    """The counts of a rate, and a test if the question compares two places or years."""
    several = any(
        len(survey.arguments.get(name, [])) > 1 for name in ("geographies", "years")
    )
    if not several or not COMPARES.search(question.lower()):
        return (survey,)
    test = PlanStep(
        "calc_difference_test",
        "Whether two rates really differ. Fill its arguments (first_estimate, "
        "first_margin_of_error, second_estimate and second_margin_of_error) with the "
        "rates and margins from the step before",
        {},
    )
    return (survey, test)


def _acs_share(
    purpose: str, lines: list[str], everyone: str, question: str
) -> tuple[PlanStep, ...]:
    """The share of `lines` in `everyone`, in one call if it is for one place."""
    survey = _acs_counts(purpose, lines, everyone, question)
    places, years = survey.arguments["geographies"], survey.arguments.get("years", [])
    if len(places) > 1 or len(years) > 1 or places[0].startswith("all "):
        return _with_test(survey, question)
    arguments = {**survey.arguments, "variables": lines, "of_variables": [everyone]}
    if years:
        arguments["year"] = arguments.pop("years")[0]
    return (PlanStep("calc_acs_total", purpose, arguments, survey.note),)


# "The lowest poverty rate" and "the poorest county" are at opposite ends.
LOW = re.compile(r"\b(?:lowest|least|smallest|fewest)\b")
POOR = re.compile(r"\b(?:poor|poorest)\b")
RICH = re.compile(r"\b(?:rich|richest|wealthiest)\b")
ADJUSTED = re.compile(r"\bage[- ]adjusted\b|\badjusted for age\b")
SUPERLATIVE = re.compile(
    r"\b(?:(?:high|low|poor|rich|wealthi|larg|bigg|small|few)est|most|least)\b"
)


def _small_areas(measure: str, question: str) -> tuple[PlanStep, ...]:
    """SAIPE, for counties in any year and for states before the ACS starts here."""
    text = question.lower()
    income = measure == "median_household_income"
    counties, states = questions.counties(question), questions.states_alone(question)
    purpose = (
        "SAIPE, the estimate Census recommends for counties, from a model. Name it: it "
        f"is not the {'ACS median' if income else 'official rate nor the ACS rate'}"
    )
    if counties:
        when, note = SMALL_AREAS.years(question)
        places = {"geographies": [*counties, *states], "measures": [measure]}
        return (PlanStep("census_get_small_areas", purpose, places | when, note),)
    if questions.cities(question):
        return ()
    if questions.names_level(question, "county"):
        groups = [f"all counties in {state}" for state in states]
        when, note = SMALL_AREAS.one_year(question)
        arguments: dict[str, Any] = {"geographies": groups or ["all counties"]}
        leads = questions.asks_which(question, "county") or SUPERLATIVE.search(text)
        if len(groups) == 1 and not leads:
            arguments["measures"] = [measure]
        else:
            arguments["rank_by"] = measure
            if LOW.search(text) or (POOR if income else RICH).search(text):
                arguments["lowest"] = True
            if not leads:
                note += (
                    " There are over 3,000 counties, so the step lists the first ten. "
                    "For all of them, ask for one state at a time."
                )
        step = PlanStep("census_get_small_areas", purpose, arguments | when)
        return (step._replace(note=note.strip()),)
    asked = questions.period(question)
    each = questions.asks_which(question, "state") or questions.asks_each_state(
        question
    )
    if not asked or not (states or each):
        return ()
    when, note = SMALL_AREAS.years(question)
    if not when or when["years"][0] >= ACS_FIRST_YEAR:
        return ()
    return (
        PlanStep(
            "census_get_small_areas",
            "SAIPE, from a model, for the years before the ACS starts here. Name it, "
            "and do not join its figures with those of the ACS in one series",
            {"geographies": ["all states"] if each else states, "measures": [measure]}
            | when,
            note,
        ),
    )


def _with_small_areas(
    small: tuple[PlanStep, ...], survey: tuple[PlanStep, ...]
) -> tuple[PlanStep, ...]:
    """Both sources, with the one that answers best first."""
    if not small:
        return survey
    places = small[0].arguments["geographies"]
    years = small[0].arguments.get("years")
    if places[0].startswith("all counties") or years and years[-1] < ACS_FIRST_YEAR:
        # The ACS has one state's counties at a time, and nothing for those years.
        return small
    several = len(places) > 1 and not (years and years[0] < ACS_FIRST_YEAR)
    # Only the ACS has a way to test one county against another.
    return (*survey, *small) if several else (*small, *survey)


def _household_income(question: str) -> tuple[PlanStep, ...]:
    if re.search(r"\b(gini|inequality)\b", question.lower()):
        purpose = "The Gini index, income shares and percentiles since 1967"
        return (PlanStep("census_get_report_table", purpose, {"table": 6}),)
    survey = _acs(
        "The median from the American Community Survey (ACS), with its margin of error",
        ["B19013_001"],
        question,
    )
    small = _small_areas("median_household_income", question)
    if small or survey.arguments["geographies"] != ["United States"]:
        return _with_small_areas(small, (survey,))
    # Table 1 holds the last two years, table 2 every year since 1967.
    report = PlanStep(
        "census_get_report_table",
        "The headline median, from the yearly income report",
        {"table": 2, "row_contains": "ALL RACES"}
        if _before_report(question)
        else {"table": 1, "row_contains": "All households"},
        INCOME_REPORT.years(question)[1],
    )
    return (report, survey)


def _before_report(question: str) -> bool:
    """Whether a year asked for is older than the two in the main report tables."""
    asked = questions.period(question)
    return asked is not None and (asked.first is None or asked.first < REPORT_YEAR - 1)


def _report_step(
    source: Source,
    purpose: str,
    table: int,
    question: str,
    rows: str | None = None,
    report: str = "poverty",
) -> PlanStep:
    arguments: dict[str, Any] = {"report": report, "table": table}
    if rows:
        arguments["row_contains"] = rows
    note = source.years(question)[1]
    if not note and questions.period(question):
        note = "The report tables hold several years: give those of the question."
    return PlanStep("census_get_report_table", purpose, arguments, note)


def _poverty(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    supplemental = bool(re.search(r"\b(supplemental|spm)\b", text))
    children = bool(re.search(r"\bchild(ren)?\b", text))
    # "Below the poverty line" asks about the people, not for the line.
    line = (
        r"(?<!below the )(?<!under the )(?<!below )(?<!under )\bpoverty (?:line|level)"
    )
    if re.search(rf"\bthresholds?\b|{line}s?\b", text):
        purpose = "Supplemental thresholds" if supplemental else "The poverty line"
        lines = POVERTY_REPORT._replace(first=REPORT_YEAR - 1)
        table = 11 if supplemental else 10
        return (_report_step(lines, f"{purpose}, in dollars", table, question),)
    number = re.search(r"\b(?:how many|number of|most people|fewest people)\b", text)
    measure = (
        ("children_in_poverty" if number else "child_poverty_rate")
        if children
        else ("people_in_poverty" if number else "poverty_rate")
    )
    small = () if supplemental else _small_areas(measure, question)
    states = questions.states_alone(question)
    if children and states and not small and not supplemental:
        # The ACS lines of this map are for all ages.
        when, note = SMALL_AREAS.years(question)
        purpose = "SAIPE, the model estimate of Census for children under 18. Name it"
        where = {"geographies": states, "measures": [measure]}
        return (PlanStep("census_get_small_areas", purpose, where | when, note),)
    places = questions.survey_places(question)
    if small and not places:
        return small
    if places:
        rates = _acs_share(
            "ACS: people in poverty (B17001_002) among those whose poverty status is "
            "known (B17001_001)",
            ["B17001_002"],
            "B17001_001",
            question,
        )
        if children:
            note = (
                "The ACS lines planned for poverty are for all ages. For children, find "
                "their lines with census_search_acs, or say that the rate is for everyone."
            )
            rates = (
                rates[0]._replace(note=f"{rates[0].note} {note}".strip()),
                *rates[1:],
            )
        average = _report_step(
            SUPPLEMENTAL_REPORT._replace(first=REPORT_YEAR - 2),
            "Official+ and supplemental rates of the states, as a 3-year average",
            17,
            question,
            places[0] if len(places) == 1 and places != ["all states"] else None,
        )
        # That table has no Puerto Rico.
        if not {*places} <= {*STATE_FIPS, "all states"} - {"Puerto Rico"}:
            return _with_small_areas(small, rates)
        if supplemental:
            return (average, *rates)
        # An average of three years does not answer for one, nor compare states.
        one = len(places) == 1 and not questions.period(question)
        return (*rates, average) if one else _with_small_areas(small, rates)
    history = _before_report(question)
    age = "Under 18" if children else None
    official = _report_step(
        POVERTY_REPORT,
        "The official poverty rate, since 1959"
        if history
        else "The official poverty rate and the number of people in poverty",
        3 if history else 1,
        question,
        "ALL RACES" if history else age or "Total",
    )
    other = _report_step(
        SUPPLEMENTAL_REPORT,
        "The Supplemental Poverty Measure (SPM), "
        + ("since 2009" if history else "which is not the official rate"),
        8 if history else 4,
        question,
        "ALL RACES" if history else age or "All people",
    )
    if history and children:
        note = (
            "The tables planned for the history of poverty are for all ages. Table 1 has "
            "children, for the last two years. Do not give one as the other."
        )
        official = official._replace(note=f"{official.note} {note}")
    if supplemental:
        return (other, official)
    asked = questions.period(question)
    too_old = asked and asked.last and asked.last < SUPPLEMENTAL_REPORT.first
    return (official,) if too_old else (official, other._replace(note=""))


def _health_insurance(question: str) -> tuple[PlanStep, ...]:
    if questions.survey_places(question):
        return _acs_share(
            "ACS: people without insurance under 19, 19 to 34, 35 to 64, and 65 and "
            "over, among everyone (B27010_001)",
            ["B27010_017", "B27010_033", "B27010_050", "B27010_066"],
            "B27010_001",
            question,
        )
    rates = _report_step(
        INSURANCE_REPORT,
        "The uninsured rate since 2013, by age",
        6,
        question,
        report="health_insurance",
    )
    counts = _report_step(
        INSURANCE_REPORT,
        "People with each type of coverage and without any, in the last two years",
        1,
        question,
        report="health_insurance",
    )
    return (rates,) if _before_report(question) else (rates, counts)


def _population(question: str) -> tuple[PlanStep, ...]:
    origins = questions.origins(question)
    if origins:
        return (_acs("People of that Hispanic origin", origins, question),)
    text = question.lower()
    abroad = said(rf"{wording.BORN_ABROAD}|\bimmigrants?\b")(text)
    if abroad and not said(wording.CROSSED_THE_BORDER)(text):
        country = questions.countries(question)[:1]
        return (_acs_search(" ".join(["foreign born", *country]), question),)
    named = questions.counties(question)
    if questions.cities(question) and not named:
        # census_get_population has no cities.
        return (_acs("Total population, a survey estimate", ["B01003_001"], question),)
    places = named or questions.states(question)
    everyone = "all states" if questions.asks_each_state(question) else "United States"
    arguments: dict[str, Any] = {"geographies": places or [everyone]}
    ranking = None if named else questions.ranking(question)
    if ranking:
        by_county = re.search(r"\bcount(y|ies)\b", question.lower())
        group = "all counties" if by_county else "all states"
        arguments = {
            "geographies": [f"{group} in {state}" for state in places]
            if by_county and places
            else [group],
            **ranking,
        }
    counties = named or (ranking and re.search(r"\bcount(y|ies)\b", text))
    source = POPULATION._replace(known=COUNTY_KNOWN_YEAR) if counties else POPULATION
    if ranking and ranking["rank_by"] != "population":
        # The changes of the first year cover three months only, and are not ranked.
        source = source._replace(first=POPULATION_FIRST_YEAR + 1)
    when, note = source.one_year(question) if ranking else source.years(question)
    total = PlanStep(
        "census_get_population",
        "Population each July 1, with births, deaths and migration. Net international "
        "migration is those who came to the country minus those who left",
        arguments | when,
        note,
    )
    origin = re.search(r"\b(\w+) (?:ancestry|descent|origins?)\b", text)
    if origin:
        return (_acs_search(f"{origin[1]} ancestry", question), total)
    return (total,)


def _indicators(purpose: str, *names: str) -> PlanStep:
    return PlanStep("census_get_indicators", purpose, {"indicators": list(names)})


def _business_applications(question: str) -> tuple[PlanStep, ...]:
    codes = {name: code for code, name in questions.CODES.items()} | {
        "District of Columbia": "DC"
    }
    states = [codes[name] for name in questions.states_alone(question)]
    kinds = ("BA_BA", "BA_HBA", "BF_SBF4Q")
    names = [f"BFS/TOTAL/{kind}/{place}/SA" for place in states for kind in kinds[:2]]
    step = _indicators(
        "Applications for a business tax number (EIN) in the month, adjusted for season: "
        "all of them, those likely to lead to a business with employees"
        + (
            ""
            if states
            else ", and the businesses that paid wages within four quarters. TX in place "
            "of US gives Texas, and NAICS72 in place of TOTAL gives restaurants and "
            "hotels, for the nation only. census_search_indicators finds the other sectors"
        ),
        *(names or [f"BFS/TOTAL/{kind}/US/SA" for kind in kinds]),
    )
    if questions.asks_which(question, "state"):
        step = step._replace(
            note="census_get_indicators does not rank the states by business "
            "applications. It takes up to 25 indicators in one call, one per state, and "
            "a ranking needs all of them: ask for one year at a time."
        )
    return (step,)


def _homeownership(question: str) -> tuple[PlanStep, ...]:
    owners = _acs_counts(
        "Households, and those that own their home, in the American Community Survey "
        "(ACS)",
        ["B25003_002"],
        "B25003_001",
        question,
    )
    if questions.survey_places(question):
        return _with_test(owners, question)
    rates = _indicators(
        "The homeownership rate, not adjusted (the headline) and adjusted for season, "
        "and the rental and homeowner vacancy rates. NE, MW, SO or WE in place of US "
        "gives a region of the ones that are not adjusted",
        "HV/RATE/HOR/US/NSA",
        "HV/RATE/SAHOR/US/SA",
        "HV/RATE/RVR/US/NSA",
        "HV/RATE/HVR/US/NSA",
    )
    # The official figure is a rate only.
    counts = re.search(r"\bhow many\b", question.lower())
    return (rates, owners) if counts else (rates,)


# Words of a question -> the names FEMA gives those incidents.
def _dated_first(question: str, steps: list[PlanStep]) -> tuple[PlanStep, ...]:
    """The steps that hold the years asked for, before those of a source without them."""
    asked = questions.period(question) is not None
    return tuple(sorted(steps, key=lambda s: asked and "start" not in s.arguments))


# How a question names a birth rate, and CDC's name for it.
BIRTH_TOPICS = (
    (r"\bteen", "Teen Birth Rates"),
    (r"\b(?:preterm|premature)", "Preterm Birth Rates"),
    (r"\b(?:ca?esarean|c-section)", "Cesarean Delivery Rates"),
    (r"\blow birth ?weight", "Low Birthweight Rates"),
    (r"\b(?:older|age of) mothers?\b", "Age-specific Birth Rates"),
)


def _births(question: str) -> tuple[PlanStep, ...]:
    states = questions.states(question)
    where = {"states": states} if states else {}
    when, note = BIRTH_COUNTS.dates(question, "month")
    counts = PlanStep(
        "cdc_get_birth_death_counts",
        "Number of births by month. `states` takes full state names",
        {"measure": "births"} | where | when,
        note,
    )
    when, note = BIRTH_RATES.dates(question, "month")
    text = question.lower()
    topics = [name for words, name in BIRTH_TOPICS if re.search(words, text)]
    rates = PlanStep(
        "cdc_get_birth_rates",
        f"{', '.join(topics)} by month, for the nation"
        if topics
        else "The general fertility rate by month, for the nation. `topics` has rates "
        "by age of mother, preterm births and others",
        ({"topics": topics} if topics else {}) | when,
        note,
    )
    # Only the counts have states.
    return (counts, rates) if states else _dated_first(question, [rates, counts])


# How a question names a cause, CDC's name for it, and its name in the yearly tables,
# which hold ten causes only.
CAUSES = (
    (r"overdos\w*|opioids?|fentanyl", "Drug overdose", None),
    (r"heart (?:disease|attack)s?", "Heart disease", "Heart disease"),
    (r"cancers?", "Cancer", "Cancer"),
    (r"covid(?:-19)?|coronavirus", "COVID-19", None),
    (r"suicides?", "Suicide", "Suicide"),
    (r"homicides?|murder(?:s|ed)?", "Homicide", None),
    (r"guns?|firearms?|shootings?", "Firearm-related injury", None),
    (r"strokes?", "Stroke", "Stroke"),
    (r"diabetes", "Diabetes", "Diabetes"),
    (r"alzheimer\w*", "Alzheimer disease", "Alzheimer's disease"),
    (r"flu|influenza|pneumonia", "Influenza and pneumonia", "Influenza and pneumonia"),
    (r"kidney disease", "Kidney disease", "Kidney disease"),
    (r"accidents?|accidental", "Unintentional injuries", "Unintentional injuries"),
    (r"parkinson\w*", "Parkinson disease", None),
    (r"hiv", "HIV disease", None),
)


def _deaths(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    found = [row for row in CAUSES if re.search(rf"\b(?:{row[0]})\b", text)]
    causes = {"causes": [cause for _, cause, _ in found]} if found else {}
    states = questions.states_alone(question)
    where = {"states": states} if states else {}
    city = [c for c in questions.cities(question) if c.acs_names == questions.NEW_YORK]
    places = states + (["New York City"] if city else [])

    unit: Unit = "month" if _within_a_year(question) else "year"
    when, note = DEATHS.dates(question, unit)
    # cdc_get_deaths has columns for these, besides all causes together.
    counted = {"COVID-19", "Influenza and pneumonia"}
    others = [cause for _, cause, _ in found if cause not in counted]
    if others:
        note += (
            f" cdc_get_deaths has no count for {', '.join(others)}. After 2017 this "
            "server has the rate of a cause and not its number of deaths: say so."
        )
    counts = PlanStep(
        "cdc_get_deaths",
        "Number of deaths, all causes, COVID-19 and influenza. `states` takes full state names or New York "
        "City, and `frequency` can be 'month' or 'year'",
        ({"states": places} if places else {})
        | ({"frequency": unit} | when if when else {}),
        note.strip(),
    )
    when, note = DEATH_RATES.dates(question, "month")
    nation = PlanStep(
        "cdc_get_death_rates",
        "National death rates by month. Name the causes in `causes`",
        causes | when,
        note,
    )
    when, note = STATE_DEATH_RATES.dates(question, "quarter")
    by_state = PlanStep(
        "cdc_get_state_death_rates",
        "Death rates by state, each for the 12 months that end with the quarter: Q4 is "
        "the calendar year. Name the causes in `causes`",
        where | causes | when,
        note,
    )
    when, note = LEADING_CAUSES.dates(question, "year")
    final = [name for _, _, name in found if name]
    leading = PlanStep(
        "cdc_get_leading_causes",
        "Final deaths for the ten leading causes, 1999 to 2017",
        where | ({"causes": final} if final else {}) | when,
        note,
    )
    # A place's own figures leave no use for the nation's.
    rates = [by_state] if states else [nation, by_state]
    steps = [*rates, counts] if others else [counts, *rates]
    if (when or not questions.period(question)) and (final or not found):
        steps.append(leading)
    return _dated_first(question, steps)


INCIDENT_TYPES = {
    "hurricane": ["Hurricane", "Tropical Storm"],
    "tropical storm": ["Hurricane", "Tropical Storm"],
    "wildfire": ["Fire"],
    "tornado": ["Tornado"],
    "flood": ["Flood"],
    "earthquake": ["Earthquake"],
    "covid": ["Biological"],
    "pandemic": ["Biological"],
}


def _disasters(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    arguments: dict[str, Any] = {}
    states = questions.states(question)
    if states:
        arguments["states"] = states
    when, note = DISASTERS.span(question)
    arguments |= when
    kinds = [k for word, names in INCIDENT_TYPES.items() if word in text for k in names]
    if kinds:
        arguments["incident_types"] = list(dict.fromkeys(kinds))
    ranking = questions.asks_which(question, "state")
    return (
        PlanStep(
            "fema_get_disaster_totals",
            "Disasters declared and FEMA's aid for them",
            arguments | {"group_by": ["state"] if ranking and not states else ["year"]},
            note,
        ),
        PlanStep(
            "fema_search_disasters",
            "The disasters with the most aid. For a named storm, put its name in "
            "`query` and drop incident_types",
            arguments | {"order_by": "largest"},
        ),
    )


def _tax_returns(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    named = [s for s in questions.states(question) if s in STATES.values()]
    when, note = TAX_RETURNS.years(question)
    purpose = "Returns, adjusted gross income and income tax, by tax year"
    if not named and questions.asks_which(question, "state"):
        one, note = TAX_RETURNS.one_year(question)
        arguments = {"states": ["all states"], "rank_by": "average", **one}
        return tuple(
            PlanStep(
                "irs_get_state_income",
                f"The states by average {what}. `rank_by` amount or percent_of_agi "
                "orders them otherwise",
                {**arguments, "items": [item]},
                note,
            )
            for item, what in (("agi", "income"), ("income_tax", "income tax"))
        )
    steps = [
        PlanStep(
            "irs_get_state_income", purpose, {"states": named or ["US"], **when}, note
        )
    ]
    if re.search(r"\b(millionaires?|rich\w*|wealthy|high.(earner|income)s?)\b", text):
        steps.append(
            PlanStep(
                "irs_get_state_income",
                "The same by size of income, up to $1,000,000 or more",
                {"states": named or ["US"], "by_income_class": True, **when},
            )
        )
    return tuple(steps)


def _moves(question: str) -> tuple[PlanStep, ...]:
    named = [s for s in questions.states(question) if s in STATES.values()]
    text = question.lower()
    asked = questions.period(question)
    if asked and not asked.listed and asked.first and asked.last == asked.first + 1:
        # "Between 2021 and 2022" is one IRS period, known by its second year.
        question = str(asked.last)
    when, note = MOVES.years(question)
    one, one_note = MOVES.one_year(question)
    if not named:
        return tuple(
            PlanStep(
                "irs_get_state_migration",
                f"The states that {what} the most taxpayers, net",
                {"rank_by": "net_people", **extra, **one},
                one_note,
            )
            for what, extra in (("gained", {}), ("lost", {"lowest": True}))
        )
    totals = PlanStep(
        "irs_get_state_migration",
        "Taxpayers and income that arrived, left and the net",
        {"states": named, **when},
        note,
    )
    if len(named) > 1:
        between = PlanStep(
            "irs_get_migration_flows",
            f"Moves between {named[0]} and the others",
            {"state": named[0], "other_states": named[1:], **when},
        )
        return (between, totals)
    if "how many" in text and not re.search(r"\b(?:where|which|what)\b", text):
        return (totals,)
    return (
        totals,
        PlanStep(
            "irs_get_migration_flows",
            "Where those who arrived came from",
            {"state": named[0], "rank_by": "people_in", **one},
            one_note,
        ),
        PlanStep(
            "irs_get_migration_flows",
            "Where those who left went",
            {"state": named[0], "rank_by": "people_out", **one},
            one_note,
        ),
    )


def _in_state(question: str) -> dict[str, Any]:
    """The state, if the question names one and only one."""
    states = questions.states(question)
    return {"state": states[0]} if len(states) == 1 else {}


def _bank_failures(question: str) -> tuple[PlanStep, ...]:
    when, note = BANK_FAILURES.span(question)
    arguments = _in_state(question) | when
    purpose = "Failures by year, and each bank"
    return (PlanStep("fdic_get_failures", purpose, arguments, note),)


def _banks(question: str) -> tuple[PlanStep, ...]:
    if named := re.search(wording.NAMED_BANK, question, re.IGNORECASE):
        return (
            PlanStep(
                "fdic_search_banks",
                "The bank, with its assets and deposits. For other dates or its "
                "profits, pass its number to fdic_get_bank_financials",
                {"name": named[0]},
            ),
        )
    state = _in_state(question)
    quarterly = _within_a_year(question)
    when, note = BANKS.dates(question, "quarter" if quarterly else "year")
    return (
        PlanStep(
            "fdic_get_industry",
            "How many banks there are, with their assets, deposits and profits. "
            "`frequency` year goes back to 1934, for commercial banks",
            state | ({} if quarterly or not when else {"frequency": "year"}) | when,
            note,
        ),
        PlanStep(
            "fdic_search_banks",
            "The largest banks today. For one bank, add its `name`, then pass its "
            "number to fdic_get_bank_financials",
            state,
        ),
    )


def _bank_deposits(question: str) -> tuple[PlanStep, ...]:
    counties = [name.partition(", ") for name in questions.counties(question)]
    spots = [{"state": state, "county": name} for name, _, state in counties if state]
    spots += [{"state": state} for state in questions.states_alone(question)]
    # A city says at least which state to look in.
    spots = spots or [{"state": state} for state in questions.states(question)]
    if not spots:
        when, note = BANKS.dates(question, "year")
        purpose = "Deposits and branches of all commercial banks, by year"
        arguments = {"frequency": "year"} | when
        return (PlanStep("fdic_get_industry", purpose, arguments, note),)
    one, note = LOCAL_DEPOSITS.one_year(question)
    year = {"year": one["years"][0]} if one else {}
    return tuple(
        PlanStep(
            "fdic_get_local_deposits",
            "Deposits, branches and market shares. Add `county` for one county",
            spot | year,
            note,
        )
        for spot in spots
    )


# How a question names what hmda_get_home_loans can split the loans by.
LOAN_GROUPS = {
    "race": r"\b(?:race|racial\w*|races|black|african.americans?|asians?|white|minorit\w+"
    r"|native americans?|people of color)\b",
    "ethnicity": r"\b(?:hispanics?|latin[oax]s?|ethnic\w*)\b",
    "sex": r"\b(?:wom[ae]n|m[ae]n|sex|gender)\b",
    "loan_type": r"\b(?:fha|va (?:home )?(?:loans?|mortgages?)|veterans?|usda"
    r"|conventional)\b",
    "loan_purpose": r"\b(?:refinanc\w+|cash.out|home improvement|home purchases?"
    r"|purpose|(?:buy|purchase) (?:a |an )?(?:homes?|houses?)|homebuyers?)\b",
}


def _home_loans(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    names = [*questions.counties(question), *questions.states_alone(question)]
    # A metro area is found by its first city, without the state.
    cities = [city.name.split(",")[0] for city in questions.cities(question)][:3]
    newest = today().year - 1
    each = questions.asks_which(question, "state") or questions.asks_each_state(
        question
    )
    if each and not names and not cities:
        names = ["all states"]
        one, note = HOME_LOANS.one_year(question, newest)
        year = one["years"][0] if one else None
        when = {"start_year": year, "end_year": year} if year else {}
    else:
        when, note = HOME_LOANS.span(question, newest)
    arguments: dict[str, Any] = ({"places": names} if names else {}) | when
    purpose = "Applications, loans made, dollars lent and denial rates, by year"
    if cities:
        purpose += (
            ". In `places`, add 'metro' and the five-digit code that the search found, "
            "as in 'metro 26420'; without it the figures are not of the city's area"
        )
    groups = [by for by, words in LOAN_GROUPS.items() if re.search(words, text)]
    return (
        *(
            PlanStep(
                "fhfa_search_places",
                "The metro area's code. The area is wider than the city",
                {"query": city},
            )
            for city in cities
        ),
        *(
            PlanStep(
                "hmda_get_home_loans",
                f"{purpose}, by {by.replace('_', ' ')}" if by else purpose,
                arguments | ({"by": by} if by else {}),
                note,
            )
            for by in groups[:3] or [""]
        ),
    )


OFFICES: dict[Office, str] = {
    "president": r"\b(?:president|presidential|white house)\b",
    "senate": r"\bsenat(?:e|ors?)\b",
    "house": r"\bhouse (?:of representatives|races?|seats?|candidates?|elections?"
    r"|campaigns?|districts?)\b|\bcongress(?:ional|m[ae]n|wom[ae]n)\b|\bdistrict \d"
    r"|\b\d{1,2}(?:st|nd|rd|th) district\b",
}
DISTRICT = (
    r"\b(\d{1,2})(?:st|nd|rd|th) (?:congressional )?district\b|\bdistrict (\d{1,2})\b"
)
# How a question names the committees of fec_get_committee_money.
COMMITTEES = {
    r"\b(?:dnc|democratic national committee)\b": {"name": "DNC"},
    r"\b(?:rnc|republican national committee)\b": {"name": "RNC"},
    r"\bdccc\b": {"name": "DCCC"},
    r"\bnrcc\b": {"name": "NRCC"},
    r"\bdscc\b": {"name": "DSCC"},
    r"\bnrsc\b": {"name": "NRSC"},
    r"\bsuper pacs?\b": {"kind": "super_pac"},
    r"(?<!super )\bpacs?\b|\bpolitical action committees?\b": {"kind": "pac"},
    r"\b(?:democrats?|republicans?|gop|part(?:y|ies))\b": {"kind": "party"},
}


def _campaign_money(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    when, note = CAMPAIGNS.one_year(question)
    year = {"year": when["years"][0]} if when else {}
    offices = [office for office, words in OFFICES.items() if re.search(words, text)]
    office = offices[0] if offices else None
    # Totals for president are for the whole country.
    state = {} if office == "president" else _in_state(question)
    if named := re.search(wording.NAMED_CANDIDATE, question):
        return (
            PlanStep(
                "fec_get_candidate_money",
                "Money raised, spent and left over two years, and any PAC that may have "
                "part of it",
                {"candidate": named[1] or named[2]}
                | ({"office": office} if office else {})
                | state
                | year,
                note,
            ),
        )
    groups = [asked for words, asked in COMMITTEES.items() if re.search(words, text)]
    if groups and (office is None or "name" in groups[0]):
        return tuple(
            PlanStep(
                "fec_get_committee_money",
                "Money raised, spent and left over two years. For another committee, "
                "give its `name` in place of `kind`",
                asked | year,
                note,
            )
            for asked in groups[:2]
        )
    office = office or "president"
    purpose = "Candidates of the race, most raised first, over two years"
    district = {}
    if office != "president" and not state:
        purpose += ". Add `state` for one state"
    if office == "house" and state:
        found = re.search(DISTRICT, text)
        district = {"district": int(found[1] or found[2])} if found else {}
        if not found:
            purpose += ". Add `district` for one seat: 7, or 0 if the state has one"
    return (
        PlanStep(
            "fec_get_candidate_money",
            purpose,
            {"office": office} | state | district | year,
            note,
        ),
    )


def _household_debt(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    when, note = HOUSEHOLD_DEBT.dates(question, "quarter")
    late = re.search(wording.LATE_PAYMENTS, text) or "delinquen" in text
    named = questions.states_alone(question)
    covered = [s for s in named if s in debt_constants.STATES.values()]
    each = questions.asks_which(question, "state") or questions.asks_each_state(
        question
    )
    steps = []
    if covered or each:
        measures = ["seriously_delinquent", "new_seriously_delinquent"]
        if "mortgage" in text:
            measures = ["mortgage_seriously_delinquent"]
        for measure in measures if late else ["debt_per_person"]:
            steps.append(
                PlanStep(
                    "nyfed_get_state_debt",
                    "Only eleven large states, so it cannot rank the country's: all "
                    "loans together unless `measure` names mortgages",
                    {"measure": measure}
                    | ({"states": covered} if covered else {})
                    | when,
                    note,
                )
            )
    purposes = {
        "balance": "What people owe, by kind of loan, in trillions of dollars",
        "seriously_delinquent": "Share of each kind of loan 90+ days late now",
        "new_seriously_delinquent": (
            "Share of each kind that became 90+ days late in the last four quarters"
        ),
        "delinquent": "Share of all loans together 30+ days late now",
    }
    for measure in list(purposes)[1:] if late else ["balance"]:
        steps.append(
            PlanStep(
                "nyfed_get_household_debt",
                purposes[measure],
                {"measure": measure} | when,
                note,
            )
        )
    return tuple(steps)


def _credit_unions(question: str) -> tuple[PlanStep, ...]:
    if named := re.search(wording.NAMED_CREDIT_UNION, question, re.IGNORECASE):
        return (
            PlanStep(
                "ncua_search_credit_unions",
                "The credit union, with its members, assets, deposits, loans and net "
                "income. Add `quarter`, such as 2024-Q4, for another date",
                {"name": named[0]},
            ),
        )
    states = questions.states(question)
    each = not states and questions.asks_each_state(question)
    if each or questions.asks_which(question, "state"):
        states = ["all states"]
    when, note = CREDIT_UNIONS.dates(question, "year")
    # The fourth quarter of this year is not out.
    this_year = when.get("start") == str(today().year)
    if _within_a_year(question) or this_year:
        when, note = CREDIT_UNIONS.dates(question, "quarter")
    elif when:
        when["frequency"] = "year"
    calls = [when]
    if states == ["all states"] and when.get("start") != when.get("end"):
        # One call has no room for many quarters of every state, so it takes the ends.
        last = {name: value for name, value in when.items() if name != "start"}
        calls = [when | {"end": when["start"]}, last] if "start" in when else [when]
    places = {"places": states} if states else {}
    purpose = "How many credit unions there are, with their members, assets, deposits, "
    return (
        *(
            PlanStep(
                "ncua_get_credit_union_totals",
                f"{purpose}loans and net income",
                places | dates,
                note,
            )
            for dates in calls
        ),
        PlanStep(
            "ncua_search_credit_unions",
            "The largest credit unions. For one of them, add its `name`",
            _in_state(question),
        ),
    )


def _awards(question: str) -> tuple[PlanStep, ...]:
    monthly = _within_a_year(question)
    question = questions.in_fiscal_years(question)
    newest = fiscal_year(today())
    span, note = Source("usaspending_get_awards", AWARDS_FIRST_YEAR).span(
        question, newest
    )
    if span and monthly:
        span["frequency"] = "month"
    one, one_note = Source("usaspending_rank_awards", AWARDS_FIRST_YEAR).one_year(
        question, newest
    )
    year = {"fiscal_year": one["years"][0]} if one else {}
    agencies = places.agencies_in(question)[:2]
    spots = [{"country": name} for name in places.countries_in(question)]
    spots = (spots + [{"state": name} for name in questions.states(question)])[:2]
    steps = []
    for spot in spots:
        for who in [{"agency": agency} for agency in agencies] or [{}]:
            steps.append(
                PlanStep(
                    "usaspending_get_awards",
                    "Awards used in that place, by type. Pass location='recipient' for "
                    "awards to recipients located there",
                    spot | who | span,
                    note,
                )
            )
        if not agencies:
            steps.append(
                PlanStep(
                    "usaspending_rank_awards",
                    "The agencies behind them",
                    {"by": "agency"} | spot | year,
                    one_note,
                )
            )
    if spots:
        return tuple(steps)
    ranked = True
    if questions.names_level(question, "state"):
        by = "state"
    elif questions.names_level(question, "country"):
        by = "country"
    else:
        by, ranked = "agency", False
    for agency in agencies:
        steps.append(
            PlanStep(
                "usaspending_get_awards",
                "The agency's awards by type",
                {"agency": agency} | span,
                note,
            )
        )
        if ranked:
            steps.append(
                PlanStep(
                    "usaspending_rank_awards",
                    f"Its awards by {by}",
                    {"by": by, "agency": agency} | year,
                    one_note,
                )
            )
    if not agencies:
        steps = [
            PlanStep(
                "usaspending_rank_awards",
                f"Awards of one fiscal year by {by}. `award_type` keeps contracts or "
                "grants only",
                {"by": by} | year,
                one_note,
            ),
            PlanStep(
                "usaspending_get_awards", "All awards by type and year", span, note
            ),
        ]
    return tuple(steps)


def _farm(question: str) -> tuple[PlanStep, ...]:
    ranking = questions.ranking(question)
    places = questions.states(question) or (["all states"] if ranking else [])
    arguments: dict[str, Any] = {
        "series_ids": ["FIANTFI--P", "CRAAC--VAP", "GPAGPTLVAP"]
    }
    if places:
        arguments["places"] = places
    when, note = FARM_FINANCES.span(question)
    return (
        PlanStep(
            "ers_get_farm_finances",
            "Net farm income, sales of farm products and government payments",
            arguments | when,
            note,
        ),
        PlanStep(
            "ers_search_farm_series",
            "Only for one crop, animal, cost or asset: find its series first",
            {"query": " ".join(question.split())[:200]},
        ),
    )


def _food_security(question: str) -> tuple[PlanStep, ...]:
    places = questions.states(question)
    if not places and questions.ranking(question):
        places = ["all states"]
    when, note = FOOD_SECURITY.span(question)
    return (
        PlanStep(
            "ers_get_food_security",
            "The share of households that are food insecure",
            ({"places": places} if places else {}) | when,
            note,
        ),
    )


def _snap(question: str) -> tuple[PlanStep, ...]:
    places = questions.states(question)
    if not places and questions.asks_which(question, "state"):
        places = ["all states"]
    arguments: dict[str, Any] = {"places": places} if places else {}
    asked = questions.dates(question)
    # With no date, "now" is a month: the newest year can be half over.
    now = r"\b(?:now|today|currently|current|latest|this month|last month|monthly)\b"
    if _within_a_year(question) or (not asked and re.search(now, question.lower())):
        when, note = SNAP.dates(question, "month")
        arguments |= {"frequency": "month"} | when
    else:
        when, note = SNAP.dates(questions.in_fiscal_years(question), "year")
        arguments |= when
    people = PlanStep(
        "fna_get_snap",
        "People and households in SNAP, and the benefits paid, by fiscal year or month",
        arguments,
        note,
    )
    text = question.lower()
    share = r"\b(?:share|percent\w*|proportion|rate|per capita|how common)\b"
    if re.search(share, text) and places != ["all states"]:
        divided = [
            PlanStep(
                "calc_per_person",
                "The people in SNAP divided by the population: 0.12 is 12 percent",
                {"source": "fna", "series_id": f"snap/persons/{place}"},
            )
            for place in places[:3] or ["United States"]
        ]
        return (people, *divided)
    early = asked and asked.first and asked.first.year < SNAP.first
    if places or not (
        early or re.search(r"\b(?:cost|spen[dt]|budget|administ)\w*", text)
    ):
        return (people,)
    when, note = SNAP_COSTS.span(questions.in_fiscal_years(question))
    costs = PlanStep(
        "fna_get_snap_costs",
        "The cost of the program (benefits, administration and the total) and its "
        "people, by fiscal year",
        when,
        note,
    )
    return (costs,) if early else (costs, people)


def _minimum_wage(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    places = questions.states(question)
    places += [
        city
        for city, words in wording.CITIES_WITH_A_MINIMUM.items()
        if re.search(words, text)
    ]
    if not places and (
        questions.asks_which(question, "state") or questions.asks_each_state(question)
    ):
        places = ["all states"]
    named: dict[str, Any] = {"places": places} if places else {}
    if re.search(wording.TIPS, text):
        tipped = PlanStep(
            "whd_get_tipped_wages",
            "The cash wage of workers who get tips, the tip credit and the total",
            named,
            "whd_get_tipped_wages has only the rates in force now: say so if the "
            "question is of another year."
            if questions.period(question)
            else "",
        )
        return (tipped,)
    asked = questions.period(question)
    now = PlanStep(
        "whd_get_minimum_wages",
        "The minimum wage in force, next to the federal one",
        named,
        "whd_get_minimum_wages takes no year. It has the rates for the day in its "
        "`effective_date` and, at times, notes of changes to come: give no rate for "
        "another year, before or after."
        if asked and (asked.last or today().year) > (STATE_MINIMUMS.known or 0)
        else "",
    )
    past = asked and (asked.first or 0) < today().year
    if re.search(wording.TO_COME, text) or not (
        past or re.search(wording.RAISED, text)
    ):
        return (now,)
    when, note = (STATE_MINIMUMS if places else FEDERAL_MINIMUM).span(question)
    before = PlanStep(
        "whd_get_minimum_wage_history",
        "The minimum wage of each year" if places else "Every change and its date",
        named | when,
        note,
    )
    # The history by state stops before today, and the federal one does not.
    ended = asked and asked.last and asked.last <= (STATE_MINIMUMS.known or 0)
    steps = (before, now) if places and not ended else (before,)
    # The topic of real values does not know these words.
    worth = re.search(r"\bworth\b|\breal minimum\b", text)
    return steps + _real_minimum_wage(question) if worth else steps


def _traffic_deaths(question: str) -> tuple[PlanStep, ...]:
    if _within_a_year(question):
        when, note = CRASH_DEATHS.dates(question, "quarter")
    else:
        when, note = CRASH_DEATHS.dates(question, "year")
        when |= {"yearly": True}
    deaths = PlanStep(
        "bts_get_transport",
        "People killed in motor vehicle crashes, by year or quarter",
        {"series": ["traffic_deaths"]} | when,
        note,
    )
    if not re.search(wording.DEATHS_PER_MILE, question.lower()):
        return (deaths,)
    when, note = CRASH_RATE.dates(question, "quarter")
    rate = PlanStep(
        "bts_get_transport",
        "Deaths per 100 million vehicle miles, by quarter only",
        {"series": ["traffic_death_rate"]} | when,
        note,
    )
    return (rate, deaths)


def _travel(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    wanted = {
        "air_passengers": wording.PEOPLE_FLY,
        "vehicle_miles": wording.PEOPLE_DRIVE,
        "transit_trips": wording.RIDE_TRANSIT,
    }
    series = [name for name, words in wanted.items() if re.search(words, text)]
    others = {
        "flights_on_time": wording.FLIGHTS_LATE,
        "freight_index": wording.FREIGHT_MOVES,
    }
    monthly = [name for name, words in others.items() if re.search(words, text)]
    steps = []
    if series or not monthly:
        yearly = questions.dates(question) and not _within_a_year(question)
        when, note = TRAVEL.dates(question, "year" if yearly else "month")
        if yearly:
            when |= {"yearly": True}
        steps.append(
            PlanStep(
                "bts_get_transport",
                "Airline passengers, vehicle miles or transit trips, by month or year",
                {"series": series or list(wanted)} | when,
                note,
            )
        )
    if monthly:
        when, note = TRAVEL.dates(question, "month")
        steps.append(
            PlanStep(
                "bts_get_transport",
                "Flights on time (since 2018) or the index of freight, by month only",
                {"series": monthly} | when,
                note,
            )
        )
    return tuple(steps)


def _fuel_prices(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    series = ["gasoline_price"]
    if "diesel" in text:
        others = re.search(r"\bgas(?:oline)?\b|\bfuel\b", text)
        series = ["gasoline_price", "diesel_price"] if others else ["diesel_price"]
    when, note = FUEL.dates(question, "month")
    return (
        PlanStep(
            "bts_get_transport",
            "The average price of a gallon at the pump, by month",
            {"series": series} | when,
            note,
        ),
    )


ENERGY_REGIONS = (
    "West Coast", "East Coast", "Gulf Coast", "Midwest", "New England", "Rocky Mountain",
)  # fmt: skip


def _energy(
    measure: MeasureName,
    purpose: str,
    question: str,
    **more: Any,
) -> PlanStep:
    """The places, and the years if it names no month and they are over."""
    known = MEASURES[measure].places
    newest = EMISSIONS_KNOWN_YEAR if measure.startswith("co2") else None
    source = Source("eia_get_energy", MEASURES[measure].since, newest)
    text = question.lower()
    named = questions.states_alone(question)
    if measure in ("gasoline_price", "diesel_price"):
        cities = [city.name for city in questions.cities(question)]
        named += [place for place in cities if place not in named]
    regions = [place for place in ENERGY_REGIONS if place.lower() in text]
    if not regions and re.search(r"\b(?:by|each|every|per|which|what) region\b", text):
        regions = ["United States", *ENERGY_REGIONS]
    named += regions
    places = [place for place in named if place in known]
    if questions.asks_which(question, "state") or questions.asks_each_state(question):
        places = ["all states"] if len(set(STATES.values()) & known.keys()) > 1 else []
    where: dict[str, Any] = {"places": places} if places else {}
    asked = questions.dates(question)
    yearly = (
        asked is not None
        and asked.unit == "year"
        and (asked.first is None or asked.first.year < today().year)
        and "annual" in MEASURES[measure].frequencies
    )
    when, note = source.dates(question, "year" if yearly else "month")
    if yearly:
        when = {"frequency": "annual"} | when
    if absent := [place for place in named if place not in known]:
        note = f"EIA has no {measure} for {', '.join(absent)}: say so. {note}".strip()
    arguments = {"measure": measure} | where | more | when
    return PlanStep("eia_get_energy", purpose, arguments, note)


def _named(text: str, words: dict[str, str]) -> list[str]:
    return [name for name, pattern in words.items() if re.search(pattern, text)]


CUSTOMERS = {
    "residential": r"\bresiden\w+|\bhomes?\b|\bhouseholds?\b",
    "commercial": r"\bcommercial\b|\bbusiness(?:es)?\b|\bstores?\b",
    "industrial": r"\bindustr\w+|\bfactor(?:y|ies)\b",
}


def _power_prices(question: str) -> tuple[PlanStep, ...]:
    kinds = _named(question.lower(), CUSTOMERS)
    more = {"categories": kinds} if kinds else {}
    purpose = "The average price of electricity by kind of customer"
    return (_energy("electricity_price", purpose, question, **more),)


POWER_FUELS = {
    "coal": r"\bcoal\b",
    "natural_gas": r"\bnatural gas\b",
    "nuclear": r"\bnuclear\b",
    "wind": r"\bwind\b|\brenewable",
    "solar": r"\bsolar\b|\brenewable",
    "hydro": r"\bhydro|\brenewable",
    "geothermal": r"\bgeothermal\b|\brenewable",
    "wood": r"\brenewable",
    "other_biomass": r"\brenewable",
}


def _power_made(question: str) -> tuple[PlanStep, ...]:
    fuels = _named(question.lower(), POWER_FUELS)
    more = {"categories": ["all", *fuels]} if fuels else {}
    purpose = "Net generation of electricity by fuel, and by all fuels"
    return (_energy("electricity_generation", purpose, question, **more),)


def _local_fuel(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    others = re.search(r"\bgas(?:oline)?\b|\bfuel\b", text)
    measures: list[MeasureName] = ["gasoline_price"]
    if "diesel" in text:
        measures = ["gasoline_price", "diesel_price"] if others else ["diesel_price"]
    purpose = "The price of a gallon by region, state or city, by week"
    return tuple(_energy(name, purpose, question) for name in measures)


def _oil(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    steps = []
    if re.search(r"\bproduc|\boutput\b|\bdrill", text):
        purpose = "Crude oil produced a day"
        steps.append(_energy("crude_oil_production", purpose, question))
    if re.search(r"\bstocks?\b|\binventor|\bstorage\b|\breserves?\b", text):
        purpose = "Commercial stocks of crude oil, by week"
        steps.append(_energy("crude_oil_stocks", purpose, question))
    if not steps or re.search(r"\bprices?\b|\bcosts?\b|\bwti\b|\bbrent\b", text):
        purpose = "The spot prices of WTI and Brent crude"
        steps.append(_energy("crude_oil_price", purpose, question))
    return tuple(steps)


def _natural_gas(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    if re.search(r"\bstor(?:age|ed?)\b|\bstocks?\b|\binventor", text):
        purpose = "Natural gas in storage, by week"
        return (_energy("natural_gas_storage", purpose, question),)
    kinds = _named(text, CUSTOMERS)
    more = {"categories": kinds} if kinds else {}
    purpose = "What customers pay for natural gas"
    steps = [_energy("natural_gas_price", purpose, question, **more)]
    if not kinds and "places" not in steps[0].arguments:
        purpose = "The wholesale price, at the Henry Hub"
        steps.append(_energy("natural_gas_spot_price", purpose, question))
    return tuple(steps)


def _carbon(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    if re.search(r"\bper (?:person|capita|head)\b", text):
        purpose = "Energy-related carbon dioxide per person"
        return (_energy("co2_emissions_per_person", purpose, question),)
    words = {
        "coal": r"\bcoal\b",
        "natural_gas": r"\bnatural gas\b",
        "petroleum": r"\bpetroleum\b|\boil\b",
        "transportation": r"\btransport\w*|\bcars?\b|\bdriving\b",
        "electric_power": r"\bpower (?:plants?|sector)\b|\belectric",
    }
    kinds = _named(text, words)
    more = {"categories": ["all", *kinds]} if kinds else {}
    purpose = "Energy-related carbon dioxide, in million metric tons"
    return (_energy("co2_emissions", purpose, question, **more),)


def _air_quality(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    counties = questions.counties(question)
    cities = [city.name for city in questions.cities(question)]
    states = questions.states(question)
    # "Washington, DC" is read as a state, and here it is a metro area too.
    if "District of Columbia" in states and not cities:
        cities = ["Washington, DC"]
    if places := counties + cities:
        when, note = AIR_QUALITY.span(question)
        return (
            PlanStep(
                "epa_get_air_quality",
                "Days with good and unhealthy air, the median and the worst day, by year. "
                "A city is its metro area",
                {"places": places} | when,
                note,
            ),
        )
    one, note = AIR_QUALITY.one_year(question)
    ranking: dict[str, Any] = {"year": one["years"][0]} if one else {}
    metros = re.search(r"\b(?:cit(?:y|ies)|metros?|towns?)\b", text)
    if not metros and (states or questions.names_level(question, "county")):
        ranking["level"] = "county"
    if re.search(r"\b(?:best|clean\w*|good|least|healthiest|lowest)\b", text):
        ranking |= {"measure": "percent_good", "order": "best"}
    steps = [
        PlanStep(
            "epa_rank_air_quality",
            "The places in order. For one the question names, call epa_get_air_quality "
            "with it in `places`, such as 'Fresno, CA' or 'Fresno County, California'",
            ranking | ({"state": state} if state else {}),
            note,
        )
        for state in states[:3] or [""]
    ]
    return tuple(steps)


def _test_years(question: str, tests: list[int]) -> tuple[dict[str, Any], str]:
    """The years asked for, moved to years that had a test."""
    when, note = TEST_SCORES.span(question)
    if not when and re.search(wording.PANDEMIC, question.lower()):
        return {"start_year": 2019}, "2019 was the last test before the pandemic."
    if not when:
        return {}, note
    listed = f"The tests were in {', '.join(map(str, tests[-8:]))}"
    first, last = when["start_year"], when.get("end_year")
    if first > tests[-1]:
        return {}, (
            f"{listed}, as far as this plan knows. Without a year the call gives the "
            "newest: say which year it is."
        )
    moved = {"start_year": max(y for y in tests if y <= max(first, tests[0]))}
    if last is not None:
        moved["end_year"] = max(y for y in tests if y <= max(last, tests[0]))
    if moved != when:
        note = f"{listed}, so this takes the last one before: say so. {note}".strip()
    return moved, note


def _test_scores(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    subjects: list[Subject] = []
    if re.search(r"\bmath", text):
        subjects.append("mathematics")
    if re.search(r"\b(?:read(?:ing|ers?)?|literacy)\b", text):
        subjects.append("reading")
    grades: list[Grade] = []
    if re.search(wording.FOURTH_GRADE, text):
        grades.append(4)
    if re.search(wording.EIGHTH_GRADE, text):
        grades.append(8)
    states = questions.states(question)
    ranked = not states and (
        questions.asks_which(question, "state") or questions.asks_each_state(question)
    )
    if re.search(wording.TWELFTH_GRADE, text) and not (states or ranked):
        grades.append(12)
    level = {}
    if "below basic" in text:
        level = {"measure": "below_basic"}
    elif re.search(r"\bproficien", text):
        level = {"measure": "at_or_above_proficient"}
    steps = []
    for subject in subjects or ["reading", "mathematics"]:
        for grade in grades or [4, 8]:
            tests = sorted({int(s[:4]) for s in SCALES[subject, grade].samples})
            when, note = _test_years(question, tests)
            what: dict[str, Any] = {"subject": subject, "grade": grade} | level
            first, last = when.get("start_year"), when.get("end_year")
            if ranked or (states and re.search(wording.SETS_AGAINST, text)):
                if last or first == tests[-1]:
                    what["year"] = last or first
                if first and first not in (last, tests[-1]):
                    what["change_since"] = first
                if len(states) > 1:
                    what["compare_with"] = states[0]
                purpose = (
                    f"Every state's {subject} scores in grade {grade}, and which are "
                    "significantly higher or lower"
                )
                steps.append(PlanStep("nces_compare_states", purpose, what, note))
                continue
            what |= {"places": states[:5]} if states else {}
            what |= when
            if first and first not in (last, tests[-1]):
                what["compare_year"] = first
            purpose = (
                f"Scores in {subject}, grade {grade}, and whether their change is "
                "significant"
            )
            steps.append(PlanStep("nces_get_test_scores", purpose, what, note))
    return tuple(steps)


# The measure of the College Scorecard that a question means. A ranking goes by the first.
COLLEGE_MEASURES = (
    (r"\b(?:admissions?|admit\w*|accept\w*|get into)\b", ("admission_rate",)),
    (
        r"\b(?:graduation|graduate|finish\w*|complet\w*)\b",
        ("graduation_rate", "award_rate_8_years"),
    ),
    (r"\btuition\b", ("tuition_in_state", "tuition_out_of_state", "tuition_program")),
    (
        r"\b(?:costs?|cheap\w*|expensive|prices?|pay|afford\w*)\b",
        ("average_net_price", "cost_of_attendance"),
    ),
    (
        r"\b(?:debt|borrow\w*|loans?|owe)\b",
        ("median_debt_of_graduates", "federal_loan_rate"),
    ),
    (
        r"\b(?:earn\w*|salar(?:y|ies)|make after|income)\b",
        ("earnings_4_years_after_completing", "earnings_10_years_after_entry"),
    ),
    (
        r"\b(?:enroll\w*|students|undergraduates?|big\w*|large\w*|size)\b",
        ("undergraduates",),
    ),
)
_CAPITAL = r"[A-Z][\w.'&-]*"
COLLEGE_NAME = re.compile(
    rf"(?:University|College) of (?:the )?{_CAPITAL}(?:,? (?:at )?{_CAPITAL})*"
    rf"|(?:{_CAPITAL} )+(?:University|College|Institute of Technology)\b"
)
# How a question starts, before the name of the college.
FIRST_WORDS = re.compile(
    r"^(?:(?:What|Which|How|Is|Are|Was|Do|Does|Did|Can|Compare|Will|At|In|The|For|US) )+"
)


def _colleges(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    measures = [m for p, found in COLLEGE_MEASURES if re.search(p, text) for m in found]
    dated = re.search(r"\b(?:19|20)\d\d\b", text) or "since" in text.split()
    note = (
        "The College Scorecard tools give only the newest figure of each measure, not "
        "past years. Say so if the question asks for others."
        if dated
        else ""
    )
    names = [FIRST_WORDS.sub("", name) for name in COLLEGE_NAME.findall(question)]
    names = [name for name in names if name not in ("University", "College", "")]
    states = questions.states(question)
    if re.search(wording.SEVERAL_COLLEGES, text) and states and not names:
        lowest = r"\b(?:cheap\w*|lowest|least|afford\w*|smallest|worst)\b"
        what: dict[str, Any] = {
            "measure": measures[0] if measures else "graduation_rate"
        }
        if re.search(r"\b(?:community|junior|two-year|2-year) colleges?\b", text):
            what["degree"] = "associate"
        elif re.search(r"\btrade schools?\b", text):
            what["degree"] = "certificate"
        if re.search(r"\bpublic\b", text):
            what["control"] = "public"
        if re.search(lowest, text):
            what["order"] = "lowest"
        purpose = (
            "The colleges of the state in the order of one measure, which is not a "
            "ranking of quality. Change `measure` and `degree` to fit the question"
        )
        return tuple(
            PlanStep("scorecard_compare_state", purpose, {"state": state} | what, note)
            for state in states[:3]
        )
    purpose = (
        "The college's ID. Write its official name in full. If several fit, ask the "
        "person which one they mean"
    )
    searches: list[dict[str, Any]] = [{"name": name} for name in names[:3]] or [{}]
    return (
        *(PlanStep("scorecard_search_colleges", purpose, one) for one in searches),
        PlanStep(
            "scorecard_get_colleges",
            "The figures of up to 10 colleges side by side. Fill `ids` from the step "
            "before",
            {"measures": measures} if measures else {},
            note,
        ),
    )


# What a question calls the student groups of the graduation rates.
GRADUATION_GROUPS: tuple[tuple[str, Group], ...] = (
    (r"\b(?:black|african[- ]american)\b", "black"),
    (r"\b(?:hispanic|latin[oa])s?\b", "hispanic"),
    (r"\bwhite\b", "white"),
    (r"\basian\b", "asian"),
    (r"\b(?:native american|american indian)s?\b", "american_indian_alaska_native"),
    (r"\benglish (?:language )?learners?\b|\blearning english\b", "english_learners"),
    (r"\bdisabilit(?:y|ies)\b|\bdisabled\b", "students_with_disabilities"),
    (r"\b(?:low[- ]income|poor|disadvantaged)\b", "economically_disadvantaged"),
    (r"\bhomeless\b", "homeless"),
    (r"\bfoster (?:care|child|children|kids|youth)\b", "foster_care"),
)


def _graduation(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    # "2021-22" ends in 2022, and so does the school year of the class of 2022.
    ends = re.sub(
        r"\b((?:19|20)\d\d)[-/\u2013](?:20)?(\d\d)\b",
        lambda m: str(int(m[1]) + 1) if (int(m[1]) + 1) % 100 == int(m[2]) else m[0],
        question,
    )
    states = questions.states(question)
    groups = [group for words, group in GRADUATION_GROUPS if re.search(words, text)]
    ranked = not states and (
        questions.asks_which(question, "state") or questions.asks_each_state(question)
    )
    when, note = GRADUATION.one_year(ends) if ranked else GRADUATION.span(ends)
    if when:
        note += (
            " A year is taken as the one in which the school year ends: 2022 is "
            "'2021-22', the class of 2022."
        )
    if groups and questions.period(question):
        note += " The table has student groups for its last two school years only."

    def school_year(year: int) -> str:
        return f"{year - 1}-{year % 100:02}"

    what: dict[str, Any] = {}
    if ranked:
        if when:
            what["school_year"] = school_year(when["years"][0])
        purpose = "The graduation rate of every state, highest first"
        chosen = [{"group": group} | what for group in groups] or [what]
        return tuple(
            PlanStep("nces_compare_graduation_rates", purpose, which, note.strip())
            for which in chosen
        )
    if states:
        nation = [NATION] if re.search(wording.SETS_AGAINST, text) else []
        what["places"] = [*states[: 5 - len(nation)], *nation]
    if groups or re.search(r"\b(?:race|racial|ethnic\w*|student groups?)\b", text):
        what["by_group"] = True
    if "start_year" in when:
        what["start"] = school_year(when["start_year"])
    if "end_year" in when:
        what["end"] = school_year(when["end_year"])
    purpose = "The graduation rate of public high schools by school year"
    return (PlanStep("nces_get_graduation_rates", purpose, what, note.strip()),)


POPULATION_SHARE = re.compile(
    r"\b(?:share|percent\w*|proportion|fraction|per capita)\b"
    r"(?! (?:of|on|in) (?:the )?(?:\w+ )?(?:medicare|medicaid|beneficiar|enrollee))"
)


def _covered_share(text: str, places: list[str], series: str) -> tuple[PlanStep, ...]:
    """The part of the population enrolled: from CMS's count, and from the survey."""
    if not POPULATION_SHARE.search(text) or "advantage" in text:
        return ()
    if places == ["all states"]:
        return ()
    divided = tuple(
        PlanStep(
            "calc_per_person",
            "The people enrolled divided by the population: 0.12 is 12 percent",
            {"source": "cms", "series_id": f"{series}/{place}"},
        )
        for place in places[:3] or ["United States"]
    )
    survey = PlanStep(
        "census_get_report_table",
        "Another measure, from Census's survey: the percent of people who say they "
        "have each type of coverage. Name it, and do not compare it with CMS's",
        {"report": "health_insurance", "table": 1},
    )
    return divided if places else (*divided, survey)


# The first that fits is what a ranking goes by.
MEDICARE_MEASURES = (
    (r"\b(?:share|percent\w*|rate|penetration)\b.*\badvantage\b", "medicare_advantage_percent"),
    (r"\badvantage\b.*\b(?:share|percent\w*|rate|penetration)\b", "medicare_advantage_percent"),
    (r"\badvantage\b", "medicare_advantage"),
    (r"\b(?:original|traditional|fee[- ]for[- ]service)\b", "original_medicare"),
    (r"\bpart d\b|\bdrug\b", "part_d"),
    (rf"{wording.DUALLY_ENROLLED}", "dual_eligible"),
    (r"\bdisab\w+", "disabled"),
)  # fmt: skip


def _medicare(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    measure = next((m for p, m in MEDICARE_MEASURES if re.search(p, text)), "")
    states = questions.states_alone(question)
    places = questions.counties(question) + states
    lowest = {"lowest": True} if re.search(r"\b(?:fewest|least|lowest)\b", text) else {}
    rank = {"rank_by": measure or "beneficiaries"} | lowest
    arguments: dict[str, Any] = {"places": places} if places else {}
    if questions.asks_which(question, "county"):
        groups = [f"all counties in {state}" for state in states]
        arguments = {"places": groups or ["all counties"]} | rank
    elif questions.asks_which(question, "state"):
        arguments = {"places": ["all states"]} | (rank if measure or lowest else {})
    elif not places and questions.asks_each_state(question):
        arguments = {"places": ["all states"]}
    asked = questions.dates(question)
    # The average of a year comes out once it is over.
    this_year = date(today().year, 1, 1)
    monthly = not asked or _within_a_year(question)
    if asked and asked.first and asked.first >= this_year:
        monthly = True
    when, note = MEDICARE.dates(question, "month" if monthly else "year")
    if "rank_by" in arguments and "end" in when:
        when = {"start": when["end"], "end": when["end"]}
    people = PlanStep(
        "cms_get_medicare_enrollment",
        "People enrolled in Medicare, in Original Medicare and in Medicare Advantage, "
        "and those also in Medicaid",
        arguments | ({} if monthly else {"frequency": "year"}) | when,
        note,
    )
    if "rank_by" in arguments:
        return (people,)
    return (people, *_covered_share(text, places, "medicare/beneficiaries"))


OVER_TIME = re.compile(
    r"\b(?:chang\w*|gr[eo]w\w*|fall\w*|fell|ris(?:e|es|en|ing)|rose|drop\w*|declin\w*"
    r"|los[et]\w*|losing|increas\w*|decreas\w*|shr[aiu]nk\w*|since|trend|over time|compare\w*)\b"
)


def _medicaid(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    places = questions.states(question)
    if "medi-cal" in text and "California" not in places:
        places = [*places, "California"]
    several = questions.asks_which(question, "state")
    if several or not places and questions.asks_each_state(question):
        places = ["all states"]
    arguments: dict[str, Any] = {"places": places} if places else {}
    when, note = MEDICAID.dates(question, "month")
    if places == ["all states"] and "end" in when:
        # One month: a year of every state is more than a call gives.
        when = {"start": when["end"], "end": when["end"]}
    # The newest month is always preliminary, and the ones before it are not.
    compared = {"report": "preliminary"} if OVER_TIME.search(text) else {}
    people = PlanStep(
        "cms_get_medicaid_enrollment",
        "People enrolled in Medicaid and CHIP, and the children among them, by month",
        arguments | when | compared,
        note,
    )
    kind = "children" if re.search(r"\b(?:child\w*|kids?|chip)\b", text) else "total"
    if kind == "children":
        # The population it would be divided by has the adults too.
        return (people,)
    return (people, *_covered_share(text, places, f"medicaid-updated/{kind}"))


# How a question names a kind of crime, and the survey's name for it.
CRIMES = (
    (r"rap(?:e[ds]?|ists?)|sexual(?:ly)? assault\w*", "Rape/sexual assault"),
    (r"robb\w+|mugg\w+", "Robbery"),
    (r"(?<!sexual )(?<!aggravated )assaults?", "Assault"),
    (r"aggravated assaults?", "Aggravated assault"),
    (r"domestic (?:violence|abuse)", "Domestic violence"),
    (r"intimate partner", "Intimate partner violence"),
    (r"burglar\w*|break-?ins?|home invasions?", "Burglary/trespassing"),
    (
        (
            r"(?:car|auto|vehicle)s? the(?:ft|fts|ves)|carjack\w*"
            r"|(?:cars?|vehicles?)\b.{0,20}\bstolen|stolen (?:cars?|vehicles?)"
        ),
        "Motor vehicle theft",
    ),
    (r"(?<!car )(?<!auto )(?<!vehicle )thefts?|larceny", "Other theft"),
    (r"vandal\w*", "Vandalism"),
    (r"property crimes?", "Total property crime"),
    (r"violent crimes?|violence", "Total violent crime"),
)
# What the victims are sorted by.
VICTIMS = (
    (r"by age|young|teen\w*|youth|elderly|older|seniors?", "age"),
    (r"women|men|females?|males?|by (?:sex|gender)", "sex"),
    (
        r"black|african.americans?|white|hispanics?|latin[oa]s?|asians?|by race|racial",
        "race_or_hispanic_origin",
    ),
    (r"poor|rich|low.income|by income", "household_income"),
    (r"urban|suburb\w*|rural|big cities|small towns|countryside", "residence"),
    (r"married|divorced|by marital status", "marital_status"),
)


def _crime_report(question: str, spans: int, ended: bool) -> tuple[dict[str, Any], str]:
    """The report for the years asked about. It covers `spans` years, up to its own.

    `ended` is for what the newest report no longer has.
    """
    years, note = CRIME.years(question)
    asked = years.get("years", [])
    if not asked:
        return {}, note
    last = min(asked[-1], bjs.LAST_EARLIER)
    if asked[-1] > last:
        if ended:
            note += (
                f" BJS does not have this for {bjs.NEWEST} yet: {last} is the newest "
                "year. Say so."
            )
        elif asked[0] >= last:
            # The newest report has both years.
            return {"report_year": bjs.NEWEST}, note
        else:
            note += (
                f" For {bjs.NEWEST} call it again without report_year. It is another "
                f"survey, so do not measure a change from {last} or before with it."
            )
    report = max(last, bjs.FIRST_EDITION)
    if asked[0] <= report - spans:
        note += (
            f" The report for {report} starts in {report - spans + 1}. Call it again "
            "with an earlier report_year for the years before."
        )
    return {"report_year": report}, note.strip()


def _crime(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    named = [n for words, n in CRIMES if re.search(rf"\b(?:{words})\b", text)]
    kinds = [name for name in named if name != "Total violent crime"]
    groups = [by for words, by in VICTIMS if re.search(rf"\b(?:{words})\b", text)]
    if groups and not kinds:
        when, note = _crime_report(question, 2, True)
        return tuple(
            PlanStep(
                "bjs_get_victimization_by_group",
                "Rates of violent crime by group of victims, for two years",
                {"by": by} | when,
                note,
            )
            for by in groups[:2]
        )
    reported = re.search(r"\breport(?:ed|ing)?\b.*\bpolice\b|\bunreported\b", text)
    counted = re.search(r"\bhow many\b|\bnumber of\b", text)
    ended = bool(reported or set(kinds) & set(bjs.EARLIER_ONLY))
    when, note = _crime_report(question, 2 if reported else 5, ended)
    if set(kinds) & set(bjs.NEW_ONLY):
        when, note = {}, f"BJS has vandalism only for 2024 and {bjs.NEWEST}. Say so."
    arguments: dict[str, Any] = {"crimes": named} if kinds else {}
    if reported:
        arguments["measure"] = "percent_reported"
    elif counted:
        arguments["measure"] = "number"
    by_kind = PlanStep(
        "bjs_get_victimization",
        "Violent and property crime by kind, with BJS's test of each change",
        arguments | when,
        note,
    )
    if groups:
        note += (
            " BJS gives only all violent crime by group of victims, with "
            "bjs_get_victimization_by_group, and not this kind of crime."
        )
        by_kind = by_kind._replace(note=note.strip())
    if kinds or reported:
        return (by_kind,)
    when, note = VIOLENCE.span(question)
    trend = PlanStep(
        "bjs_get_violent_crime_trend",
        "The rate of violent crime each year since 1993, up to 2024",
        when,
        note,
    )
    asked = questions.period(question)
    early = asked and asked.first and asked.first < CRIME.first
    return (trend, by_kind) if early else (by_kind, trend)


# The same for the FBI's names.
REPORTED_CRIMES = (
    (r"homicides?|murder(?:s|ed)?", "homicide"),
    (r"rap(?:e[ds]?|ists?)|sexual(?:ly)? assault\w*", "rape"),
    (r"robb\w+|mugg\w+", "robbery"),
    (r"(?<!sexual )assaults?", "aggravated_assault"),
    (r"burglar\w*|break-?ins?|home invasions?", "burglary"),
    (
        {name: words for words, name in CRIMES}["Motor vehicle theft"],
        "motor_vehicle_theft",
    ),
    (r"(?<!car )(?<!auto )(?<!vehicle )thefts?|larceny|shoplifting", "larceny"),
    (r"arsons?", "arson"),
    (r"property crimes?", "property_crime"),
    (r"violent crimes?|violence", "violent_crime"),
)


def _crimes_named(question: str) -> list[str]:
    text = question.lower()
    return [n for words, n in REPORTED_CRIMES if re.search(rf"\b(?:{words})\b", text)]


def _yearly_crime(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    # The FBI's figures of a year come out in the next one.
    newest = date.today().year - 1
    steps = []
    when, note = CITY_CRIME.years(question)
    if len(years := when.get("years", [])) > fbi.MAX_CITY_YEARS:
        when = {"years": years[-fbi.MAX_CITY_YEARS :]}
        note += f" It takes {fbi.MAX_CITY_YEARS} years: call it again for the others."
    for city in questions.cities(question):
        name, state = city.acs_names[0].rsplit(", ", 1)
        steps.append(
            PlanStep(
                "fbi_get_city_crime",
                f"The crimes the police of {city.name} reported, by year and kind",
                {"city": name.removesuffix(" city"), "state": state} | when,
                note.strip(),
            )
        )
    if steps:
        return tuple(steps)
    when, note = YEARLY_CRIME.span(question, newest)
    states = questions.states_alone(question)
    if re.search(r"\bcit(?:y|ies)\b|\btowns?\b", text):
        note += " For a city, call fbi_get_city_crime with its name and state."
    elif not states and re.search(r"\bstates?\b", text):
        note += " For a state, add `state`."
    named = [c for c in _crimes_named(question) if c != "arson"]
    return tuple(
        PlanStep(
            "fbi_get_yearly_crime",
            "Crimes known to police each year, as the FBI estimates them",
            {"crime": crime} | place | when,
            note.strip(),
        )
        for place in [{"state": state} for state in states] or [{}]
        for crime in (named or ["violent_crime", "property_crime"])
    )


def _reported_crime(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    named = _crimes_named(question)
    when, note = REPORTED_CRIME.dates(question, "month")
    cities, states = questions.cities(question), questions.states_alone(question)
    counties = questions.counties(question)
    # The police of a city or the sheriff of a county, and the state each is in.
    local = [
        (name.split(",")[0], place.rsplit(", ", 1)[1])
        for name, places in [
            *((city.name, city.acs_names) for city in cities),
            *((county, (county,)) for county in counties),
        ]
        for place in places
    ]
    steps = [
        PlanStep(
            "fbi_search_agencies",
            f"The code of the police of {name}, {state}",
            {"state": state, "name": name.removesuffix(" County")},
        )
        for name, state in local
    ]
    places: list[dict[str, Any]] = [{"state": state} for state in states]
    purpose = (
        "Crimes reported to police by month, how many were solved, and the part of the "
        "population whose police reported"
    )
    if local:
        purpose += (
            ". Add `agency`, the code from fbi_search_agencies: without it the figures "
            "are of the nation"
        )
    elif not states and re.search(r"\bcit(?:y|ies)\b", text):
        note += " For a city, find its police with fbi_search_agencies first."
    elif not states and re.search(r"\bstates?\b", text):
        note += " For a state, add `state`."
    return (
        *steps,
        *(
            PlanStep(
                "fbi_get_reported_crime",
                purpose,
                {"crime": crime} | place | when,
                note.strip(),
            )
            for place in places or [{}]
            for crime in (named or ["violent_crime", "property_crime"])
        ),
    )


def _climate(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    wet = re.search(r"\b(rain\w*|precipitation|wet\w*|dr(y|ie)\w*)\b", text)
    arguments: dict[str, Any] = {"measure": "precipitation"} if wet else {}
    season = re.search(r"\b(winter|spring|summer|fall|autumn)\b", text)
    named = [m for m in range(1, 13) if re.search(rf"\b{month_name[m]}\b", question)]
    if named:
        arguments |= {"span": "month", "month": named[0]}
    elif season:
        arguments["span"] = season[0].replace("autumn", "fall")
    elif "so far" in text or "year to date" in text:
        arguments["span"] = "year_to_date"
    elif not re.search(r"\bmonth", text):
        arguments["span"] = "year"
    counties = questions.counties(question)
    states = questions.states(question)
    asks_for = re.search(
        r"\b(states|which state|count(y|ies))\b", questions.without_us(question)
    )
    if asks_for and not counties:
        one, note = CLIMATE.one_year(question)
        ranking = arguments | ({"year": one["years"][0]} if one else {})
        if re.search(r"\bcount(y|ies)\b", text):
            ranking["level"] = "county"
            if len(states) == 1 and states[0] != "District of Columbia":
                ranking["state"] = states[0]
        if re.search(r"\b(cold|cool|dr(y|ie))\w*\b", text):
            ranking["order"] = "lowest"
        return (PlanStep("noaa_rank_places", "The places in order", ranking, note),)
    when, note = CLIMATE.span(question)
    if re.search(r"\b(?:record|ever|history)\b", text) and "month" not in text:
        # The record can be older than the ten years a call gives without dates.
        when = {"start_year": CLIMATE.first} | when
    arguments |= when
    # With no county, the state of a city is the closest NOAA has.
    states = questions.states_alone(question) if counties else states
    places = counties + states or ["US"]
    return (
        PlanStep(
            "noaa_get_climate",
            "The value, its difference from normal and its rank among all years",
            {"places": places, **arguments},
            note,
        ),
    )


def _claims(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    asked = questions.dates(question)
    unit: Unit = "day" if asked and asked.unit == "day" else "month"
    places = questions.states(question)
    leads = not places and questions.asks_which(question, "state")
    tool = "dol_get_weekly_claims"
    if not (places or leads or questions.asks_each_state(question)):
        # The release has about a year of weeks.
        nation = Source("The national part of dol_get_weekly_claims", today().year - 1)
        when, note = nation.dates(question, unit)
        purpose = "Initial and continuing claims of the nation, seasonally adjusted"
        return (PlanStep(tool, purpose, when, note),)
    when, note = STATE_CLAIMS.dates(question, unit)
    arguments: dict[str, Any] = {"states": places or ["all states"]}
    if leads:
        by = "initial_claims"
        if re.search(r"\b(?:rates?|share|percent\w*)\b", text):
            by = "insured_unemployment_rate"
        elif re.search(r"\b(?:continu\w+|benefits?|checks?|on unemployment)\b", text):
            by = "insured_unemployment"
        arguments = {"rank_by": by} | ({"lowest": True} if LOW.search(text) else {})
        if when.pop("start", None):
            note += " A ranking is for one week, the last one of the period."
    purpose = "Claims by state, not seasonally adjusted"
    return (PlanStep(tool, purpose, arguments | when, note.strip()),)


def _drought(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    counties = questions.counties(question)
    states = questions.states(question)
    when, note = DROUGHT.dates(question, "day")
    where = re.search(r"\bwhere\b", text)
    counted = where or re.search(
        r"\b(states|which state|count(y|ies))\b", questions.without_us(question)
    )
    if counted and not counties:
        ranking: dict[str, Any] = {}
        # "Where in Texas" asks for its counties.
        if re.search(r"\bcount(y|ies)\b", text) or (where and len(states) == 1):
            ranking["level"] = "county"
            if len(states) == 1:
                ranking["state"] = states[0]
        if "exceptional" in text:
            ranking["at_least"] = "D4"
        elif "extreme" in text:
            ranking["at_least"] = "D3"
        elif "severe" in text:
            ranking["at_least"] = "D2"
        elif "abnormally dry" in text:
            ranking["at_least"] = "D0"
        if re.search(r"\b(least|lowest|no|without|free)\b", text):
            ranking["order"] = "lowest"
        if when:
            end = when.get("end", f"{today()}")
            ranking |= {"date": end} if end < f"{today()}" else {}
            note += " The ranking is of one week. Say which, or repeat it for others."
        return (
            PlanStep(
                "usdm_rank_places",
                "The places in order, and how many have any drought",
                ranking,
                note.strip(),
            ),
        )
    arguments = {f"{end}_date": day for end, day in when.items()}
    long = re.search(r"\b(?:record|ever|history|worst)\b", text) and not when
    if long:
        arguments["start_date"] = "2000-01-04"
    first = arguments.get("start_date", "9999")[:4]
    last = arguments.get("end_date", f"{today()}")[:4]
    # More than two years of weeks are too many to read.
    if int(last) - int(first) > 1:
        arguments["frequency"] = "year"
    if re.search(r"\b(?:people|population|residents|live|living)\b", text):
        arguments["measure"] = "people"
    states = questions.states_alone(question) if counties else states
    return (
        PlanStep(
            "usdm_get_drought",
            "The part in drought (d1_or_worse) and at each level",
            {"places": counties + states or ["US", "lower 48"], **arguments},
            note,
        ),
    )


# What one BLS call takes without a key.
IDS_PER_CALL = 25


def _found(
    purpose: str, find: Callable[[str], search.Found]
) -> Callable[[str], tuple[PlanStep, ...]]:
    """Steps for the series of the state, industry or occupation a question names."""

    def build(question: str) -> tuple[PlanStep, ...]:
        ids = [
            series.series_id
            for series in find(question).series
            if series.series_id not in BY_ID
        ]
        tool, note = "bls_get_series", ""
        asked = questions.period(question)
        when: dict[str, Any] = {}
        # A comparison of every state needs one figure of each, not three years.
        if len(ids) > IDS_PER_CALL:
            past = asked and asked.last and asked.last < LOCAL_KNOWN_YEAR
            if asked and past and not ids[0].startswith("OEU"):
                when = {"start_year": asked.last, "end_year": asked.last}
            else:
                tool = "bls_get_latest"
            if asked and not when:
                note = (
                    "bls_get_latest gives the newest figure only. If the question asks "
                    "about another month, call bls_get_series with the same series_ids "
                    "and the year as start_year and end_year."
                )
            elif asked and asked.first != asked.last:
                note = (
                    f"The states are compared in {asked.last} only. Repeat those steps "
                    "for each other year you need."
                )
        return tuple(
            PlanStep(
                tool, purpose, {"series_ids": ids[i : i + IDS_PER_CALL]} | when, note
            )
            for i in range(0, len(ids), IDS_PER_CALL)
        )

    return build


def _county(
    purpose: str,
    find: Callable[[str], search.Found],
    measures: str = "",
    ranked_by: Callable[[str], str] | None = None,
) -> Callable[[str], tuple[PlanStep, ...]]:
    """Steps for the counties a question names, with the measures of one topic."""

    def build(question: str) -> tuple[PlanStep, ...]:
        found = find(question)
        ids = [
            series.series_id
            for series in found.series
            if not measures or series.series_id[8] in measures
        ]
        if not ids and ranked_by:
            return _county_business(ranked_by(question.lower()), question)
        note = " ".join(found.notes)
        return tuple(
            PlanStep(
                "bls_get_series",
                purpose,
                {"series_ids": ids[i : i + IDS_PER_CALL]},
                note,
            )
            for i in range(0, len(ids), IDS_PER_CALL)
        )

    return build


GROWTH = re.compile(
    r"\b(?:gr[eo]w\w*|add(?:ed|ing)?|gain\w*|los(?:t|ing)|increas\w*|ris(?:en|ing)|rose"
    r"|fell|fall\w*|declin\w*|chang\w*|fastest)\b"
)


def _county_business(measure: str, question: str) -> tuple[PlanStep, ...]:
    """The counties compared, when a question asks about them without naming any."""
    if (
        questions.counties(question)
        or not questions.names_level(question, "county")
        # Nothing has the pay of an occupation by county.
        or search.named_occupations(question)
    ):
        return ()
    text = question.lower()
    groups = [f"all counties in {s}" for s in questions.states_alone(question)]
    when, note = COUNTY_BUSINESS.one_year(question)
    arguments: dict[str, Any] = {"geographies": groups or ["all counties"]}
    industry = county_business.industry_in(text)
    if industry != "all":
        arguments["industry"] = industry
    arguments["rank_by"] = measure
    if LOW.search(text) or re.search(r"\bworst\b", text):
        arguments["lowest"] = True
    if when:
        arguments["year"] = when["years"][0]
    note += (
        " The step ranks the counties and gives the first ten: set `top` for more. For "
        "one state, leave out rank_by to list them all."
    )
    if GROWTH.search(text):
        note += (
            " It ranks levels, not growth. For growth, list the counties of one state "
            "in two years and compute the change, or say that it is not ranked here."
        )
    return (
        PlanStep(
            "census_get_county_business",
            "Every county at once, from County Business Patterns. Name it: it is older "
            "than the BLS figures and leaves out most government jobs",
            arguments,
            note.strip(),
        ),
    )


def _with_years(step: PlanStep, question: str) -> PlanStep:
    """The step with the years of the question, if its tool is one of SERIES_TOOLS."""
    source = SERIES_TOOLS.get(step.tool)
    dated = "start_year" in step.arguments
    if source is None or dated or not questions.period(question):
        return step
    if any(name.startswith("OEU") for name in step.arguments.get("series_ids", [])):
        return step._replace(
            note="BLS serves the wages of an occupation for the latest year only. If "
            "that is not the year in the question, say so."
        )
    when, note = source.span(question)
    if when:
        # Most series are levels: a change needs the year before too.
        when["start_year"] = max(when["start_year"] - 1, source.first)
        earliest = when.get("end_year", today().year) - V1.max_years + 1
        if step.tool == "bls_get_series" and when["start_year"] < earliest:
            when["start_year"] = earliest
            note += (
                f"BLS gives {V1.max_years} years per call, so the steps start in "
                f"{earliest}. Repeat them for the years before."
            )
    note = f"{step.note} {note}".strip()
    return step._replace(arguments=step.arguments | when, note=note)


def steps_for(topic: Topic, question: str) -> tuple[PlanStep, ...]:
    steps = topic.by_county(question) if topic.by_county else ()
    steps = steps or topic.steps + (topic.build(question) if topic.build else ())
    return tuple(_with_years(step, question) for step in steps)


def _fed_rates(question: str) -> tuple[PlanStep, ...]:
    changes: dict[str, Any] = {}
    daily: dict[str, Any] = {}
    asked = questions.dates(question)
    note = FED.span(question)[1]
    if asked and not note:
        first = asked.first or date(FED.first, 7, 3)
        changes = {"start_date": f"{first}"}
        if asked.last:
            changes["end_date"] = f"{asked.last}"
            # The rate of each day of a year is too long an answer.
            if asked.last - first > timedelta(days=92):
                first = asked.last - timedelta(days=7)
            if first <= today():
                daily = {"start_date": f"{first}", "end_date": f"{asked.last}"}
    return (
        PlanStep(
            "nyfed_get_rates",
            "The effective federal funds rate with the Fed's target range, and SOFR. "
            "For a long period, its last days only",
            {"rates": ["EFFR", "SOFR"]} | daily,
            note,
        ),
        PlanStep(
            "nyfed_get_target_changes",
            "When the Fed raised or lowered its target, and the target as of `covers_to`",
            changes,
        ),
    )


def _debt(question: str) -> tuple[PlanStep, ...]:
    newest = PlanStep("treasury_get_debt", "The newest daily figures", {})
    asked = questions.dates(question)
    if asked and asked.unit != "year":
        if asked.unit == "day" and asked.first and asked.last:
            # No figure on weekends and holidays, so the days before come along.
            start = asked.first - timedelta(days=5)
            arguments = {"start": f"{start}", "end": f"{asked.last}"}
            purpose = (
                "The last business day up to the date asked for is the one to give"
            )
            return (PlanStep("treasury_get_debt", purpose, arguments),)
        when, note = DEBT.dates(question, "month")
        purpose = "The debt on the last day of each month"
        arguments = {"frequency": "month_end"} | when
        return (PlanStep("treasury_get_debt", purpose, arguments, note),)
    when, note = DEBT.dates(question, "year")
    yearly = PlanStep(
        "treasury_get_debt",
        "The total at the end of each fiscal year, in September. `start` and `end` "
        "reach back to 1789",
        {"frequency": "fiscal_year"} | when,
        note,
    )
    over = asked and asked.last and asked.last.year < fiscal_year(today())
    return (yearly,) if over else (newest, yearly)


def _budget_period(source: Source, question: str) -> tuple[dict[str, Any], str]:
    """`frequency`, `start` and `end` for a Treasury tool, by month or fiscal year."""
    if _within_a_year(question):
        when, note = source.dates(question, "month")
        return {"frequency": "month"} | when, note
    return source.dates(question, "year")


def _statement(purpose: str, categories: list[str], question: str) -> PlanStep:
    """The monthly statement. That of September holds the whole fiscal year."""
    # It comes out in the second week after the month.
    last_over = fiscal_year(today() - timedelta(days=20)) - 1
    arguments: dict[str, Any] = {"categories": categories} if categories else {}
    asked = questions.dates(question)
    if asked and asked.unit != "year" and asked.last:
        months, note = [write(asked.last, "month")], ""
    elif asked:
        when, note = STATEMENTS.years(question)
        years = when.get("years", [])
        months = [f"{year}-09" for year in years if year <= last_over]
        if years and years[-1] > last_over:
            note += (
                f" Fiscal {years[-1]} is not over. Without `months`, "
                "treasury_get_budget_breakdown gives its newest month and the year to "
                "date: say up to which month."
            )
    else:
        months, note = [f"{last_over}-09"], ""
    return PlanStep(
        "treasury_get_budget_breakdown",
        f"{purpose}. In a September, fiscal_year_to_date is the full fiscal year. "
        "Without `months` you get the newest month and the year so far",
        ({"months": months} if months else {}) | arguments,
        note.strip(),
    )


def _budget(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    lines = [
        name
        for words, name in (
            (r"\btariffs?\b|\bcustoms\b", "Customs Duties"),
            (r"(?<!corporate )\bincome tax", "Individual Income Taxes"),
        )
        if re.search(words, text)
    ]
    detail = _statement("Receipts by source and outlays by function", lines, question)
    when, note = _budget_period(BUDGET, question)
    total = PlanStep(
        "treasury_get_budget",
        "Receipts, outlays and the deficit, by fiscal year or month",
        when,
        note,
    )
    return (detail, total) if lines else (total, detail)


def _debt_interest(question: str) -> tuple[PlanStep, ...]:
    paid, note = _budget_period(INTEREST_PAID, question)
    rates, rates_note = DEBT_RATES.dates(question, "month")
    return (
        _statement(
            "Net interest, the figure the budget uses", ["Net Interest"], question
        ),
        PlanStep(
            "treasury_get_interest_expense",
            "Gross interest by fiscal year or month, with what is paid to trust funds",
            paid,
            note,
        ),
        PlanStep(
            "treasury_get_interest_rates",
            "The average rate paid on the debt",
            {"security": "Total Interest-bearing Debt"} | rates,
            rates_note,
        ),
    )


def _house_prices(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    states = questions.states_alone(question)
    monthly, _ = HOUSE_PRICES.dates(question, "month")
    quarterly, note = HOUSE_PRICES.dates(question, "quarter")
    nation = PlanStep(
        "fhfa_get_house_prices",
        "The monthly national index, FHFA's headline",
        {"places": ["USA"], "frequency": "monthly"} | monthly,
        note,
    )
    # A metro is found by its first city, without the state.
    cities = [city.name.split(",")[0] for city in questions.cities(question)]
    places = PlanStep(
        "fhfa_get_house_prices",
        "The quarterly index. In `places`, put the states or metros of the "
        "question; fhfa_search_places gives metro codes",
        {"places": [*cities, *states] or ["USA"]} | quarterly,
        note,
    )
    ranking: dict[str, Any] = {"level": "state"}
    asked = questions.dates(question)
    # A quarter comes out two months after it ends. Without one, the newest is ranked.
    out = asked and asked.last and asked.last + timedelta(days=60) <= today()
    if out and "end" in quarterly:
        ranking["period"] = quarterly["end"]
    if re.search(r"\b(?:cheap\w*|fell|fall\w*|drop\w*|declin\w*|lowest|least)\b", text):
        ranking["order"] = "lowest"
    if states:
        # Every state, so that those of the question are in it.
        ranking["limit"] = 51
    order = PlanStep(
        "fhfa_rank_house_prices",
        "Where prices rose the most. `order` lowest gives the opposite, and `level` "
        "metro ranks metros",
        ranking,
    )
    return (places, order) if states or cities else (nation, places, order)


def _infant_maternal(question: str) -> tuple[PlanStep, ...]:
    when, note = INFANT_RATES.dates(question, "month")
    return tuple(
        PlanStep(
            "cdc_get_infant_maternal_mortality",
            f"{kind.title()} mortality by month, for the nation",
            {"kind": kind} | when,
            note,
        )
        for kind in ("infant", "maternal")
    )


def _life_expectancy(question: str) -> tuple[PlanStep, ...]:
    states = questions.states_alone(question)
    words = r"\b(?:wom[ae]n|m[ae]n|males?|females?|sex|sexes|gender)\b"
    sexes = ["Both sexes", "Male", "Female"]
    by_sex = {"sexes": sexes} if re.search(words, question.lower()) else {}
    when, note = LIFE.dates(question, "year")
    nation = PlanStep(
        "cdc_get_life_expectancy",
        "Life expectancy at birth for the nation, by year: both sexes, men and women",
        when,
        note,
    )
    when, note = STATE_LIFE.dates(question, "year")
    by_state = PlanStep(
        "cdc_get_state_life_expectancy",
        "Life expectancy at birth by state, from highest to lowest. `states` takes full "
        "state names, and without it every state comes",
        # Every state when it asks which one leads, so that all are compared.
        ({"states": states} if states and not _asks_for_a_state(question) else {})
        | by_sex
        | when,
        note,
    )
    if states or _asks_for_a_state(question):
        return (by_state, nation)
    return (nation, by_state)


# How a question names a split of the adults of a state.
ADULTS_BY = (
    (r"wom[ae]n|m[ae]n|males?|females?|sex|sexes|gender", "sex"),
    (
        r"race|races|racial|ethnic\w*|black|white|hispanics?|latin[aox]s?|asians?",
        "race",
    ),
    (r"age|ages|older|younger|young|elderly|seniors?", "age"),
    (r"education|educated|college|graduates?", "education"),
    (r"income|incomes|rich|richer|poorer|low-income", "income"),
)


def _adult_health(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    asked = wording.health_measures(text) or ["poor_health"]
    by_state = [m for m in asked if m in health_measures.QUESTIONS]
    by_county = [m for m in asked if m in health_measures.COUNTY_CODES]
    counties, states = questions.counties(question), questions.states_alone(question)
    county_level = bool(counties) or questions.names_level(question, "county")
    when, note = STATE_HEALTH.dates(question, "year")
    if {"high_blood_pressure", "high_cholesterol"} & set(by_state) and when:
        note = f"{note} CDC asks about it in odd years only.".strip()
    adjusted = {"rate_type": "Age-adjusted"} if ADJUSTED.search(text) else {}
    text = ADJUSTED.sub(" ", text)
    group = next((g for p, g in ADULTS_BY if re.search(rf"\b(?:{p})\b", text)), None)

    if not states:
        # "Harris County, Texas" has the name of its state.
        named = [county.rpartition(", ")[2] for county in counties if ", " in county]
        states = list(dict.fromkeys(named))
    each = not states and questions.names_level(question, "state")
    each = each or _asks_for_a_state(question)
    where: dict[str, Any] = {"states": states} if states and not each else {}
    split: dict[str, Any] = {"by": group} if group else {}
    if not where and not each and not split and not adjusted:
        where = {"states": ["United States"]}
    state_steps = tuple(
        PlanStep(
            "cdc_get_state_health",
            "Percent of adults, from a telephone survey, with 95 percent intervals. "
            "Without `states` it lists every state from high to low. Its figure for "
            "the United States is the median state, not a national rate",
            {"measure": measure} | where | (split or adjusted) | when,
            note,
        )
        for measure in by_state
    )
    if not by_county:
        return state_steps
    places: dict[str, Any] = {"measures": by_county}
    if counties:
        places["geographies"] = counties
    elif county_level or states and not by_state:
        groups = [f"all counties in {state}" for state in states]
        # One group at a time.
        places["geographies"] = groups[:1] or ["all counties"]
        leads = questions.asks_which(question, "county") or SUPERLATIVE.search(text)
        if leads or not groups:
            places["rank_by"] = by_county[0]
            if LOW.search(text):
                places["lowest"] = True
    county_step = PlanStep(
        "cdc_get_county_health",
        "Percent of adults by county, or for the United States without `geographies`: "
        "estimates from a model, with 95 percent intervals",
        places | adjusted,
        "cdc_get_county_health has one year only, which its rows name, so it cannot show "
        "a change over time."
        if when or note
        else "",
    )
    if county_level and not (when or split) or not by_state:
        return (county_step,)
    if county_level:
        return (county_step, *state_steps)
    if states or each or when or split:
        return state_steps
    return (county_step, *state_steps)


def _asks_for_a_state(question: str) -> bool:
    by_state = r"\b(?:by|each|every|per|across|between|among) (?:the )?states?\b"
    return questions.asks_which(question, "state") or bool(
        re.search(by_state, question.lower())
    )


def _food_prices(question: str) -> tuple[PlanStep, ...]:
    when, note = FOOD_PRICES.span(question)
    return (
        PlanStep(
            "ers_get_food_prices",
            "Changes so far, and USDA's forecast for this year and next. `items` "
            "narrows it, such as eggs",
            when,
            note,
        ),
    )


# Words of a question -> the series whose total they name, as calc_ tools write it.
TOTALS = (
    (r"\bdebt\b", "treasury", "debt/total"),
    (r"\bdeficit\b", "treasury", "budget/deficit"),
    (r"\b(spend\w*|spent|outlays?)\b", "treasury", "budget/outlays"),
    (r"\b(receipts|revenue)\b", "treasury", "budget/receipts"),
)
CONSUMER_DEBT = re.compile(
    r"\b(consumer|household|credit card|student|loans?|mortgages?)\b"
)


def _per_person(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    if re.search(r"\bincomes?\b", text):
        return (_acs("Income per person, a survey estimate", ["B19301_001"], question),)
    # Other debts are not the government's.
    if CONSUMER_DEBT.search(text) or re.search(wording.FOOD_STAMPS, text):
        return ()
    source, series_id = next(
        ((source, name) for words, source, name in TOTALS if re.search(words, text)),
        ("", ""),
    )
    if not source:
        return ()
    when, note = PER_PERSON.years(question)
    # A total for the year, except the debt, which is an amount on a date.
    periods = [f"FY{year}" for year in when.get("years", [])][-MAX_PERIODS:]
    if periods and _within_a_year(question):
        periods = [PER_PERSON.dates(question, "month")[0].get("end", LATEST)]
    arguments: dict[str, Any] = {"source": source, "series_id": series_id}
    if periods or series_id != "debt/total":
        arguments["periods"] = periods or [LATEST]
    purpose = "The total divided by the population"
    return (PlanStep("calc_per_person", purpose, arguments, note),)


def _sum_of_places(question: str) -> tuple[PlanStep, ...]:
    """Poor people in several counties or states, the usual sum of ACS estimates."""
    counties = questions.counties(question)
    places = counties or questions.states_alone(question)
    if len(places) < 2 or not re.search(r"\b(poor|poverty)\b", question.lower()):
        return ()
    arguments: dict[str, Any] = {
        "variables": ["B17001_002"],
        "geographies": places,
        "of_variables": ["B17001_001"],
        # The 1-year estimates leave out counties under 65,000 people.
        "dataset": "5-year" if counties else "1-year",
    }
    when, note = ACS.years(question)
    if when:
        arguments["year"] = when["years"][-1]
    purpose = "People below the poverty line in all of them, and their share"
    return (PlanStep("calc_acs_total", purpose, arguments, note),)


def _real_minimum_wage(question: str) -> tuple[PlanStep, ...]:
    places = questions.states(question)
    when, note = (STATE_MINIMUMS if places else FEDERAL_MINIMUM).span(question)
    last = str(when.get("end_year") or (STATE_MINIMUMS.known if places else LATEST))
    # Without a year, since the last federal raise.
    first = str(when.get("start_year") or (2010 if places else "2009-07"))
    if first == last:
        last = str(STATE_MINIMUMS.known) if places else LATEST
    return tuple(
        PlanStep(
            "calc_real_values",
            "The minimum wage before and after inflation",
            {"source": "whd", "series_id": series, "periods": [first, last]},
            note,
        )
        for series in [f"history/{place}" for place in places[:3]] or ["federal"]
    )


def _real_wages(question: str) -> tuple[PlanStep, ...]:
    if re.search(wording.MINIMUM_WAGE, question.lower()):
        return _real_minimum_wage(question)
    if questions.survey_places(question) or not re.search(
        r"\b(wages?|pay|earnings|salar(y|ies))\b", question.lower()
    ):
        return ()
    unit: Unit = "month" if _within_a_year(question) else "year"
    when, note = HOURLY_EARNINGS.dates(question, unit)
    periods = list(dict.fromkeys(when.values())) or [str(REPORT_YEAR)]
    if len(periods) == 2 and re.search(rf"\b(?:than|in) {periods[0][:4]}\b", question):
        # "In June 2026 than in 2019" is against June 2019.
        periods[0] = periods[0][:4] + periods[1][4:]
    if len(periods) < 2:
        # "Than in 2019" is against now, and "in 2025" against the year before.
        base = "end" not in when or re.search(r"\bthan\b", question.lower())
        year, month = int(periods[0][:4]), periods[0][4:]
        if base or year == HOURLY_EARNINGS.first:
            periods.append(LATEST)
        else:
            periods.insert(0, f"{year - 1}{month}")
    return (
        PlanStep(
            "calc_real_values",
            "Average hourly earnings before and after inflation",
            {"source": "bls", "series_id": "CES0500000003", "periods": periods},
            note,
        ),
    )


# Maturities of the yields in H.15, by how a question writes them.
MATURITY = re.compile(
    r"\b(\d+|one|two|three|five|six|seven|ten|twenty|thirty)[- ](month|year)s?\b"
)
NUMBERS = {
    "one": 1, "two": 2, "three": 3, "five": 5, "six": 6, "seven": 7, "ten": 10,
    "twenty": 20, "thirty": 30,
}  # fmt: skip
MATURITIES = (
    *("M01", "M03", "M06"),
    *("Y01", "Y02", "Y03", "Y05", "Y07", "Y10", "Y20", "Y30"),
)
BANK_RATES = (
    (r"\bprime\b", "RIFSPBLP_N"),
    (r"\bdiscount (?:rate|window)\b", "RIFSRP_F02_N"),
)
# Kinds of rates that the map has no names for.
OTHER_RATES = (
    (r"\b(?:tips|real|indexed)\b", "10-year inflation-indexed Treasury yield"),
    (r"\bcommercial paper\b", "commercial paper"),
)


def _rates_when(
    title: str,
    names: list[str],
    daily: str,
    question: str,
    source: Source = MARKET_RATES,
) -> list[PlanStep]:
    """Rates now, or as averages of the months or years asked for.

    The letter of how often goes at the end of a name, or in place of its *.
    """

    def step(purpose: str, frequency: str, more: dict[str, Any], note: str) -> PlanStep:
        full = [name if "*" in name else f"{name}.*" for name in names]
        series = {"series_names": [name.replace("*", frequency) for name in full]}
        return PlanStep("frb_get_series", purpose, series | more, note)

    asked = questions.dates(question)
    when, note = source.span(question)
    if not asked or not when:
        history = "The same by month, for its history. Write .A for .M to get years"
        return [
            step(f"{title}, on the newest days", daily, {"latest": 5}, note),
            step(history, "M", {}, ""),
        ]
    if asked.unit == "day":
        purpose = f"{title}, by day. If the day has none, give the business day before"
        return [step(purpose, daily, when, note)]
    if asked.unit == "year" and asked.last:
        purpose = f"{title}, as averages of the year. Write .M for months"
        return [step(purpose, "A", when, note)]
    purpose = f"{title}, as averages of the month. Write .{daily} for days"
    return [step(purpose, "M", when, note)]


def _exchange_rates(question: str) -> tuple[PlanStep, ...]:
    names, absent = currencies.named(question, _countries)
    source = DOLLAR_INDEX if names == [currencies.BROAD_INDEX] else EXCHANGE_RATES
    steps = _rates_when(
        "Exchange rates or the dollar index. `units` says which currency is the unit",
        names or currencies.USUAL,
        "B",
        question,
        source,
    )
    # The bolivar has another name in the daily series.
    for step in steps:
        series = step.arguments["series_names"]
        series[:] = [name.replace(".B.VE", ".B.VES") for name in series]
        if any("nothing for" in step.note for step in steps):
            # Not the years of the question, which the series does not have.
            step.arguments.setdefault("start_year", source.first)
    if absent:
        steps[0] = steps[0]._replace(
            note=(
                f"The Board publishes no exchange rate for: {', '.join(absent)}. Say "
                f"so, and do not give another currency in its place. {steps[0].note}"
            ).strip()
        )
    return tuple(steps)


# What a question about wealth says -> an argument of the tool. The first that fits.
WEALTH_BY = (
    (r"\b(?:race|racial|black|white|hispanics?|latin[oax]s?)\b", "race"),
    (r"\b(?:generations?|millennials?|boomers?|gen (?:x|z))\b", "generation"),
    (r"\b(?:age|old|older|elderly|retirees|young|younger|under 40)\b", "age"),
    (r"\b(?:education|college|degrees?|graduates?)\b", "education"),
    (r"\bby income\b|\b(?:high|low|middle)\w*[- ]income\b|\bincome gr", "income"),
)
WEALTH_COMPONENTS = (
    (r"\bmortgages?\b", "home_mortgages"),
    (r"\bstocks?\b|(?<!home )\bequit(?:y|ies)\b", "stocks_and_mutual_funds"),
    (r"\bpensions?\b", "defined_benefit_pensions"),
    (r"\b(?:real estate|homes?|houses?|housing)\b", "real_estate"),
    (r"\b(?:debts?|liabilit(?:y|ies)|owe)\b", "liabilities"),
)


def _wealth(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    arguments: dict[str, Any] = {
        name: next((value for words, value in options if re.search(words, text)), usual)
        for name, options, usual in (
            ("by", WEALTH_BY, "wealth"),
            ("component", WEALTH_COMPONENTS, "net_worth"),
        )
    }
    when, note = WEALTH.span(question)
    return (
        PlanStep(
            "frb_get_wealth_distribution",
            "The level and share of each group of households, at the end of quarters",
            arguments | (when or {"latest": 5}),
            note,
        ),
    )


def _revised_jobs(question: str) -> tuple[PlanStep, ...]:
    """The number of jobs as earlier reports gave it, if the question asks for it."""
    if not re.search(wording.REVISED, question.lower()):
        return ()
    asked, published = questions.months(question)
    past = [month for month in asked if month < f"{today():%Y-%m}"]
    arguments: dict[str, Any] = {}
    note = ""
    if past and len(past) <= MAX_REVISED_MONTHS:
        arguments["months"] = past
    elif past:
        note = (
            f"phillyfed_get_payroll_revisions takes {MAX_REVISED_MONTHS} months at a "
            "time. Without `months` it gives the last six: repeat the call for the "
            "months you need."
        )
    elif len(published) == 1:
        arguments["as_of"] = published[0]
    return (
        PlanStep(
            "phillyfed_get_payroll_revisions",
            "National jobs added, as the first reports gave them and as revised",
            arguments,
            note,
        ),
    )


GDP_TERMS = ("gdp", "gross domestic product", "economic growth", "gnp")


def _revised_gdp(question: str) -> tuple[PlanStep, ...]:
    asked, _ = questions.months(question)
    past = sorted({f"{m[:4]}-Q{(int(m[5:]) + 2) // 3}" for m in asked})
    past = [q for q in past if q < f"{today().year}-Q{(today().month + 2) // 3}"]
    fits = 0 < len(past) <= MAX_REVISED_QUARTERS
    return (
        PlanStep(
            "phillyfed_get_gdp_revisions",
            "Real GDP growth, as BEA first estimated it and as revised",
            {"quarters": past} if fits else {},
            ""
            if fits or not past
            else f"phillyfed_get_gdp_revisions takes {MAX_REVISED_QUARTERS} quarters at "
            "a time. Without `quarters` it gives the last four: repeat the call for the "
            "quarters you need.",
        ),
    )


def _asks_for_revised_gdp(text: str) -> str:
    """The words that name GDP, if the question asks for an earlier estimate of it."""
    if not re.search(wording.REVISED, text):
        return ""
    named = rf"\b(?:{'|'.join(GDP_TERMS)})\b|{wording.THE_ECONOMY_GREW}"
    # On its own it is the economy's: jobs and people have the word before it.
    named += r"|(?<!population )(?<!job )(?<!jobs )\bgrowth rate\b"
    match = re.search(named, text)
    return match[0].strip() if match else ""


# BEA's national accounts, and the first year of each of its tables by state.
NATIONAL_ACCOUNTS = Source("bea_get_table", 1929)
STATE_GDP = Source("BEA's GDP by state", 1997)
STATE_INCOME = Source("BEA's personal income by state", 1929)
STATE_PRICES = Source("BEA's price levels by state", 2008)
STATE_SPENDING = Source("BEA's consumer spending by state", 1997)
CHECK_LINES = (
    "BEA can number the lines of a table again. Before giving a figure, check that the "
    "`label` in the result is what the question asks for."
)
NAMES_A_QUARTER = re.compile(r"\b(?:quarter(?:s|ly)?|q[1-4])\b")


def _bea_table(
    question: str,
    purpose: str,
    table: str,
    lines: tuple[int, ...],
    frequency: str = "",
    **more: Any,
) -> PlanStep:
    """For the years of the question, if any. A whole year has its own figure."""
    when, note = NATIONAL_ACCOUNTS.span(question)
    quarters = NAMES_A_QUARTER.search(question.lower()) or not when
    arguments: dict[str, Any] = {"table": table}
    if lines:
        arguments["lines"] = list(lines)
    arguments["frequency"] = frequency or ("Q" if quarters else "A")
    return PlanStep("bea_get_table", purpose, arguments | (when or more), note)


def _bea_states(question: str) -> dict[str, Any] | None:
    """The `states` of a question about states, or None if it is about the nation."""
    named = [s for s in questions.states_alone(question) if s != "Puerto Rico"]
    if named:
        return {"states": [*named, "US"]}
    every = questions.asks_which(question, "state") or questions.names_level(
        question, "state"
    )
    return {} if every else None


def _by_state(
    question: str,
    source: Source,
    purpose: str,
    table: str,
    line: int,
    **more: Any,
) -> PlanStep:
    when, note = source.span(question)
    arguments = {"table": table, "line": line, **(_bea_states(question) or {})}
    return PlanStep("bea_get_state_data", purpose, arguments | when | more, note)


def _gdp(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    grew = re.search(
        r"\b(?:gr[eo]w\w*|shr[aiu]nk\w*|contract\w*|expan\w+|fast\w*)", text
    )
    if _bea_states(question) is not None:
        purpose = "Growth of real GDP over the year, in percent"
        growth = [_by_state(question, STATE_GDP, purpose, "SAGDP11", 1)]
        if NAMES_A_QUARTER.search(text) or not questions.period(question):
            purpose = "Growth of real GDP in the quarter, in percent at an annual rate"
            growth.insert(0, _by_state(question, STATE_GDP, purpose, "SQGDP11", 1))
        purpose = "GDP in current dollars, by year"
        size = _by_state(question, STATE_GDP, purpose, "SAGDP2", 1)
        return (*growth, size) if grew else (size, *growth)
    if re.search(r"\bper (?:person|capita|head)\b", text):
        purpose = "GDP per person, among other amounts per person"
        return (_bea_table(question, purpose, "T70100", (), last_n=1),)
    pace = _bea_table(question, "Growth of real GDP, in percent", "T10101", (1,))
    size = _bea_table(question, "GDP in current dollars", "T10105", (1,))
    return (pace, size) if grew else (size, pace)


def _consumer_spending(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    if _bea_states(question) is not None:
        return tuple(
            _by_state(question, STATE_SPENDING, purpose, table, 1)
            for purpose, table in (
                ("Consumer spending, in current dollars", "SAPCE1"),
                ("Consumer spending per person, in current dollars", "SAPCE2"),
            )
        )
    spending = (
        _bea_table(question, "Growth of real consumer spending", "T10101", (2,)),
        _bea_table(question, "Consumer spending in current dollars", "T10105", (2,)),
    )
    if not re.search(r"\b(?:pce|prices?|inflation)\b", text):
        return spending
    prices = [
        _bea_table(
            question,
            "Change of the PCE price index: all items (line 1), and without food and "
            "energy, or core (line 25)",
            "T20307",
            (1, 25),
        )
    ]
    if not questions.period(question):
        monthly = _bea_table(
            question,
            "The PCE price index by month, all items and core, with enough months for "
            "a 12-month change",
            "T20804",
            (1, 25),
            "M",
            last_n=13,
        )
        prices.insert(0, monthly)
    asks_spending = re.search(r"\b(?:spend\w*|spent|consumption)\b", text)
    return (*prices, *spending) if asks_spending else tuple(prices)


def _personal_income(question: str) -> tuple[PlanStep, ...]:
    if _bea_states(question) is not None:
        return (
            _by_state(
                question,
                STATE_PRICES,
                "Real personal income, adjusted for national inflation and for the "
                "prices of each state, with its change over the year",
                "SARPI",
                1,
                percent_change=True,
            ),
            _by_state(
                question,
                STATE_INCOME,
                "Personal income in current dollars, with its change over the year",
                "SAINC1",
                1,
                percent_change=True,
            ),
            _by_state(
                question,
                STATE_INCOME,
                "Personal income per person, in current dollars",
                "SAINC1",
                3,
            ),
        )
    steps = [
        _bea_table(
            question,
            "Personal income (line 1), disposable income (line 27) and saving as a "
            "percentage of it (line 35)",
            "T20100",
            (1, 27, 35),
        )
    ]
    if not questions.period(question):
        purpose = "The same by month, which is what the headlines give"
        steps.append(_bea_table(question, purpose, "T20600", (), "M", last_n=2))
    return tuple(steps)


def _price_levels(question: str) -> tuple[PlanStep, ...]:
    return (
        _by_state(
            question,
            STATE_PRICES,
            "Regional price parities: the price level of each state, US = 100. Above "
            "100 is more expensive than the country",
            "SARPP",
            1,
        ),
    )


def _market_rates(question: str) -> tuple[PlanStep, ...]:
    text = question.lower()
    named = [
        f"{unit[0].upper()}{NUMBERS.get(number) or int(number):02}"
        for number, unit in MATURITY.findall(text)
    ]
    maturities = [m for m in MATURITIES if m in named] or ["M03", "Y02", "Y10", "Y30"]
    bank = [name for words, name in BANK_RATES if re.search(words, text)]
    others = [query for words, query in OTHER_RATES if re.search(words, text)]
    steps = []
    if bank:
        title = "The bank prime rate or the Fed's discount rate"
        steps += _rates_when(title, bank, "D", question)
    if not (bank or others) or re.search(r"\b(?:treasur|yield|bond)", text):
        steps += _rates_when(
            "The market yields of Treasury securities, by maturity",
            [f"RIFLGFC{maturity}_N" for maturity in maturities],
            "B",
            question,
        )
    purpose = "Finds the series of that kind, for frb_get_series"
    steps += [
        PlanStep("frb_search_series", purpose, {"query": query}) for query in others
    ]
    return tuple(steps)


TOPICS = (
    Topic(
        "Amounts per person",
        ("per person", "per capita", "per head", "each american", "per resident"),
        (),
        (
            (
                "Divide with calc_per_person, not by hand: it uses the population of "
                "the same year and cites both figures. For another total, give it that "
                "series as check_answer writes it."
            ),
            (
                "Do not divide median incomes or wages by people. The ACS publishes "
                "income per person, in B19301_001."
            ),
        ),
        _per_person,
    ),
    Topic(
        "Sums and shares of survey estimates",
        (
            "combined",
            "add up",
            "adds up",
            "added up",
            "added together",
            "put together",
            "taken together",
        ),
        (),
        (
            (
                "Add or divide ACS estimates with calc_acs_total, not by hand: it gives "
                "the margin of error of the result. census_search_acs finds the lines."
            ),
        ),
        _sum_of_places,
    ),
    Topic(
        "Real values, adjusted for inflation",
        (
            "real wage",
            "real pay",
            "real earnings",
            "real terms",
            "real hourly",
            "real average",
            "real salary",
            "real salaries",
            "constant dollars",
            "purchasing power",
            "buying power",
            "adjusted for inflation",
            "adjusting for inflation",
            "inflation-adjusted",
            "after inflation",
            "keep up with inflation",
            "kept up with inflation",
            "outpaced inflation",
            "outpace inflation",
            "beat inflation",
            "keep pace with inflation",
            "kept pace with inflation",
            "faster than inflation",
            "faster than prices",
        ),
        (),
        (
            (
                "Adjust with calc_real_values, not by hand, and say which price index "
                "and which dollars it used. For another series, give it that series as "
                "check_answer writes it."
            ),
            (
                "Average hourly earnings also move when the mix of jobs changes, as in "
                "2020, when many low-wage jobs were lost."
            ),
        ),
        _real_wages,
    ),
    Topic(
        "Consumer prices and inflation",
        ("inflation", "cpi", "consumer price", "cost of living", "price index"),
        (
            _series(
                "The all-items index, adjusted (CUSR0000SA0) and not adjusted "
                "(CUUR0000SA0) for season",
                "CUSR0000SA0",
                "CUUR0000SA0",
            ),
            _series(
                "The index without food and energy (core), adjusted and not adjusted",
                "CUSR0000SA0L1E",
                "CUUR0000SA0L1E",
            ),
        ),
        (
            (
                "These are index levels, not rates. Compute a one-month change from "
                "CUSR0000SA0 and a 12-month change from CUUR0000SA0, as BLS does in its "
                "headlines, and say it is computed. For core inflation, the same with "
                "CUSR0000SA0L1E and CUUR0000SA0L1E."
            ),
            # bls.gov/cpi/notices/2026/12m-changes-202610.htm, read 2026-12-22.
            (
                "BLS collected no prices in October 2025, so most October 2025 indexes "
                "and the October 2026 12-month changes that need them do not exist. Say "
                "so instead of estimating them."
            ),
        ),
        asks=said(wording.PRICES_ROSE),
    ),
    Topic(
        "Rents over time",
        (),
        (
            _series(
                "The consumer price index for rent, adjusted (CUSR0000SEHA) and not "
                "adjusted (CUUR0000SEHA) for season",
                "CUSR0000SEHA",
                "CUUR0000SEHA",
            ),
        ),
        (
            (
                "It is an index of what tenants pay, old and new leases together, so it "
                "moves later than the rents of new leases. It has no dollars: compute "
                "the percent change, and say it is computed."
            ),
        ),
        asks=said(wording.RENTS_ROSE),
    ),
    Topic(
        "Producer prices",
        ("producer price", "ppi", "wholesale price"),
        (
            _series(
                "The final-demand index, adjusted (WPSFD4) and not adjusted (WPUFD4)",
                "WPSFD4",
                "WPUFD4",
            ),
        ),
        (
            (
                "This is an index level, not a rate. Compute a one-month change from "
                "WPSFD4 and a 12-month change from WPUFD4, and say it is computed."
            ),
        ),
    ),
    Topic(
        "Industrial production and capacity utilization",
        (
            "industrial production",
            "industrial output",
            "industrial capacity",
            "factory output",
            "factory production",
            "manufacturing output",
            "manufacturing production",
            "mining output",
            "capacity utilization",
            "vehicle assembly",
            "vehicle assemblies",
            "vehicle production",
            "car production",
            "auto production",
            "g.17",
        ),
        (
            PlanStep(
                "frb_get_series",
                "Industrial production, total and manufacturing, and capacity "
                "utilization, all adjusted for season",
                {"series_names": ["IP.B50001.S", "IP.B00004.S", "CAPUTL.B50001.S"]},
            ),
            PlanStep(
                "frb_search_series",
                "The series of one industry or product. Replace the query",
                {"query": "motor vehicle assemblies"},
            ),
        ),
        (
            (
                "Production is an index, not a rate or a dollar amount. Compute percent "
                "changes from the adjusted index and say they are computed. Capacity "
                "utilization is a percent: give its change in percentage points."
            ),
            (
                "The Board revises recent months in each release, and longer spans once a "
                "year. Do not repeat a figure from an earlier release as if it stood."
            ),
        ),
        asks=said(wording.FACTORIES_MADE),
    ),
    Topic(
        "Household debt and late payments",
        (
            "household debt",
            "mortgage debt",
            "delinquency",
            "delinquencies",
            "delinquent",
            "heloc",
            "home equity line",
        ),
        (),
        (
            (
                "The dollars are not adjusted for inflation. For a comparison across "
                "years use calc_real_values, or say so."
            ),
            (
                "The figures come from credit reports. G.19 of the Federal Reserve Board "
                "(frb_get_series) measures consumer credit from other sources and "
                "without mortgages. Do not mix the two in a sum or a change."
            ),
            (
                "The share that is late now and the share that became late during a year "
                "are different measures. Say which one it is."
            ),
            debt_constants.PAUSED,
        ),
        _household_debt,
        asks=said(wording.HOUSEHOLD_DEBT),
        unless=wording.NOT_LATE_PAYMENTS,
    ),
    Topic(
        "Consumer credit",
        (
            "consumer credit",
            "consumer debt",
            "consumer borrowing",
            "credit card",
            "revolving credit",
            "nonrevolving credit",
            "student loan",
            "student debt",
            "auto loan",
            "car loan",
            "personal loan",
            "g.19",
        ),
        (
            PlanStep(
                "frb_get_series",
                "Consumer credit outstanding: total, revolving (mostly credit cards) "
                "and nonrevolving, adjusted for season",
                {"series_names": ["DTCTL.M", "DTCTLR.M", "DTCTLN.M"]},
            ),
            PlanStep(
                "frb_get_series",
                "Its growth, as an annual rate",
                {
                    "series_names": [
                        "DTCTL_@%A_BA.M",
                        "DTCTLR_@%A_BA.M",
                        "DTCTLN_@%A_BA.M",
                    ]
                },
            ),
            PlanStep(
                "frb_get_series",
                "Student loans, motor vehicle loans, and the interest rates on credit "
                "cards (all accounts, then those that pay interest), 60-month new car loans and personal loans",
                {
                    "series_names": [
                        "DTCTLNS_N.M",
                        "DTCTLNV_N.M",
                        "RIFSPBCICC_N.M",
                        "RIFSPBCICCI_N.M",
                        "RIFLPBCIANM60_N.M",
                        "RIFLPBCIPLM24_N.M",
                    ]
                },
            ),
        ),
        (
            (
                "Consumer credit leaves out mortgages and other loans secured by real "
                "estate, so it is not total household debt: nyfed_get_household_debt has "
                "that, and late payments, from credit reports. Do not mix the two "
                "sources in a sum or a change."
            ),
            (
                "For growth, use the Board's own percent-change series. It removes breaks "
                "in the data, which a change computed from the levels would count."
            ),
            (
                "Student loans, motor vehicle loans and interest rates come out once a "
                "quarter. Give the month of the figure."
            ),
        ),
    ),
    Topic(
        "Unemployment and participation",
        (
            "unemployment",
            "unemployed",
            "jobless",
            "joblessness",
            "labor force",
            "labour force",
            "participation rate",
        ),
        (
            _series(
                "The unemployment rate, adjusted (LNS14000000) and not adjusted "
                "(LNU04000000) for season",
                "LNS14000000",
                "LNU04000000",
            ),
            _series(
                "The labor force participation rate and the employment-population ratio",
                "LNS11300000",
                "LNS12300000",
            ),
        ),
        (
            "Say whether a rate is seasonally adjusted: the two versions differ.",
            (
                "State rates come from a different programme (LAUS) than the national "
                "rate, and the newest month is preliminary."
            ),
        ),
        _found("The same measure for the states in the question", search.local_series),
        by_county=_county(
            "Unemployment or the labor force of the county, from the Local Area "
            "Unemployment Statistics",
            search.county_unemployment_series,
        ),
        overall=True,
        unless=f"{wording.JOBLESS_CLAIMS}|{wording.WHO_GETS_BENEFITS}",
    ),
    Topic(
        "Weekly claims for unemployment insurance",
        (),
        (),
        (
            (
                "The headline is the seasonally adjusted initial claims of the nation. "
                "Name the week and the date of the release, and say that the newest week "
                "is an advance figure."
            ),
            (
                "State claims are not seasonally adjusted. Do not add them up for the "
                "nation, or put them in one series with the national figures."
            ),
            (
                "People who claim insurance are only part of the unemployed. The "
                "unemployment rate is from BLS."
            ),
        ),
        build=_claims,
        asks=said(wording.JOBLESS_CLAIMS),
        unless=wording.WHO_GETS_BENEFITS,
        takes=("state",),
    ),
    Topic(
        "Payroll jobs",
        (
            "payroll",
            "nonfarm",
            "employment",
            "jobs added",
            "add jobs",
            "job growth",
            "job",
            "hiring",
        ),
        (_series("Total nonfarm employment, in thousands", "CES0000000001"),),
        (
            (
                "The series is a level. Jobs added in a month is that month minus the one "
                "before."
            ),
            (
                "BLS revises recent months. Give the current figure, and do not repeat one "
                "from an earlier release as if it still stood."
            ),
        ),
        _revised_jobs,
        by_county=_county(
            "Jobs or establishments of the county, from the Quarterly Census of "
            "Employment and Wages",
            search.county_jobs_series,
            JOBS + ESTABLISHMENTS,
            lambda text: (
                "establishments"
                if re.search(r"\b(?:business(?:es)?|establishments?|firms?)\b", text)
                else "jobs"
            ),
        ),
        overall=True,
        asks=said(wording.WORK_IN_A_COUNTY),
    ),
    Topic(
        "Wages and hours",
        (
            "wage",
            "earnings",
            "earn",
            "hourly pay",
            "pay",
            "paid",
            "salary",
            "salaries",
            "hours worked",
            "occupation",
        ),
        (
            _series(
                "Average hourly earnings and weekly hours, private sector",
                "CES0500000003",
                "CES0500000002",
            ),
            _series(
                "The Employment Cost Index: what an hour of work costs employers, with "
                "benefits and the mix of jobs fixed. Adjusted (CIS) and not adjusted "
                "(CIU), which BLS uses for 12-month changes",
                "CIS1010000000000I",
                "CIU1010000000000I",
            ),
        ),
        (
            "These are in current dollars, not adjusted for inflation.",
            (
                "Wages by occupation (series starting with OE) are for May of the year "
                "shown, before tax, and leave out the self-employed. Say whether you "
                "give the median or the mean. Some occupations, such as teachers, have "
                "yearly wages only: the footnote of a missing value says why."
            ),
            (
                "For an occupation that no step names, call bls_search_series with it. "
                "BLS serves only the latest year of these wages, so do not claim a trend."
            ),
        ),
        _found("Wages of the occupation in the question", search.wage_series),
        by_county=_county(
            "Wages of the county, from the Quarterly Census of Employment and Wages. "
            "They are averages of all jobs, full-time and part-time",
            search.county_jobs_series,
            PAYROLL + WEEKLY_WAGE + ANNUAL_PAY,
            lambda text: (
                "annual_payroll"
                if re.search(r"\bpayrolls?\b|\btotal (?:wages|pay)\b", text)
                else "pay_per_job"
            ),
        ),
        overall=True,
        asks=lambda text: (
            said(wording.LABOR_COSTS)(text)
            or wording.pay_of_an_occupation(text)
            or said(wording.PAY_IN_A_COUNTY)(text)
        ),
        unless=wording.NOT_WAGES,
    ),
    Topic(
        "Job openings and quits",
        (
            "job opening",
            "jolts",
            "vacancy",
            "vacancies",
            "quit",
            "resignation",
            "hires",
            "layoff",
            "laid off",
            "job separation",
            "labor turnover",
            "job turnover",
        ),
        (
            _series(
                "Job openings, hires, quits and layoffs, in thousands",
                "JTS000000000000000JOL",
                "JTS000000000000000HIL",
                "JTS000000000000000QUL",
                "JTS000000000000000LDL",
            ),
        ),
        (
            (
                "Openings are counted on the last business day of the month; hires, "
                "quits and layoffs over the whole month. Say whether a figure is a level "
                "or a rate."
            ),
            search.STATE_TURNOVER_NOTE,
        ),
        _found(
            "The rates, or the industry or state in the question",
            search.turnover_series,
        ),
        asks=said(wording.COMPANIES_HIRE),
        unless=wording.VACANT_HOMES,
    ),
    Topic(
        "Household wealth by group",
        (
            "wealth",
            "net worth",
            "distributional financial accounts",
        ),
        (),
        (
            (
                "These are the Board's estimates from a survey taken every three years "
                "and the Financial Accounts. They are revised, and have no published "
                "margin of error. Give the quarter and the date of the release."
            ),
            (
                "Wealth is what people own minus what they owe, and not income. Say "
                "which one the figure is."
            ),
            (
                "A group's wealth divided by its households is an average, not what a "
                "typical household has. The median is in the Survey of Consumer "
                "Finances (https://www.federalreserve.gov/econres/scfindex.htm), which "
                "this server does not have."
            ),
        ),
        _wealth,
        asks=said(wording.WHO_OWNS),
        unless=wording.OTHER_WEALTH,
    ),
    Topic(
        "Money stock: M1, M2 and the monetary base",
        (
            "money supply",
            "money stock",
            "monetary base",
            "monetary aggregate",
            "currency in circulation",
            "cash in circulation",
            "m1",
            "m2",
            "h.6",
        ),
        (
            PlanStep(
                "frb_get_series",
                "The money stock, M2 and M1, adjusted for season, by month",
                {"series_names": ["M2.M", "M1.M"]},
            ),
            PlanStep(
                "frb_get_series",
                "Only if the question asks about them: currency held by the public, "
                "adjusted, and the monetary base, not adjusted",
                {"series_names": ["MCU.M", "RESMO14A_N.M"]},
            ),
        ),
        (
            (
                "M1 has counted savings deposits since May 2020, which raised it by "
                "trillions. Never compare M1 across that month. Use M2."
            ),
            (
                "These are averages of each month, in billions of current dollars. For "
                "growth, compute the percent change from the adjusted series, and say it "
                "is computed: the Board stopped publishing growth rates in 2021."
            ),
        ),
        asks=said(wording.MONEY_PRINTED),
        unless=wording.SQUARE_METERS,
    ),
    Topic(
        "Exchange rates and the dollar index",
        (
            "exchange rate",
            "foreign exchange",
            "dollar index",
            "euro",
            "yen",
            "peso",
            "yuan",
            "renminbi",
            "rupee",
            "sterling",
            "british pound",
            "canadian dollar",
            "australian dollar",
            "swiss franc",
            "korean won",
            "brazilian real",
            "bolivar",
            "ruble",
            "bitcoin",
            "h.10",
        ),
        (),
        (
            (
                "Read `units` first. The euro, the pound and the Australian and New "
                "Zealand dollars are in U.S. dollars per unit. All others are in units "
                "per U.S. dollar, so for them a higher rate is a stronger dollar."
            ),
            (
                "They are noon buying rates in New York, a reference. Nobody is offered "
                "them: a bank or a card gives another rate."
            ),
            (
                "Say whether a rate is for one day or an average of a month or year. "
                "Holidays have no rate, and the newest one is not today's."
            ),
        ),
        _exchange_rates,
        asks=said(wording.STRONG_DOLLAR),
    ),
    Topic(
        "Treasury yields and other market interest rates",
        (
            "treasury yield",
            "treasury rate",
            "treasury bill",
            "treasury note",
            "treasury bond",
            "bond yield",
            "bond rate",
            "government bond",
            "t-bill",
            "yield curve",
            "tips yield",
            "real yield",
            "prime rate",
            "discount rate",
            "discount window",
            "commercial paper",
            "h.15",
        ),
        (),
        (
            (
                "These are market yields: what buyers earn at that day's price. The "
                "average rate the government pays on its debt is another figure "
                "(treasury_get_interest_rates)."
            ),
            (
                "Say whether a rate is for one day or an average of a month or year, and "
                "give its date. The newest one is not today's."
            ),
            (
                "Give a change in percentage points, not in percent. The slope of the "
                "yield curve is one yield minus another on the same day; say it is "
                "computed."
            ),
            (
                "The series named RIFSGFS are Treasury bills quoted on a discount basis, "
                "which gives a lower number. Do not compare them with these yields."
            ),
        ),
        _market_rates,
        asks=said(wording.TREASURY_YIELDS),
    ),
    Topic(
        "Federal funds and overnight interest rates",
        (
            "interest rate",
            "federal funds",
            "fed funds",
            "fed rate",
            "policy rate",
            "target range",
            "rate cut",
            "rate hike",
            "cut rates",
            "raise rates",
            "raised rates",
            "monetary policy",
            "fomc",
            "effr",
            "obfr",
            "sofr",
            "bgcr",
            "tgcr",
            "repo rate",
            "overnight rate",
        ),
        (),
        (
            (
                "The target range is what the Fed sets. The effective rate (EFFR) is what "
                "banks paid each other that day. Say which one you give."
            ),
            (
                "The newest rate is for the business day before it was published. Give "
                "its date, and do not call it today's rate."
            ),
            (
                "A new target shows in these tools about two days after the Fed decides "
                "it. Say up to which day the figures go."
            ),
            (
                "Pass on the notice in provenance and the copyright line in the citation: "
                "the New York Fed requires both."
            ),
        ),
        _fed_rates,
        unless=wording.NOT_A_FED_RATE,
    ),
    Topic(
        "Productivity",
        ("productivity", "output per hour"),
        (_series("Nonfarm business labor productivity", "PRS85006092"),),
        (
            (
                "The values are percent changes from the previous quarter at an annual "
                "rate, not levels. PRS85006091 has the change from a year earlier."
            ),
        ),
    ),
    Topic(
        "Trade in goods",
        ("trade", "export", "import", "trading partner"),
        (),
        (
            (
                "Balance is exports minus imports, seen from the United States: negative "
                "is a U.S. deficit. Say whose deficit it is."
            ),
            (
                "The newest year is usually incomplete. Do not give it as an annual "
                "figure or compare it with a full year."
            ),
            "Goods only, in current dollars, not seasonally adjusted.",
        ),
        _trade,
        asks=wording.trade_with_a_country,
        unless=wording.IMPORT_DUTIES,
    ),
    Topic(
        "Duties and average tariff on imports",
        (),
        (),
        (
            (
                "The average duty rate is calculated on real imports, with those that "
                "enter free. It is not the legal rate of a product or the rate in force "
                "today: say which one you give."
            ),
            (
                "Calculated duty is an estimate, without antidumping and countervailing "
                "duties. Do not call it duty paid or collected."
            ),
            "There are no duties by product here. Say so if the question asks for them.",
        ),
        _import_duties,
        asks=wording.duties_on_a_country,
    ),
    Topic(
        "Trade by product with a partner",
        (),
        (),
        (
            (
                "Products are Census's end-use categories, by full year. They are not "
                "tariff codes: name the category as Census does."
            ),
        ),
        _products,
        asks=wording.products_with_a_country,
    ),
    Topic(
        "Household income",
        (
            "household income",
            "median income",
            "income inequality",
            "gini",
        ),
        (),
        (
            (
                "The two medians come from different surveys and differ. Give both, name "
                "the survey beside each, and never mix them in one comparison."
            ),
            (
                "Compare years within one table of the income report, whose dollars are "
                "adjusted to one year. Each ACS year is in its own dollars."
            ),
            (
                "For counties, Census recommends its SAIPE estimates "
                "(census_get_small_areas), which come from a model. They are a third "
                "median, in the dollars of each year."
            ),
        ),
        _household_income,
        asks=said(f"{wording.RICHER_PLACE}|{wording.HOW_RICH}"),
    ),
    Topic(
        "Poverty",
        ("poverty", "poverty rate", "poor people", "supplemental poverty measure"),
        (),
        (
            (
                "There are several measures. The official rate and the Supplemental "
                "Poverty Measure (SPM) come from the yearly poverty report, and the ACS "
                "rate from a larger survey. Name the measure beside each figure, and "
                "never compare one with another."
            ),
            (
                "The report is for the nation. For a state use the ACS, or the 3-year "
                "average of the report. calc_acs_total turns the ACS counts into a rate "
                "with its margin of error."
            ),
            (
                "For counties, Census recommends its SAIPE estimates "
                "(census_get_small_areas): every county, for single years since 2005. "
                "They come from a model and are a fourth measure. The ACS covers five "
                "years at a time for most counties."
            ),
            (
                "Compare rates, not numbers of poor people, unless the question asks for "
                "numbers. Say that one is higher, or rose, only if calc_difference_test "
                "finds it significant."
            ),
        ),
        _poverty,
        asks=said(wording.WHO_IS_POOR),
    ),
    Topic(
        "Health insurance",
        (
            "health insurance",
            "health coverage",
            "medicaid coverage",
            "without insurance",
        ),
        (),
        (
            (
                "In the yearly report, uninsured means without coverage for the whole "
                "calendar year. The ACS asks about the day of the interview. Name the "
                "survey, and never compare one with the other."
            ),
            "People can have several types of coverage, so the types do not add up.",
        ),
        _health_insurance,
        asks=said(wording.UNINSURED),
        unless=wording.UNINSURED_DEPOSITS,
    ),
    # Before the population, whose births and deaths run from July to June.
    Topic(
        "Births and fertility",
        (
            "birth",
            "birth rate",
            "born",
            "fertility",
            "teen birth",
            "teen pregnancy",
            "preterm",
            "premature",
            "cesarean",
            "c-section",
            "low birthweight",
        ),
        (),
        (
            (
                "The counts stop well before the rates do. Say which month a count is "
                "for, and do not present it as current. For newer births by state, "
                "census_get_population has yearly ones, from July to June."
            ),
            "These are provisional figures. Say so.",
        ),
        _births,
        unless=wording.BORN_ABROAD,
    ),
    Topic(
        "Deaths and causes of death",
        (
            "death",
            "death rate",
            "die",
            "died",
            "mortality",
            "cause of death",
            "causes of death",
            "heart disease",
            "cancer",
            "covid",
            "overdose",
            "drug overdose",
            "suicide",
            "homicide",
            "gun death",
        ),
        (),
        (
            "All but the 1999 to 2017 figures are provisional. Say so.",
            (
                "Compare places and years with the rates adjusted for age, not with the "
                "number of deaths."
            ),
            "Do not add causes: some deaths are counted under two of them.",
        ),
        _deaths,
        asks=said(wording.KILLED),
        unless=f"{wording.DIED_IN_TRAFFIC}|{wording.SINCE_COVID}",
    ),
    Topic(
        "Population and origin",
        (
            "population",
            "births",
            "deaths",
            "migration",
            "people live",
            "demographic",
            "ancestry",
            "descent",
            "origin",
            "hispanic",
            "latino",
            "latina",
            "immigrant",
            "foreign-born",
            "diaspora",
            # "Dominican" alone is most often the Dominican Republic.
            *(name for name in questions.ORIGINS if name != "dominican"),
        ),
        (),
        (
            (
                "census_get_population is the official count between censuses, from "
                "2020 on, and has no margin of error. Take a change from one vintage: "
                "never subtract figures of two vintages, or of it and the ACS."
            ),
            (
                "ACS figures are survey estimates. Before saying one grew or fell, run "
                "calc_difference_test with both estimates and margins of error, and "
                "report the change only if it is significant."
            ),
            (
                "Hispanic origin is how people identify themselves, wherever they were "
                "born. It is not the number of immigrants from that country."
            ),
        ),
        _population,
        asks=said(
            f"{wording.GAINED_PEOPLE}|{wording.CROSSED_THE_BORDER}|{wording.BORN_ABROAD}"
            f"|{wording.HOW_MANY_PEOPLE}"
        ),
        unless=f"{wording.HOW_LONG_WE_LIVE}|{wording.DIED_IN_TRAFFIC}"
        f"|{wording.NEW_CITIZENS}"
        f"|{wording.STOPPED_AT_THE_BORDER}|{wording.SENT_OUT}"
        f"|{wording.GIVEN_REFUGE}",
    ),
    Topic(
        "Moves between states, from tax returns",
        (
            "migration",
            "state-to-state",
            "moving to",
            "moving from",
            "moving out",
            "moved from",
            "moved out",
            "people moving",
            "people moved",
            "people move",
            "people leaving",
            "people leave",
        ),
        (),
        (
            (
                "The IRS counts people on tax returns filed two years in a row, not all "
                "movers. Its figures differ from the Census estimates of domestic "
                "migration: name the source and never mix the two."
            ),
            (
                "Income is what movers reported after the move. Do not call it income "
                "that one state lost or another gained."
            ),
            (
                "The counts from 2011-2012 to 2017-2018 jump for reasons other than real "
                "moves. Do not describe a trend that uses them."
            ),
            (
                "2023-2024 compares the returns filed in 2023 and in 2024. Give both "
                "years, not one."
            ),
        ),
        _moves,
        asks=said(f"{wording.LEFT_A_STATE}|{wording.TAXPAYERS_WHO_MOVED}"),
        unless=wording.CROSSED_THE_BORDER,
    ),
    Topic(
        "National debt",
        (
            "national debt",
            "federal debt",
            "public debt",
            "government debt",
            "us debt",
            "treasury debt",
            "debt limit",
            "debt ceiling",
            "debt held by the public",
            "government owe",
        ),
        (),
        (
            (
                "Say which debt it is. The total includes what the government owes its "
                "own trust funds; debt held by the public does not."
            ),
            (
                "The debt limit applies to a slightly different amount, which these "
                "tools do not have."
            ),
        ),
        _debt,
        asks=said(wording.WE_OWE),
    ),
    Topic(
        "Federal budget: receipts, spending and the deficit",
        (
            "deficit",
            "budget surplus",
            "federal budget",
            "federal spending",
            "government spending",
            "government spend",
            "federal outlay",
            "federal revenue",
            "government revenue",
            "tax revenue",
            "tariff revenue",
            "income tax",
            "corporate tax",
        ),
        (),
        (
            "This is the federal budget deficit, not the trade deficit.",
            (
                "Fiscal years run from October to September. Do not compare a year that "
                "is not over with a full one."
            ),
        ),
        _budget,
        asks=said(wording.TARIFFS_COLLECTED),
        unless=wording.SPENT_ON_FOOD_STAMPS,
    ),
    Topic(
        "Income and tax on tax returns, by state",
        (
            "adjusted gross income",
            "agi",
            "tax return",
            "irs",
            "taxpayer",
            "tax filer",
            "federal income tax",
            "income tax",
            "millionaire",
            "average tax rate",
        ),
        (),
        (
            (
                "These are tax returns, not households, and many people do not file. "
                "For household income use the Census figures instead."
            ),
            (
                "Averages here are means, which very high incomes raise. The IRS file "
                "has no median."
            ),
            (
                "The amounts are for a tax year. The Treasury's receipts are for a "
                "fiscal year and count money when it is paid, so the two do not match."
            ),
        ),
        _tax_returns,
        asks=said(wording.TAXES_FILED),
        unless=wording.TAXPAYERS_WHO_MOVED,
    ),
    Topic(
        "Federal contracts, grants and aid",
        (
            "federal contract",
            "government contract",
            "defense contract",
            "federal contractor",
            "contractor",
            "federal grant",
            "government grant",
            "grant",
            "federal award",
            "federal money",
            "federal fund to",
            # The budget topic above has these too, and comes first.
            "federal spending",
            "government spending",
            "government spend",
            "foreign aid",
            "foreign assistance",
            "aid to",
            "usaid",
            "usaspending",
        ),
        (),
        (
            (
                "These are obligations, not outlays. For what the government spent in "
                "total or by function, use treasury_get_budget."
            ),
            (
                "No tool here ranks companies. usaspending_rank_awards orders agencies, "
                "places and industries: do not present that as the largest contractors."
            ),
            (
                "Say whether a place is where the money is used or where the recipient "
                "is: the two totals can differ widely."
            ),
            (
                "Awards in a foreign country are not the same as foreign aid. They "
                "include Social Security paid to people who live there, embassy costs "
                "and military contracts, so name the agencies. ForeignAssistance.gov has "
                "the official aid totals."
            ),
        ),
        _awards,
        asks=lambda text: (
            said(wording.CONTRACTS_AWARDED)(text) or wording.aid_to_a_country(text)
        ),
        unless=wording.SPENT_ON_FOOD_STAMPS,
    ),
    Topic(
        "Interest on the national debt",
        (
            "interest on the debt",
            "interest on the national debt",
            "interest on the federal debt",
            "interest on its debt",
            "rate on the debt",
            "rate on the national debt",
            "rate on the federal debt",
            "interest payment",
            "interest expense",
            "net interest",
            "debt service",
        ),
        (),
        (
            "Net and gross interest differ by hundreds of billions. Say which one it is.",
        ),
        _debt_interest,
        asks=said(wording.INTEREST_THE_US_PAYS),
    ),
    Topic(
        "Retail sales",
        (
            "retail sale",
            "retail spending",
            "retail and food services",
            "store sale",
            "restaurant sale",
            "online sale",
            "online purchase",
            "online shopping",
            "e-commerce",
        ),
        (
            _indicators(
                "Total retail and food services sales and their monthly percent "
                "change, adjusted for season. census_search_indicators finds one kind "
                "of store",
                "MARTS/44X72/SM/US/SA",
                "MARTS/44X72/MPCSM/US/SA",
            ),
        ),
        (
            (
                "Sales are in millions of dollars and are not adjusted for prices, so "
                "part of a rise is inflation. The newest month is an advance estimate."
            ),
            (
                "Use the adjusted series (SA) to compare months. Never mix SA and NSA "
                "in one change."
            ),
        ),
        asks=said(wording.SHOPPERS_SPENT),
    ),
    Topic(
        "Home building: permits, starts and completions",
        (
            "housing start",
            "building permit",
            "housing permit",
            "housing completion",
            "homebuilding",
            "home building",
            "home construction",
            "housing construction",
            "residential construction",
            "homes built",
            "houses built",
            "housing units built",
            "homes being built",
            "houses being built",
        ),
        (
            _indicators(
                "Units started, authorized by permits and completed, in thousands, at "
                "annual rates. SINGLE in place of TOTAL gives single-family homes",
                "RESCONST/ASTARTS/TOTAL/US/SA",
                "RESCONST/APERMITS/TOTAL/US/SA",
                "RESCONST/ACOMPLETIONS/TOTAL/US/SA",
            ),
        ),
        (
            (
                "The adjusted figures are annual rates: the month's pace kept up for a "
                "year. The homes started in the month itself are in the NSA series, "
                "RESCONST/STARTS/TOTAL/US/NSA."
            ),
            (
                "Census revises building permits a few days after the release, so they can "
                "differ from the press release."
            ),
            (
                "These have regions but no states. Monthly changes are often within the "
                "sampling error, so give it with them."
            ),
        ),
        asks=said(wording.HOMES_STARTED),
    ),
    Topic(
        "Sales and prices of new homes",
        (
            "new home sale",
            "new house sale",
            "new residential sale",
            "home sale",
            "house sale",
            "homes sold",
            "houses sold",
            "homes are sold",
            "homes were sold",
            "new home inventory",
            "months' supply",
            "months supply",
        ),
        (
            _indicators(
                "New houses sold, at an annual rate and in the month itself (not adjusted), "
                "and for sale; months' supply; and the median and average price. NO, MW, "
                "SO or WE in place of US gives a region of the sales",
                "RESSALES/ASOLD/TOTAL/US/SA",
                "RESSALES/SOLD/TOTAL/US/NSA",
                "RESSALES/FORSALE/TOTAL/US/SA",
                "RESSALES/FORSALE/MONSUP/US/SA",
                "RESSALES/SOLD/MEDIAN/US/NSA",
                "RESSALES/SOLD/AVERAG/US/NSA",
            ),
        ),
        (
            (
                "These are new houses only. Existing homes, which had an owner before, are "
                "counted by the National Association of Realtors and are not here: never "
                "call this figure 'home sales'. Nor are they housing starts, which also "
                "count homes that are not for sale."
            ),
            (
                "The adjusted sales are an annual rate: the month's pace kept up for a year. "
                "For the sales of a whole year, add the months of the unadjusted series."
            ),
            (
                "Monthly changes are often within the margin of error, and Census revises "
                "each month in the next three releases. Say so."
            ),
        ),
        asks=said(wording.NEW_HOMES_SOLD),
        unless=wording.OTHER_HOME_SALES,
    ),
    Topic(
        "Business applications and formations",
        (
            "business application",
            "business formation",
            "business creation",
            "new business",
            "new company",
            "new companies",
            "startup",
            "start-up",
            "employer identification number",
            "entrepreneur",
            "entrepreneurship",
        ),
        (),
        (
            (
                "An application for a tax number (EIN) is not a business that opened, and "
                "most are not of the high-propensity kind. Say 'applications'."
            ),
            (
                "High-propensity applications are part of all applications: do not add "
                "them. Business formations are dated in the month of the application, and "
                "the newest are projections."
            ),
            "Business closures are not here.",
        ),
        _business_applications,
        asks=said(wording.BUSINESSES_STARTED),
    ),
    Topic(
        "Construction spending",
        (
            "construction spending",
            "spending on construction",
            "spent on construction",
            "construction put in place",
            "construction outlay",
            "factory construction",
            "highway construction",
        ),
        (
            _indicators(
                "Total, residential and nonresidential, in millions of dollars at "
                "annual rates. V in place of T gives private and P public spending",
                "VIP/AXXXX/T/US/SA",
                "VIP/A00XX/T/US/SA",
                "VIP/ANRXX/T/US/SA",
            ),
            _indicators(
                "The monthly percent change of the total",
                "VIP/XXXX/MPCT/US/SA",
            ),
        ),
        (
            (
                "The adjusted dollar figures are annual rates, not the month's spending, "
                "and are not adjusted for prices. The newest month is preliminary."
            ),
        ),
    ),
    Topic(
        "Homeownership and vacant homes",
        (
            "homeownership",
            "homeowner",
            "vacancy rate",
            "rental vacancy",
            "vacant home",
            "vacant house",
            "vacant housing",
        ),
        (),
        (
            (
                "The homeownership rate is the share of occupied homes whose owner lives in "
                "them, not the share of people who own one."
            ),
        ),
        _homeownership,
        asks=said(wording.OWN_A_HOME),
    ),
    Topic(
        "House prices",
        (
            "house price",
            "home price",
            "housing price",
            "price of a house",
            "price of a home",
            "price of houses",
            "price of homes",
            "home value",
            "house value",
            "housing market",
            "real estate",
            "hpi",
            "fhfa",
        ),
        (),
        (
            (
                "The index measures how prices changed, not what a house costs. It has "
                "no average or median price: do not turn it into dollars."
            ),
            (
                "Name the index. Purchase-only is the headline; all-transactions "
                "includes appraisals and is not seasonally adjusted, so the two differ."
            ),
        ),
        _house_prices,
        takes=("state", "city"),
        # "Denied a loan to buy a house" is about the loan.
        asks=lambda text: (
            "" if re.search(wording.A_LOAN, text) else said(wording.HOME_COSTS)(text)
        ),
    ),
    Topic(
        "Infant and maternal mortality",
        (
            "infant mortality",
            "infant death",
            "baby death",
            "neonatal",
            "sids",
            "maternal mortality",
            "maternal death",
            "childbirth",
            "mothers die",
            "infants die",
            "babies die",
            "first birthday",
        ),
        (),
        ("These are provisional figures. Say so.",),
        _infant_maternal,
    ),
    Topic(
        "Life expectancy",
        ("life expectancy",),
        (),
        (
            (
                "Life expectancy at birth describes the death rates of one year. Do not "
                "present it as how long someone alive today will live."
            ),
            (
                "This server has it at birth only, for the nation and the states, by "
                "sex. If the question asks for another age, a race, a county or another "
                "country, say that it is missing."
            ),
        ),
        _life_expectancy,
        asks=said(wording.HOW_LONG_WE_LIVE),
    ),
    Topic(
        "Health of adults: obesity, smoking and chronic conditions",
        (
            "obesity",
            "obese",
            "smoker",
            "smoking rate",
            "vaping",
            "hypertension",
            "high blood pressure",
            "poor health",
        ),
        (),
        (
            (
                "They are what adults say of themselves in a survey, by phone. Name the "
                "source, say whether the figure is crude or adjusted for age, and give "
                "its interval."
            ),
            (
                "Do not use the county figures, which come from a model, to judge a "
                "local program or to follow a county over time."
            ),
            health_measures.MEASURED_OBESITY,
        ),
        _adult_health,
        asks=wording.adult_health,
        unless=f"{wording.CHILD_HEALTH}|{wording.ECONOMIC_DEPRESSION}",
    ),
    Topic(
        "Green cards and naturalizations",
        (
            "green card",
            "permanent resident",
            "permanent residence",
            "permanent residency",
            "naturalization",
            "naturalized",
            "naturalize",
            "new citizen",
            "became citizens",
            "become citizens",
            "us citizenship",
            "immigration",
        ),
        (),
        (
            (
                "These count people who got the status in a fiscal year, by country of "
                "birth. For how many immigrants live in the US, use the ACS."
            ),
            (
                "The newest figures are for fiscal 2024. Say so if the question asks "
                "about a later year, and do not estimate it."
            ),
        ),
        _immigration,
        asks=said(wording.NEW_CITIZENS),
    ),
    Topic(
        "Border encounters",
        (
            "border encounter",
            "encounter",
            "apprehension",
            "border patrol",
            "border crossing",
            "crossed the border",
            "cross the border",
            "illegal crossing",
            "southwest border",
            "southern border",
            "northern border",
            "mexican border",
            "mexico border",
            "canadian border",
            "canada border",
            "migrant",
            "title 42",
            "cbp",
        ),
        (),
        (
            (
                "An encounter is an event, not a person, and not an entry into the "
                "country. Do not call the figure a number of migrants."
            ),
            (
                "The newest fiscal year is usually incomplete. Compare it with "
                "same_months_year_earlier, never with a full year."
            ),
        ),
        _encounters,
        asks=said(wording.STOPPED_AT_THE_BORDER),
    ),
    Topic(
        "Refugees and asylum",
        (
            "refugee",
            "refugee arrival",
            "refugee admission",
            "resettled",
            "asylum",
            "asylee",
            "asylum seeker",
            "granted asylum",
        ),
        (),
        (
            (
                "Refugees apply from outside the US; people granted asylum apply in "
                "the US or on arriving. Do not mix the two."
            ),
            (
                "The figures count people who arrived as refugees or were granted "
                "asylum in a fiscal year. They are not applications, pending cases, "
                "approval rates, or how many live in the US: say so if asked."
            ),
            (
                "The newest figures are for fiscal 2024. Say so if the question asks "
                "about a later year, and do not estimate it."
            ),
        ),
        _protection,
        asks=said(wording.GIVEN_REFUGE),
    ),
    Topic(
        "Deportations: removals and returns",
        (
            "deportation",
            "deported",
            "deport",
            "deporting",
            "deportee",
            "repatriation",
            "immigration enforcement",
            "ice removal",
            "removals and returns",
            "voluntary departure",
        ),
        (),
        (
            (
                "'Deportation' usually means removals, which are based on an order. "
                "Returns are not, and Title 42 expulsions are neither. Name the kind "
                "with each figure, and do not add them without saying so."
            ),
            (
                "They count events, not people. ICE and CBP publish other counts, "
                "which do not match these."
            ),
            (
                "Figures after fiscal 2023 are preliminary and end in November 2024. "
                "DHS has not published later ones there: say so, and do not take a "
                "number from memory or the news."
            ),
        ),
        _removals,
        asks=said(wording.SENT_OUT),
    ),
    Topic(
        "Disasters and federal disaster aid",
        (
            "disaster",
            "fema",
            "fema pay",
            "fema paid",
            "fema aid",
            "disaster aid",
            "disaster relief",
            "hurricane",
            "tropical storm",
            "wildfire",
            "tornado",
            "tornadoes",
            "flood",
            "flooding",
            "earthquake",
            "emergency declaration",
            "hazard mitigation",
        ),
        (),
        (
            (
                "The amounts are FEMA's aid to date for the disasters declared in each "
                "year. They are not the damage caused, nor all federal aid."
            ),
            (
                "Count declarations, not events: a storm has one in each state it hit. A "
                "year not over, or one with COVID-19 (2020), does not compare with others."
            ),
            "FEMA requires the notice in provenance: pass it on with the figures.",
        ),
        _disasters,
    ),
    Topic(
        "Bank failures",
        (
            "bank failure",
            "failed bank",
            "bank fail",
            "bank failed",
            "banks failed",
            "banks have failed",
            "how many banks failed",
            "bank collapse",
            "bank collapsed",
            "banks collapsed",
            "bank closure",
            "banking crisis",
            "bank run",
            "savings and loan crisis",
            "silicon valley bank",
        ),
        (),
        (
            (
                "Say whether you count failures only, or also banks that got assistance "
                "and stayed open (include_assistance)."
            ),
            "The loss is an estimate of what the insurance fund lost, not depositors.",
        ),
        _bank_failures,
        asks=said(wording.BANKS_FAILED),
    ),
    Topic(
        "Banks: number, size and profits",
        (
            "number of banks",
            "how many banks",
            "largest bank",
            "biggest bank",
            "banking industry",
            "banking sector",
            "banking system",
            "commercial bank",
            "savings institution",
            "bank asset",
            "bank profit",
            "bank earnings",
            "bank loan",
            "uninsured deposit",
            "fdic",
        ),
        (),
        (
            (
                "FDIC's figures are for banks, not for the holding companies that own "
                "them. JPMorgan Chase & Co. is larger than JPMorgan Chase Bank."
            ),
            (
                "A state's total covers the banks with their head office there, with all "
                "their business elsewhere. It is not the banking done in the state."
            ),
        ),
        _banks,
        asks=said(f"{wording.NAMED_BANK}|{wording.BANKS_EARNED}"),
    ),
    Topic(
        "Bank deposits and branches by place",
        ("bank deposit", "bank branch", "bank branches", "local bank"),
        (),
        (
            (
                "Banks choose the office where they book deposits, so a place with a "
                "large head office shows more than its people have saved."
            ),
        ),
        _bank_deposits,
        asks=said(f"{wording.BRANCHES_CLOSED}|{wording.BANKS_OF_A_PLACE}"),
    ),
    Topic(
        "Home loans: applications, loans made and denials",
        (
            "hmda",
            "home mortgage disclosure act",
            "mortgage lending",
            "mortgage lender",
            "mortgage application",
            "mortgage applicant",
            "mortgage denial",
            "mortgage approval",
            "mortgage origination",
            "mortgage borrower",
            "denial rate",
            "homebuyer",
            "home buyer",
            "home loan",
            "home lending",
            "redlining",
        ),
        (),
        (
            (
                "Say what a denial rate is a share of: the applications lenders decided "
                "on, without those withdrawn or incomplete."
            ),
            (
                "A gap between racial or other groups does not account for income, debt "
                "or credit score. Do not present it as proof of discrimination."
            ),
            (
                "The figures are yearly, from 2018, and leave out the smallest lenders. "
                "They have no interest rates."
            ),
        ),
        build=_home_loans,
        asks=said(wording.HOME_LOANS),
        takes=("state",),
    ),
    Topic(
        "Election campaigns: money raised, spent and left",
        (
            "campaign finance",
            "campaign fund",
            "campaign money",
            "campaign contribution",
            "campaign donation",
            "campaign spending",
            "political contribution",
            "political donation",
            "political action committee",
            "super pac",
            "fec",
            "federal election commission",
            "democratic national committee",
            "republican national committee",
            "dnc",
            "rnc",
            "dccc",
            "nrcc",
            "dscc",
            "nrsc",
        ),
        (),
        (
            NO_TRAINING,
            (
                "Say that the figures cover two years, and the day they run to. A "
                "campaign for president lasts up to four years and one for the Senate "
                "six: for all of it, ask for each two years."
            ),
            (
                "Money of a campaign whose committee became a PAC is in `linked_pacs`, "
                "not in `candidates`. Give both, and do not rank without it. Spending by "
                "super PACs and other outside groups is in neither."
            ),
            (
                "There is no total here for a whole party or election, and nothing on "
                "who the donors are. Report the figures without comment on anyone."
            ),
        ),
        build=_campaign_money,
        asks=said(wording.CAMPAIGN_MONEY),
        takes=("state",),
    ),
    Topic(
        "Credit unions: number, members, size and profits",
        ("credit union", "ncua"),
        (),
        (
            (
                "The totals cover federally insured credit unions, as NCUA's summaries "
                "do. Credit unions are not banks, and the FDIC tools leave them out."
            ),
            (
                "Net income adds up from January 1. Compare the same quarter of two "
                "years, or give the annual rate."
            ),
            (
                "The number falls as credit unions merge, so do not call the difference "
                "failures. This server has no list of failed ones."
            ),
            (
                "A state's total has all the members and assets of the credit unions "
                "counted there, wherever the members live."
            ),
        ),
        _credit_unions,
        asks=said(wording.NAMED_CREDIT_UNION),
    ),
    Topic(
        "Food prices",
        (
            "food price",
            "food inflation",
            "food cost",
            "cost of food",
            "price of food",
            "grocery",
            "groceries",
            "restaurant price",
            "eating out",
            "egg price",
            "price of eggs",
            "beef price",
            "price of beef",
            "meat price",
            "milk price",
            "price of milk",
        ),
        (),
        (
            (
                "A forecast is not a published price. Give its interval, and do not "
                "mix the 12-month change with the change in the yearly average."
            ),
            (
                "These are changes in percent. For what a dozen eggs or a gallon of milk "
                "costs in dollars, say that this server has no figure: BLS publishes "
                "average prices."
            ),
        ),
        _food_prices,
    ),
    Topic(
        "Farm income, sales, costs and subsidies",
        (
            "farm",
            "farmer",
            "farming",
            "agriculture",
            "agricultural",
            "crop",
            "livestock",
        ),
        (),
        (
            (
                "Net farm income and net cash income differ. Name the one you give, "
                "and say which years are forecasts."
            ),
            "These are dollars, not tons, acres or numbers of farms.",
        ),
        build=_farm,
    ),
    Topic(
        "Food insecurity and hunger",
        (
            "food insecurity",
            "food insecure",
            "food security",
            "hunger",
            "hungry",
            "not enough food",
        ),
        (),
        (
            (
                "USDA ended this report: 2024 is the last year. Do not present it as "
                "today's figure."
            ),
            "State figures average three years. The national figure is for one year.",
        ),
        build=_food_security,
        asks=said(wording.CANNOT_AFFORD_FOOD),
    ),
    Topic(
        "SNAP (food stamps): people, benefits and cost",
        (
            "snap",
            "food stamp",
            "ebt",
            "food assistance",
            "nutrition assistance",
            "supplemental nutrition assistance program",
        ),
        (),
        (
            (
                "Say whether the figure is for a month or a fiscal year, which starts "
                "in October. A year's people are the average of its months."
            ),
            (
                "Benefits are most of the cost, not all of it. The total also has "
                "administration."
            ),
            "Puerto Rico has a program of its own, and SNAP figures leave it out.",
        ),
        build=_snap,
        unless=wording.NOT_FOOD_STAMPS,
        takes=("state",),
    ),
    Topic(
        "Minimum wage: federal, by state, past, and of tipped workers",
        ("minimum wage",),
        (),
        (
            (
                "It is the legal minimum, not what people earn, and it is information, "
                "not legal advice. Say on what date the Department of Labor updated "
                "its page: many states change their rate on January 1."
            ),
            (
                "Where a state has no law or a lower rate, the federal minimum applies "
                "to most workers. Give that one too."
            ),
            (
                "Some states have several rates, by region or size of employer. Cities "
                "and counties can have a higher one, which no tool here has."
            ),
        ),
        build=_minimum_wage,
        asks=said(f"{wording.MINIMUM_WAGE}|{wording.TIPPED_PAY}"),
        takes=("state",),
    ),
    Topic(
        "Deaths in traffic crashes",
        (),
        (),
        (
            (
                "The figures are those of the National Highway Traffic Safety "
                "Administration (NHTSA), collected by BTS. Name both."
            ),
            (
                "The newest quarters are projections that NHTSA revises. Say so, and "
                "do not give the sum of a part of a year as the year."
            ),
            "States, causes such as alcohol, and types of road user are at NHTSA only.",
        ),
        build=_traffic_deaths,
        asks=said(wording.TRAFFIC_DEATHS),
    ),
    Topic(
        "Travel: flights, driving and transit",
        (),
        (),
        (
            (
                "These months are not adjusted for season: compare a month with the "
                "same one a year earlier. For a change from the month before, ask for "
                "`seasonally_adjusted`, which air passengers and vehicle miles have."
            ),
            (
                "They count boardings and miles, not different people. A traveler who "
                "changes planes counts twice."
            ),
            "There are no figures by airport, airline, city or foreign country.",
        ),
        build=_travel,
        asks=said(
            f"{wording.PEOPLE_FLY}|{wording.FLIGHTS_LATE}|{wording.PEOPLE_DRIVE}"
            f"|{wording.RIDE_TRANSIT}|{wording.FREIGHT_MOVES}"
        ),
        unless=wording.RIDE_TO_WORK,
    ),
    Topic(
        "Gasoline and diesel prices by region, state or city, or by week",
        (),
        (),
        (
            (
                "EIA has gasoline prices for the regions of the petroleum market, nine "
                "states and ten cities, and diesel for the regions and California. Do "
                "not give a region's price as that of a state."
            ),
        ),
        build=_local_fuel,
        asks=wording.local_fuel_price,
    ),
    Topic(
        "Gasoline and diesel prices",
        (),
        (),
        (
            (
                "Prices are national averages for regular gasoline or on-highway "
                "diesel, with taxes, from the Energy Information Administration. BTS "
                "adds a month after it ends, so they are not today's price."
            ),
        ),
        build=_fuel_prices,
        asks=said(wording.FUEL_PRICES),
    ),
    Topic(
        "Electricity prices by state and kind of customer",
        (),
        (),
        (
            (
                "This is the average paid for a kilowatt hour, not a plan's rate. Say "
                "for which customers it is: homes pay more than industry."
            ),
        ),
        build=_power_prices,
        asks=wording.power_price,
    ),
    Topic(
        "How electricity is generated: coal, gas, nuclear, wind, solar",
        (),
        (),
        (
            (
                "For a share, divide a fuel by 'all' in the same place and period, and "
                "say that you computed it. 'all' leaves out small-scale solar."
            ),
            "A state's generation is not its consumption: states trade electricity.",
        ),
        build=_power_made,
        asks=wording.power_made,
    ),
    Topic(
        "Crude oil: prices, production and stocks",
        (),
        (),
        (
            (
                "Production is in thousand barrels a day. Stocks leave out the "
                "Strategic Petroleum Reserve."
            ),
        ),
        build=_oil,
        asks=said(wording.OIL),
    ),
    Topic(
        "Natural gas: prices and storage",
        (),
        (),
        (
            (
                "What homes pay, per thousand cubic feet, is several times the "
                "wholesale price, per million Btu. Say which one it is."
            ),
        ),
        build=_natural_gas,
        asks=said(wording.NATURAL_GAS),
    ),
    Topic(
        "Carbon dioxide emissions from energy, by state",
        (),
        (),
        (
            (
                "Only carbon dioxide from the use of energy. The total of greenhouse "
                "gases is from the Environmental Protection Agency."
            ),
        ),
        build=_carbon,
        asks=said(wording.CARBON),
    ),
    Topic(
        "School test scores in reading and mathematics",
        (
            "test score",
            "math score",
            "reading score",
            "naep",
            "nation's report card",
            "student achievement",
            "learning loss",
        ),
        (),
        (
            (
                "These are samples of students: say that scores rose, fell or differ "
                "only where `verdict` says higher or lower."
            ),
            (
                "Each subject and grade has its own scale. Do not compare reading with "
                "mathematics, or one grade with another."
            ),
            (
                "NAEP Proficient is a high standard. It does not mean being at grade "
                "level."
            ),
        ),
        build=_test_scores,
        asks=said(wording.HOW_STUDENTS_DO),
        unless=wording.OTHER_SCORES,
        takes=("state",),
    ),
    Topic(
        "Colleges: costs, admission, graduation, debt and later earnings",
        (
            "college scorecard",
            "acceptance rate",
            "admission rate",
            "net price",
            "cost of attendance",
            "tuition",
        ),
        (),
        (
            (
                "Each figure has its own year and group of students. Give both, and do "
                "not present figures of different years as one year."
            ),
            (
                "Earnings, debt and net price cover only students with federal aid. "
                "At a public college the net price is for residents of the state."
            ),
            (
                "These are figures of single colleges. There is no total or average "
                "for the country, and no order of colleges by quality."
            ),
        ),
        build=_colleges,
        asks=said(wording.COLLEGE_FACTS),
        unless=wording.NOT_ONE_COLLEGE,
        takes=("state", "city"),
        local_only=("Department of Education", "https://collegescorecard.ed.gov/"),
    ),
    Topic(
        "High school graduation rates",
        ("graduation rate", "graduation gap"),
        (),
        (
            (
                "This is the percent of public school students who finish in 4 years. "
                "It is not 100 minus the dropout rate, nor the share of adults with a "
                "diploma, and it does not give the number of graduates."
            ),
            (
                "Some rates are missing, or given only as 'at least 90 percent'. Say it "
                "in those words, and never as a number."
            ),
            (
                "States set their own requirements for a diploma, so do not explain a "
                "gap between two states by their schools alone."
            ),
        ),
        build=_graduation,
        asks=said(wording.FINISH_HIGH_SCHOOL),
        # "High school and college graduation rates" asks for both.
        unless=rf"(?<!high school and )(?:{wording.NOT_THE_RATE})",
        takes=("state",),
    ),
    Topic(
        "Medicare enrollment",
        ("medicare", "medicare advantage", "medicare beneficiary", "medicare enrollee"),
        (),
        (
            (
                "Say whether the figure is for one month or the average of a year. A "
                "year's figure comes out after the year is over."
            ),
            (
                "Never add Medicare to Medicaid or CHIP: over 12 million people are in "
                "both programs. Name the one each figure is for."
            ),
            (
                "These are CMS's records of enrollment. Census's survey "
                "(census_get_report_table) asks people about their coverage. Do not "
                "compare the two."
            ),
        ),
        build=_medicare,
        asks=said(wording.DUALLY_ENROLLED),
        unless=wording.NOT_ENROLLED,
        takes=("state", "county"),
    ),
    Topic(
        "Medicaid and CHIP enrollment",
        ("medicaid", "medi-cal", "children's health insurance program"),
        (),
        (
            (
                "The newest month is preliminary, and earlier ones have an updated "
                "report, usually higher. To say how much enrollment rose or fell, compare "
                "preliminary_total in both months, never one kind with the other."
            ),
            (
                "Name what the figure covers: Medicaid alone, or Medicaid and CHIP. "
                "Never add either to Medicare."
            ),
            (
                "Some states count in another way. The warnings of the result say which: "
                "pass them on with a state's figure."
            ),
        ),
        build=_medicaid,
        asks=said(wording.CHIP),
        unless=wording.NOT_ENROLLED,
        takes=("state",),
    ),
    Topic(
        "Crime, from a survey of victims",
        (
            "crime",
            "crime rate",
            "violent crime",
            "property crime",
            "crime victim",
            "victims of crime",
            "robbery",
            "robberies",
            "mugging",
            "burglary",
            "burglaries",
            "break-in",
            "assault",
            "sexual assault",
            "rape",
            "domestic violence",
            "theft",
            "car theft",
            "stolen car",
            "vandalism",
        ),
        (),
        (
            (
                "This survey counts crimes that were and were not reported to police, "
                "and leaves out homicide and children under 12. FBI figures count crimes "
                "known to police, homicide included, by state and city "
                "(fbi_get_yearly_crime). Name the source, and do not mix them."
            ),
            (
                "Say that crime rose or fell only where change_since is significant. "
                "Give the margin of error."
            ),
            (
                "The figures for 2025 come from a redesigned survey that finds more "
                "crime. Never compare them with those of the reports up to 2024."
            ),
            (
                "For homicides use fbi_get_yearly_crime, from police reports, or "
                "cdc_get_death_rates, from death certificates."
            ),
        ),
        build=_crime,
        asks=said(wording.STOLEN),
        unless=wording.OTHER_CRIMES,
    ),
    Topic(
        "Crimes known to police each year, from the FBI",
        ("fbi",),
        (),
        (
            (
                "These are crimes that police learned of, homicide included. The survey "
                "of victims (bjs_get_victimization) also counts crimes nobody reported, "
                "but only for the nation and without homicide. The two can move in "
                "different directions: name the source, and do not mix them."
            ),
            (
                "The CDC counts homicides from death certificates (cdc_get_death_rates), "
                "and the FBI from police reports. Give one, and say which."
            ),
            (
                "Do not compare 2021 with other years: too few agencies reported. Do "
                "not measure a change in rape across 2013, when its definition changed."
            ),
            (
                "Do not rank states or cities by crime, and do not call one safer than "
                "another: the FBI advises against it."
            ),
            (
                "With a free key, fbi_get_reported_crime adds months, single police "
                "agencies and the share of crimes solved."
            ),
        ),
        build=_yearly_crime,
        asks=wording.crime_by_year,
        unless=wording.OTHER_CRIMES,
        takes=("state", "city"),
    ),
    Topic(
        "Crimes by month or police agency, and the share solved, from the FBI",
        ("arson",),
        (),
        (
            (
                "Give coverage_percent with each figure of the nation or a state. Where "
                "low_coverage or uneven_year is true, do not give the count as that of "
                "the whole place."
            ),
            (
                "Do not add months into a year: the sums differ from the FBI's yearly "
                "figures. For a year use fbi_get_yearly_crime or fbi_get_city_crime."
            ),
            (
                "Do not rank states or cities by crime, and do not call one safer than "
                "another: the FBI advises against it."
            ),
        ),
        build=_reported_crime,
        asks=wording.crime_in_detail,
        unless=wording.OTHER_CRIMES,
        takes=("city", "county"),
        key="DATA_GOV_API_KEY",
    ),
    Topic(
        "Temperature and precipitation",
        (
            "temperature",
            "precipitation",
            "rain",
            "rainfall",
            "rainiest",
            "climate",
            "climate change",
            "weather",
            "warmest",
            "hottest",
            "coldest",
            "wettest",
            "driest",
            "heat wave",
            "global warming",
            "noaa",
        ),
        (),
        (
            (
                "NOAA's US figure covers the 48 contiguous states. Say so. Alaska and "
                "Hawaii have shorter records and other base years."
            ),
            (
                "A record holds for the years in years_ranked. Name the first one: 1895, "
                "but 1925 in Alaska and 1991 in Hawaii. If `tied` is true, say it ties."
            ),
            (
                "Figures are averages over a whole area. They are not for a city or a "
                "station, and they do not say what caused a change."
            ),
        ),
        _climate,
        asks=said(wording.HOW_HOT),
    ),
    Topic(
        "Drought levels",
        ("drought", "abnormally dry", "drought monitor"),
        (),
        (
            (
                "In drought means D1 or worse (d1_or_worse). D0 is dry, not in drought. "
                "Say if a figure is for one level alone."
            ),
            (
                "Say if a national figure is for the whole country or for the lower 48 "
                "states, and give the date of the map. There is one map a week."
            ),
            (
                "Credit the authors as the citation does: the Drought Monitor is not of "
                "NOAA alone. It gives no cause and no forecast."
            ),
        ),
        _drought,
    ),
    Topic(
        "Air quality",
        (
            "air quality",
            "air pollution",
            "aqi",
            "smog",
            "polluted air",
            "clean air",
            "cleanest air",
            "dirtiest air",
            "unhealthy air",
            "wildfire smoke",
            "particulate matter",
            "pm2.5",
            "ozone",
        ),
        (),
        (
            (
                "EPA's yearly index has no figure for a state or the nation. Do not "
                "average the places: they have different monitors."
            ),
            (
                "The index is that of the worst monitor each day, not an average of what "
                "residents breathe. A place without monitors is absent, not clean."
            ),
            "Say how many days have data, and that EPA itself does not rank places.",
        ),
        _air_quality,
        takes=("city",),
    ),
    Topic(
        "Past estimates of GDP growth",
        (),
        (),
        (
            (
                "Say which estimate each figure is: the first (advance), second or "
                "third, or the month in which it stood. None of them is the current one."
            ),
            (
                "Growth is at an annual rate. It is not the growth over the quarter, "
                "which is about a quarter of it, and there is none for a whole year."
            ),
            (
                "The file is updated at the end of each month. If BEA has published a "
                "newer estimate, say that this server does not have it."
            ),
        ),
        _revised_gdp,
        asks=_asks_for_revised_gdp,
        overall=True,
    ),
    Topic(
        "GDP and economic growth, as they stand now",
        (
            "gdp",
            "gross domestic product",
            "economic growth",
            "economic output",
            "national accounts",
        ),
        (),
        (
            (
                "Quarterly growth is at an annual rate. It is not the growth over the "
                "quarter, which is about a quarter of it."
            ),
            (
                "BEA revises each quarter twice, and all of them every September. Do not "
                "repeat an earlier estimate as if it still stood."
            ),
            "Quarterly GDP in dollars is at an annual rate too: do not add quarters up.",
            CHECK_LINES,
        ),
        _gdp,
        asks=said(wording.THE_ECONOMY_GREW),
        key="BEA_API_KEY",
        on_fred=True,
    ),
    Topic(
        "Consumer spending and PCE inflation",
        ("pce", "consumer spending", "personal consumption"),
        (),
        (
            (
                "The PCE price index is BEA's, and the Federal Reserve's goal of 2 percent "
                "refers to it. The CPI is another index, of BLS: say which one it is."
            ),
            (
                "Table T20804 has index levels. Compute the 12-month change from the "
                "newest month and the same month a year before, and say it is computed."
            ),
            CHECK_LINES,
        ),
        _consumer_spending,
        key="BEA_API_KEY",
        on_fred=True,
    ),
    Topic(
        "Personal income and saving",
        (
            "personal income",
            "disposable income",
            "saving rate",
            "savings rate",
            "personal saving",
        ),
        (),
        (
            (
                "Personal income is the total of all residents, with employer benefits "
                "and government transfers. It is not the income of a median household, "
                "which the Census Bureau publishes."
            ),
            (
                "Say whether the figure is adjusted for prices: the two can move in "
                "opposite directions."
            ),
            CHECK_LINES,
        ),
        _personal_income,
        key="BEA_API_KEY",
        on_fred=True,
    ),
    Topic(
        "Price levels by state",
        ("price level", "price parity", "price parities"),
        (),
        (
            (
                "They compare places within one year. Their change between years is not "
                "inflation."
            ),
            "The ranking has the District of Columbia, which is not a state.",
            CHECK_LINES,
        ),
        _price_levels,
        asks=said(wording.EXPENSIVE_STATES),
        unless=r"\bunited states\b",
        key="BEA_API_KEY",
        on_fred=True,
    ),
    Topic(
        "Revisions and past versions of a figure",
        (
            "revision",
            "revised",
            "vintage",
            "originally reported",
            "originally published",
            "first reported",
            "first published",
            "previously reported",
        ),
        (
            PlanStep(
                "us_list_archive",
                "The files kept with their past versions. Then call us_get_vintage",
                {},
            ),
        ),
        (
            (
                "The archive only goes back to its first copy. For an earlier date, "
                "say so instead of giving the current figure. The exception is the number "
                "of payroll jobs and GDP growth: phillyfed_get_payroll_revisions and "
                "phillyfed_get_gdp_revisions go back to the 1960s."
            ),
        ),
        takes=("state", "city", "country"),
    ),
    Topic(
        "Dates of the next releases",
        (
            "when is the next",
            "when is the release",
            "when are the next",
            "when does the next",
            "when will the next",
            "when do the next",
            "next release",
            "next report",
            "next fed meeting",
            "next fomc meeting",
            "release date",
            "release calendar",
            "release schedule",
            "economic calendar",
            "upcoming release",
            "come out",
            "comes out",
        ),
        (),
        (
            (
                "Agencies can move a release. Give the date with its link, and never "
                "guess one that the calendar does not have."
            ),
        ),
        _calendar,
        asks=said(wording.NEXT_RELEASE),
    ),
    Topic(
        "Key figures of a state or county",
        (),
        (),
        (
            (
                "Say that a place is above or below the nation only where `comparison` "
                "says so. Each figure has its own period: give it."
            ),
            (
                "Say what `missing` lists. Unemployment is not in the profile: it "
                "comes from bls_get_series."
            ),
        ),
        _place_profile,
        asks=lambda text: wording.about_a_place(text)[0],
    ),
    Topic(
        "Bilateral profile: trade, duties and people",
        (),
        (),
        (
            (
                "People born in a country and people of that origin are two counts that "
                "overlap. Name the one you give, and never add them."
            ),
            (
                "Each figure has its own period, citation and margin of error. Give them "
                "with it."
            ),
        ),
        _country_profile,
        asks=lambda text: wording.about_a_country(text)[0],
    ),
    Topic(
        "Definitions and methods",
        (
            "definition",
            "define",
            "defined",
            "mean by",
            "methodology",
            "methodologies",
            "count as",
            "counts as",
            "counted as",
            "how is",
            "how are",
            "how does the",
            "calculated",
            "measured",
            "glossary",
            "handbook",
        ),
        (),
        (
            (
                "Quote or paraphrase only what the passage says, with its citation. Two "
                "agencies can define the same word differently: use the one that "
                "publishes the figure."
            ),
            (
                "BLS pages are links only. Give the link, and do not say what the page "
                "contains."
            ),
        ),
        _documentation,
    ),
    Topic(
        "Education, rent and age",
        (),
        (),
        (
            (
                "These are survey estimates of the American Community Survey (ACS). Give "
                "the margin of error, and name the survey."
            ),
        ),
        _acs_facts,
        asks=said(wording.ACS_FACTS),
    ),
)

NOT_COVERED = (
    Gap(
        "Greenhouse gas emissions",
        ("greenhouse gas",),
        "Environmental Protection Agency",
        "https://www.epa.gov/ghgemissions",
    ),
    Gap(
        "Health of children, and health measured by examination",
        ("childhood obesity", "severe obesity", "nhanes"),
        "National Center for Health Statistics",
        "https://www.cdc.gov/nchs/nhanes/",
        asks=said(wording.CHILD_HEALTH),
    ),
    Gap(
        "Hate crimes, identity theft, police and prisons",
        (
            "hate crime",
            "identity theft",
            "prison",
            "prisoner",
            "inmate",
            "police officer",
        ),
        "Bureau of Justice Statistics and the FBI",
        "https://bjs.ojp.gov/",
    ),
    Gap(
        "Schools: enrollment and other tests (SAT, ACT, PISA)",
        ("enrollment", "enrolled", "sat score", "act score", "pisa"),
        "National Center for Education Statistics",
        "https://nces.ed.gov/",
        asks=said(wording.HOW_MANY_STUDENTS),
        unless=f"{wording.ENROLLED}|{wording.OF_ONE_COLLEGE}",
    ),
    Gap(
        "College tuition and costs in past years (here, only the newest of each college)",
        (),
        "National Center for Education Statistics",
        "https://nces.ed.gov/programs/digest/d24/tables/dt24_330.10.asp",
        asks=said(wording.COLLEGE_COSTS_OVER_TIME),
        on_fred=True,
    ),
    Gap(
        "Dropout rates",
        ("dropout rate",),
        "National Center for Education Statistics",
        "https://nces.ed.gov/programs/digest/",
        asks=said(wording.DROPOUTS),
    ),
    Gap(
        "Weather forecasts, daily or city weather, and snowfall",
        ("forecast", "snow", "snowfall", "weather today"),
        "National Weather Service",
        "https://www.weather.gov/",
    ),
    Gap(
        "Home sales of existing homes, and of new and existing homes together",
        ("home sale", "house sale", "homes sold", "houses sold"),
        "National Association of Realtors, which is not a government agency",
        "https://www.nar.realtor/research-and-statistics/housing-statistics/existing-home-sales",
        asks=said(
            rf"{wording.OTHER_HOME_SALES}|\b(?:homes|houses) (?:are|were) sold\b"
        ),
        unless=wording.NEW_HOMES_SOLD,
        on_fred=True,
    ),
    Gap(
        "Unemployment insurance: who gets it, for how long and how much it pays",
        (),
        "Department of Labor",
        "https://www.dol.gov/general/topic/unemployment-insurance",
        asks=said(wording.WHO_GETS_BENEFITS),
        on_fred=True,
    ),
    Gap(
        "Unauthorized immigrant population (an estimate, not a count)",
        (
            "undocumented",
            "unauthorized population",
            "illegal immigrant",
            "unauthorized immigrant",
        ),
        "Department of Homeland Security",
        "https://ohss.dhs.gov/topics/immigration/illegal/population-estimates",
    ),
    Gap(
        "Minimum wages of cities and counties",
        (),
        "The city, the county, or the state's labor office",
        "https://www.dol.gov/agencies/whd/state/contacts",
        asks=wording.local_minimum_wage,
    ),
    Gap(
        "How many workers earn the minimum wage",
        (),
        "Bureau of Labor Statistics",
        "https://www.bls.gov/cps/",
        asks=said(wording.MINIMUM_WAGE_WORKERS),
    ),
    Gap(
        "Recessions: when they start and end",
        ("recession",),
        "National Bureau of Economic Research, which is not a government agency",
        "https://www.nber.org/research/business-cycle-dating",
        on_fred=True,
    ),
    Gap(
        "Stock market indexes",
        ("s&p 500", "sp500", "dow jones", "nasdaq", "vix"),
        "the companies that own the indexes, not a government agency",
        "https://fred.stlouisfed.org/categories/32255",
        on_fred=True,
    ),
    Gap(
        "Trade in services",
        ("trade in services", "services trade", "services export", "services import"),
        "Bureau of Economic Analysis",
        "https://www.bea.gov/",
    ),
    Gap(
        "Harvests, acres, yields, animals and numbers of farms",
        ("harvest", "acre", "acreage", "crop yield", "bushel", "number of farms"),
        "USDA National Agricultural Statistics Service",
        "https://www.nass.usda.gov/",
    ),
    Gap(
        "Tariff rates",
        ("tariff",),
        "U.S. International Trade Commission",
        "https://hts.usitc.gov/",
        unless=wording.TARIFFS_COLLECTED,
    ),
    Gap(
        "The wealth of a typical family, from the Survey of Consumer Finances",
        ("median net worth", "median wealth", "survey of consumer finances"),
        "Federal Reserve Board",
        "https://www.federalreserve.gov/econres/scfindex.htm",
    ),
    Gap(
        "Corporate bond yields",
        ("corporate bond",),
        "Department of the Treasury",
        "https://home.treasury.gov/data/treasury-coupon-issues-and-corporate-bond-yield-curve/corporate-bond-yield-curve",
        on_fred=True,
    ),
    Gap(
        "Mortgage rates",
        ("mortgage",),
        "Freddie Mac",
        "https://www.freddiemac.com/pmms",
        unless=f"{wording.NOT_MORTGAGE_RATES}|{wording.MORTGAGE_DEBT}",
        on_fred=True,
    ),
)
