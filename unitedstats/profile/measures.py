"""The figures of a profile, each read with the function of its own agency's tool."""

from typing import Any, NamedTuple

from unitedstats.calc.schemas import SurveyEstimate
from unitedstats.calc.survey import calc_acs_total
from unitedstats.cdc import county_health, health
from unitedstats.cdc.health_measures import MEASURED_OBESITY, CountyMeasure, units
from unitedstats.census import acs, population, small_area
from unitedstats.census.schemas import (
    AcsObservation,
    Dataset,
    PopulationObservation,
)
from unitedstats.core.errors import NotFound
from unitedstats.core.models import Provenance
from unitedstats.epa import air
from unitedstats.epa.files import load_list
from unitedstats.epa.places import read_place
from unitedstats.fhfa import client as fhfa
from unitedstats.profile.compare import (
    RECORDS,
    TOTAL,
    Verdicts,
    by_intervals,
    by_margins,
    plainly,
)
from unitedstats.profile.places import Place
from unitedstats.profile.schemas import Estimate, Figure
from unitedstats.usdm import client as usdm

NATION = "United States"
PUERTO_RICO = "Puerto Rico"
FEW_PEOPLE = 1_000
A_FEW_MOVE_IT = "The place has so few people that a handful of them moves this rate."
NATION_ID = "0100000US"
CENSUS_LEVEL, CDC_LEVEL = 90, 95
FIVE_YEARS = (
    "An average over five years, for the place and for the nation: the 1-year figures "
    "leave out places under 65,000 people."
)
CRUDE = (
    "The share of all adults, not adjusted for age: a place with older people can have "
    "more for that reason alone."
)
HEALTH: list[CountyMeasure] = ["obesity", "smoking"]


class Found(NamedTuple):
    figures: list[Figure]
    provenance: list[Provenance]
    warnings: list[str]
    # Label and reason of what the source does not have for this place.
    missing: list[tuple[str, str]]


# Population


def _change(row: PopulationObservation) -> float | None:
    return None if row.percent_change is None else round(row.percent_change, 2)


async def read_population(place: Place) -> Found:
    result = await population.get_population(
        [place.geo_id, NATION_ID], None, None, None, False, 0, None
    )
    here, nation = (known.observations[0] for known in result.places)
    # With the year and the vintage, a script reads the same file next year.
    arguments = {
        "geographies": [place.geo_id, NATION_ID],
        "years": [here.year],
        "vintage": result.vintage,
    }
    citation = " ".join(result.citations)
    period = str(here.year)

    def figure(
        name: str,
        label: str,
        value: float,
        reference: float | None,
        verdict: Verdicts,
        notes: list[str],
    ) -> Figure:
        percent = name == "percent_change"
        return Figure(
            name="population_growth" if percent else name,
            label=label,
            units="Percent" if percent else "People",
            period=period,
            place=Estimate(value=value),
            reference=None if reference is None else Estimate(value=reference),
            reference_is=None if reference is None else NATION,
            confidence_level=None,
            comparison=verdict.comparison,
            why=verdict.why,
            notes=notes,
            citation=citation,
            check={"source": "census", "series_id": f"population/{name}/{place.name}"},
            tool="census_get_population",
            arguments=arguments,
        )

    a_total = Verdicts("not compared", TOTAL)
    year = f"in the year to July 1, {period}"
    figures: list[Figure] = []
    missing: list[tuple[str, str]] = []
    if here.population is not None:
        label = f"Population on July 1, {period}"
        figures.append(
            figure("population", label, here.population, nation.population, a_total, [])
        )
    grew, nation_grew = _change(here), _change(nation)
    if grew is not None and nation_grew is not None:
        # A difference of a hundredth is within what Census revises each year.
        verdict = Verdicts(plainly(round(grew, 1), round(nation_grew, 1)), RECORDS)
        if here.population is not None and here.population < FEW_PEOPLE:
            verdict = Verdicts("not compared", A_FEW_MOVE_IT)
        figures.append(
            figure(
                "percent_change",
                f"Population growth {year}",
                grew,
                nation_grew,
                verdict,
                [],
            )
        )
    if place.name == PUERTO_RICO:
        missing.append(
            (
                "Moves within the country",
                (
                    "Census counts the moves between Puerto Rico and the states with "
                    "those from abroad."
                ),
            )
        )
    elif here.domestic_migration is not None:
        figures.append(
            figure(
                "domestic_migration",
                f"People who moved in from the rest of the country, minus those who "
                f"moved out, {year}",
                here.domestic_migration,
                None,
                Verdicts("not compared", "These moves add up to zero for the nation."),
                ["Negative means that more people left for other places than came."],
            )
        )
    if here.international_migration is not None:
        figures.append(
            figure(
                "international_migration",
                f"People who came from abroad, minus those who left, {year}",
                here.international_migration,
                nation.international_migration,
                a_total,
                [],
            )
        )
    if not figures:
        missing.append(("Population", f"Census publishes none for {place.name}."))
    return Found(figures, result.provenance, result.warnings, missing)


# American Community Survey


class Survey(NamedTuple):
    name: str
    label: str
    units: str
    table: str
    # The lines to add up for a share of the table's first line, by their labels: Census
    # gave "Bachelor's degree" another number in 2025. Empty for a median.
    lines: frozenset[str] = frozenset()
    note: str = ""


SURVEYS = [
    Survey(
        "median_household_income",
        "Median household income",
        "Dollars",
        "B19013",
        note="In dollars of the last year of the period.",
    ),
    Survey(
        "median_rent",
        "Median gross rent",
        "Dollars per month",
        "B25064",
        note="Rent with utilities, for homes that pay cash rent.",
    ),
    Survey(
        "median_home_value",
        "Median value of owner-occupied homes",
        "Dollars",
        "B25077",
        note="What owners say their home would sell for.",
    ),
    Survey(
        "bachelors_degree",
        "Adults aged 25 and over with a bachelor's degree or more",
        "Percent",
        "B15003",
        frozenset(
            {
                "bachelor's degree",
                "master's degree",
                "professional school degree",
                "doctorate degree",
            }
        ),
    ),
    Survey(
        "foreign_born",
        "Foreign-born people",
        "Percent",
        "B05012",
        frozenset({"foreign born"}),
        "Born abroad, U.S. citizens since or not. Not those born abroad to U.S. parents.",
    ),
    Survey(
        "homeowners",
        "Homes lived in by their owner",
        "Percent",
        "B25003",
        frozenset({"owner occupied"}),
        "Out of the occupied homes.",
    ),
]
POVERTY = Survey(
    "poverty_rate",
    "People in poverty (ACS)",
    "Percent",
    "B17001",
    frozenset({"income in the past 12 months below poverty level"}),
    "The rate of the ACS, which Census recommends for states. It is not the official "
    "national poverty rate, from another survey: name the ACS.",
)


def _line(label: str) -> str:
    return (
        label.split(" > ")[-1]
        .lower()
        .replace("-", " ")
        .replace("\N{RIGHT SINGLE QUOTATION MARK}", "'")
    )


def _median(row: AcsObservation) -> Estimate:
    if row.estimate is None:
        raise NotFound(row.note or "Census publishes no value here.")
    controlled = row.note == acs.CONTROLLED_NOTE
    return Estimate(
        value=row.estimate, margin_of_error=0 if controlled else row.margin_of_error
    )


def _percent(ratio: SurveyEstimate | None) -> Estimate:
    assert ratio is not None, "a share has lines to divide by"
    margin = ratio.margin_of_error
    return Estimate(
        value=round(100 * ratio.estimate, 2),
        margin_of_error=None if margin is None else round(100 * margin, 2),
    )


async def _one_survey(wanted: Survey, place: Place, dataset: Dataset) -> Found:
    table = [wanted.table] if wanted.lines else [f"{wanted.table}_001"]
    both = [place.geo_id, NATION_ID]
    result = await acs.get_acs(table, both, None, dataset)
    rows = [o for o in result.observations if o.variable == f"{wanted.table}_001"]
    here, nation = rows
    provenance, citation = result.provenance, " ".join(result.citations)
    year = int(here.period[-4:])
    tool = "census_get_acs"
    arguments: dict[str, Any]
    check: dict[str, Any]
    if wanted.lines:
        lines = [v.variable for v in result.variables if _line(v.label) in wanted.lines]
        if len(lines) != len(wanted.lines):
            raise NotFound(f"Census changed the lines of table {wanted.table}.")
        tool = "calc_acs_total"
        arguments = {
            "variables": lines,
            "geographies": [place.geo_id],
            "year": year,
            "dataset": dataset,
            "of_variables": [f"{wanted.table}_001"],
        }
        share = await calc_acs_total(**arguments)
        for_nation: dict[str, Any] = arguments | {"geographies": [NATION_ID]}
        whole = await calc_acs_total(**for_nation)
        value, reference = _percent(share.ratio), _percent(whole.ratio)
        # Without the unit, 59 could be the number of people in the share.
        check = {
            "unit": "percent",
            "calculation": {"tool": tool, "arguments": arguments},
        }
    else:
        value, reference = _median(here), _median(nation)
        arguments = {
            "variables": table,
            "geographies": both,
            "years": [year],
            "dataset": dataset,
        }
        # By its code: Baltimore city is a county and also a place.
        name = f"acs{dataset[0]}/{table[0]}/{place.geo_id}"
        check = {"source": "census", "series_id": name}
    verdict = by_margins(value, reference)
    notes = [note for note in (wanted.note,) if note]
    if dataset == "5-year":
        notes.append(FIVE_YEARS)
    figure = Figure(
        name=wanted.name,
        label=wanted.label,
        units=wanted.units,
        period=here.period,
        place=value,
        reference=reference,
        reference_is=NATION,
        confidence_level=CENSUS_LEVEL,
        comparison=verdict.comparison,
        why=verdict.why,
        notes=notes,
        citation=citation,
        check=check,
        tool=tool,
        arguments=arguments,
    )
    return Found([figure], provenance, [], [])


async def read_survey(wanted: Survey, place: Place) -> Found:
    """From the newest year, or from five years where one has too few answers."""
    try:
        return await _one_survey(wanted, place, "1-year")
    except NotFound:
        return await _one_survey(wanted, place, "5-year")


# Poverty of a county


async def read_county_poverty(place: Place) -> Found:
    both = [place.geo_id, NATION_ID]
    result = await small_area.get_small_areas(both, None, ["poverty_rate"])
    here, nation = (known.estimates[0] for known in result.places)
    if here.estimate is None or nation.estimate is None:
        raise NotFound(f"SAIPE has no poverty rate for {place.name}.")
    value = Estimate(value=here.estimate, low=here.low, high=here.high)
    reference = Estimate(value=nation.estimate, low=nation.low, high=nation.high)
    verdict = by_intervals(value, reference)
    figure = Figure(
        name="poverty_rate",
        label="People in poverty (SAIPE)",
        units="Percent",
        period=str(here.year),
        place=value,
        reference=reference,
        reference_is=NATION,
        confidence_level=CENSUS_LEVEL,
        comparison=verdict.comparison,
        why=verdict.why,
        notes=[small_area.NOT_THE_OFFICIAL_RATE],
        citation=" ".join(result.citations),
        check={"source": "census", "series_id": f"saipe/poverty_rate/{place.name}"},
        tool="census_get_small_areas",
        arguments={
            "geographies": both,
            "years": [here.year],
            "measures": ["poverty_rate"],
        },
    )
    return Found([figure], result.provenance, [], [])


# Health


def title(measure: CountyMeasure) -> str:
    return "Adults with obesity" if measure == "obesity" else "Adults who smoke"


async def read_county_health(place: Place) -> Found:
    arguments: dict[str, Any] = {
        "geographies": [place.fips, county_health.NATION_CODE],
        "measures": HEALTH,
    }
    result = await county_health.get_county_health(**arguments)
    rows = {(row.fips, row.measure): row for row in result.rows}
    figures, missing = [], []
    for measure in HEALTH:
        here = rows.get((place.fips, measure))
        nation = rows.get((county_health.NATION_CODE, measure))
        if here is None or here.percent is None:
            why = [w for w in result.warnings if w in county_health.ABSENT]
            reason = " ".join([f"CDC gives none for {place.name}.", *why])
            missing.append((title(measure), reason))
            continue
        value = Estimate(value=here.percent, low=here.low, high=here.high)
        reference, verdict = None, Verdicts("not compared", "CDC gives no U.S. figure.")
        if nation is not None and nation.percent is not None:
            reference = Estimate(value=nation.percent, low=nation.low, high=nation.high)
            verdict = by_intervals(value, reference)
        notes = [county_health.MODELLED, CRUDE]
        if measure == "obesity":
            notes.append(MEASURED_OBESITY)
        figures.append(
            Figure(
                name=measure,
                label=title(measure),
                units=units(measure),
                period=here.year,
                place=value,
                reference=reference,
                reference_is=NATION if reference else None,
                confidence_level=CDC_LEVEL,
                comparison=verdict.comparison,
                why=verdict.why,
                notes=notes,
                citation=result.citation,
                check={
                    "source": "cdc",
                    "series_id": f"county-health/{measure}/{here.place}",
                },
                tool="cdc_get_county_health",
                arguments=arguments,
            )
        )
    return Found(figures, [result.provenance], [], missing)


async def read_state_health(measure: Any, place: Place) -> Found:
    arguments = {"measure": measure, "states": [place.name, NATION]}
    result = await health.get_state_health(**arguments)
    rows = {row.state: row for row in result.rows}
    here, median = rows.get(place.name), rows.get(health.MEDIAN_NAME)
    if here is None or here.percent is None:
        raise NotFound(f"CDC gives no {result.rows[0].year} figure for {place.name}.")
    middle = None if median is None else median.percent
    figure = Figure(
        name=measure,
        label=title(measure),
        units=units(measure),
        period=here.year,
        place=Estimate(value=here.percent, low=here.low, high=here.high),
        reference=None if middle is None else Estimate(value=middle),
        reference_is=None
        if middle is None
        else f"{health.MEDIAN_NAME}, not a U.S. rate",
        confidence_level=CDC_LEVEL,
        comparison="not compared",
        why="CDC gives no U.S. rate in this survey, and its median of the states has no "
        "margin of error.",
        notes=[
            health.SELF_REPORTED,
            CRUDE,
            *([MEASURED_OBESITY] if measure == "obesity" else []),
        ],
        citation=result.citation,
        check={"source": "cdc", "series_id": f"health/{measure}/{place.name}"},
        tool="cdc_get_state_health",
        arguments=arguments,
    )
    return Found([figure], [result.provenance], [], [])


# House prices, air and drought


async def read_house_prices(place: Place) -> Found:
    result = await fhfa.get_prices(
        [place.name, "USA"], "purchase-only", "quarterly", True, None, None
    )
    by_name = {found.place_id: found for found in result.places}
    nation = by_name.pop("USA")
    (here,) = by_name.values()
    newest = here.observations[0]
    same = {o.period: o.change_year for o in nation.observations}.get(newest.period)
    if newest.change_year is None:
        raise NotFound(f"FHFA has no change over a year for {place.name}.")
    figure = Figure(
        name="house_price_change",
        label="Change in house prices over a year",
        units="Percent, seasonally adjusted purchase-only index",
        period=newest.period,
        place=Estimate(value=newest.change_year),
        reference=None if same is None else Estimate(value=same),
        reference_is=None if same is None else NATION,
        confidence_level=None,
        comparison="not compared",
        why="FHFA gives no margin of error for this index. Give the two figures, and do "
        "not call a small difference real.",
        notes=[
            result.note,
            *([newest.note] if newest.note else []),
            *result.warnings,
        ],
        citation=here.citation,
        check={
            "source": "fhfa",
            "series_id": f"purchase-only/{here.place_id}",
            "measure": "percent_change_12_months",
        },
        tool="fhfa_get_house_prices",
        arguments={"places": [here.place_id, "USA"]},
    )
    return Found([figure], [result.provenance], [], [])


# These compare places or years, and the profile has one of each.
ALWAYS_SAID = {air.MEANING, air.OUT_OF, air.STANDARD, air.WEB_TOOL}


async def read_air(place: Place) -> Found:
    if read_place(place.name).level != "county":
        raise NotFound(
            f"EPA's county files do not have {place.name}. epa_get_air_quality may have "
            "its metro area."
        )
    year = (await load_list("county")).newest_complete
    arguments: dict[str, Any] = {
        "places": [place.name],
        "start_year": year,
        "end_year": year,
    }
    result = await air.get_air_quality(**arguments)
    row = result.rows[0]
    figure = Figure(
        name="good_air_days",
        label="Days with good air",
        units="Percent of the days with an air quality index",
        period=str(row.year),
        place=Estimate(value=row.percent_good),
        reference=None,
        reference_is=None,
        confidence_level=None,
        comparison="not compared",
        why="EPA gives no air quality index for the nation.",
        notes=[
            (
                f"Of {row.days_with_aqi} days with an index, {row.days_over_100} were "
                "unhealthy, at least for sensitive groups. The median index was "
                f"{row.median_aqi}, and the worst day had {row.max_aqi}."
            ),
            air.MEANING,
            *(note for note in result.warnings if note not in ALWAYS_SAID),
        ],
        citation=result.citation,
        check={"source": "epa", "series_id": f"aqi/percent_good/{row.place}"},
        tool="epa_get_air_quality",
        arguments=arguments,
    )
    return Found([figure], [result.provenance], [], [])


async def read_drought(place: Place) -> Found:
    asked = [place.name if place.is_state else place.fips, "US"]
    result = await usdm.get_drought(
        asked, None, None, "week", "area_percent", "or_worse"
    )
    nation = next((p for p in result.places if p.place_id == "US"), None)
    here = next((p for p in result.places if p.place_id != "US"), None)
    if here is None:
        raise NotFound(f"The Drought Monitor has no figures for {place.name}.")
    newest = here.weeks[0]
    value = newest.values["d1_or_worse"]
    weeks = {week.map_date: week for week in nation.weeks} if nation else {}
    same = weeks.get(newest.map_date)
    reference = same.values["d1_or_worse"] if same else None
    if reference is None or not place.is_state:
        verdict = Verdicts(
            "not compared",
            usdm.SMALL_AREAS if reference is not None else "There is no U.S. figure.",
        )
    else:
        verdict = Verdicts(
            plainly(value, reference),
            "Shares of an area read off one map, without a margin of error.",
        )
    figure = Figure(
        name="area_in_drought",
        label="Area in drought (D1 or worse)",
        units="Percent of the area",
        period=newest.map_date,
        place=Estimate(value=value),
        reference=None if reference is None else Estimate(value=reference),
        reference_is=nation.name if nation and same else None,
        confidence_level=None,
        comparison=verdict.comparison,
        why=verdict.why,
        notes=["The date is that of the weekly map."],
        citation=result.citation,
        check={"source": "usdm", "series_id": f"area_percent/D1/{asked[0]}"}
        # The Monitor names a county by its code alone.
        | ({} if place.is_state else {"geography": f"County {place.fips}"}),
        tool="usdm_get_drought",
        arguments={
            "places": asked,
            "start_date": newest.map_date,
            "end_date": newest.map_date,
        },
    )
    return Found([figure], result.provenance, [], [])


# How the answer lists them, whichever source comes first.
ORDER = (
    "population",
    "population_growth",
    "domestic_migration",
    "international_migration",
    "median_household_income",
    "poverty_rate",
    "median_rent",
    "median_home_value",
    "house_price_change",
    "homeowners",
    "bachelors_degree",
    "foreign_born",
    "obesity",
    "smoking",
    "good_air_days",
    "area_in_drought",
)
