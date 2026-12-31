"""One country and the United States: trade in goods, duties, and the people from there.

Each part is read with the function of its own agency's tool.
"""

from functools import partial
from typing import Any, NamedTuple

from fastmcp.tools import tool

from unitedstats.census import acs, product_trade, questions, trade
from unitedstats.census.schemas import AcsLine, AcsObservation, AcsResult, Flow
from unitedstats.core.errors import NotFound, UpstreamUnavailable
from unitedstats.core.models import Provenance
from unitedstats.core.shared import together
from unitedstats.profile.schemas import (
    CountryFigure,
    CountryProducts,
    CountryProfile,
    CountryStates,
    Missing,
    StatePeople,
)
from unitedstats.profile.tools import attempt, time_left

NATION = "United States"
TOP_PRODUCTS, PRODUCT_DIGITS = 5, 4
TOP_STATES = 5
BIRTHPLACES, ORIGINS = "B05006", "B03001"
BORN = (
    "Counted by place of birth: people born there who were not U.S. citizens at birth, "
    "whatever their status or citizenship today. It leaves out their children born in "
    "the United States."
)
ORIGIN = (
    "Counted by origin: people who say that they, their parents or their ancestors are "
    "from there, wherever they were born. It is not the number of immigrants, and it "
    "overlaps with the people born there: never add the two."
)
STATES = (
    "Only states for which Census publishes a one-year estimate. The margins are wide, "
    "so run calc_difference_test before saying that one state has more than another."
)
BALANCE = (
    "Exports minus imports, seen from the United States: negative is a U.S. deficit "
    "and a surplus of the other country."
)
# ACS origins are Spanish-speaking countries only, by the name of the people.
PEOPLE_OF = {
    "Argentina": "argentinean",
    "Bolivia": "bolivian",
    "Chile": "chilean",
    "Colombia": "colombian",
    "Costa Rica": "costa rican",
    "Cuba": "cuban",
    "Dominican Republic": "dominican",
    "Ecuador": "ecuadorian",
    "El Salvador": "salvadoran",
    "Guatemala": "guatemalan",
    "Honduras": "honduran",
    "Mexico": "mexican",
    "Nicaragua": "nicaraguan",
    "Panama": "panamanian",
    "Paraguay": "paraguayan",
    "Peru": "peruvian",
    "Uruguay": "uruguayan",
    "Venezuela": "venezuelan",
}


class Part(NamedTuple):
    """What one source gives."""

    figures: list[CountryFigure]
    provenance: list[Provenance]
    warnings: list[str]
    products: CountryProducts | None = None
    states: CountryStates | None = None


# Trade and duties


async def read_trade(country: str) -> Part:
    """The last full year, and the year so far if it is not over."""
    result = await trade.get_trade([country], None, None, "annual")
    partner = result.partners[0]
    newest = partner.observations[0]
    chosen = partner.observations[: 2 if newest.months else 1]
    figures = []
    for row in chosen:
        for flow, label in (
            ("exports", "U.S. exports of goods to"),
            ("imports", "U.S. imports of goods from"),
            ("balance", "U.S. balance in goods with"),
        ):
            figures.append(
                CountryFigure(
                    name=f"goods_{flow}",
                    label=f"{label} {partner.name}",
                    units=result.units,
                    period=row.period,
                    months=row.months,
                    value=getattr(row, flow),
                    notes=[BALANCE] if flow == "balance" else [],
                    citation=partner.citation,
                    check={
                        "source": "census",
                        "series_id": f"trade/{flow}/{partner.code}",
                        "unit": "million dollars",
                    },
                    tool="census_get_trade",
                    arguments={
                        "partners": [partner.code],
                        "start_year": int(row.period),
                        "end_year": int(row.period),
                    },
                )
            )
    return Part(figures, [result.provenance], result.warnings)


async def read_products(country: str, flow: Flow) -> Part:
    result = await product_trade.get_products(
        country, flow, None, PRODUCT_DIGITS, None, TOP_PRODUCTS
    )
    arguments: dict[str, Any] = {
        "partner": result.partner_code,
        "flow": flow,
        "year": int(result.period),
        "digits": PRODUCT_DIGITS,
        "top": TOP_PRODUCTS,
    }
    figures = []
    total = result.total
    if flow == "imports":
        for name, label, units, unit, value, notes in (
            (
                "calculated_duty",
                "Calculated duty on U.S. imports from",
                "Dollars",
                "dollars",
                total.calculated_duty,
                [product_trade.DUTY],
            ),
            (
                "average_duty_rate",
                "Average duty rate on U.S. imports from",
                "Percent of the customs value of imports for consumption",
                "percent",
                total.average_duty_rate,
                [product_trade.AVERAGE],
            ),
        ):
            assert value is not None, "imports have duties"
            series = f"product/imports/{name}/{total.code}/{result.partner_code}"
            figures.append(
                CountryFigure(
                    name=name,
                    label=f"{label} {result.partner}",
                    units=units,
                    period=result.period,
                    months=result.months,
                    value=value,
                    notes=notes,
                    citation=result.citation,
                    check={"source": "census", "series_id": series, "unit": unit},
                    tool="census_get_trade_by_product",
                    arguments=arguments,
                )
            )
    products = CountryProducts(
        flow=flow,
        period=result.period,
        months=result.months,
        products=result.products,
        citation=result.citation,
        tool="census_get_trade_by_product",
        arguments=arguments,
    )
    # The figures of duties carry their own notes.
    said = {product_trade.DUTY, product_trade.AVERAGE}
    warnings = [w for w in result.warnings if w not in said]
    return Part(figures, [result.provenance], warnings, products)


# People


def _last(line: AcsLine) -> str:
    return line.label.rpartition(" > ")[2]


def _people(
    name: str, label: str, note: str, row: AcsObservation, result: AcsResult
) -> CountryFigure:
    if row.estimate is None:
        raise NotFound(row.note or "Census publishes no value here.")
    return CountryFigure(
        name=name,
        label=label,
        units="People, a survey estimate",
        period=row.period,
        value=row.estimate,
        margin_of_error=row.margin_of_error,
        notes=[note],
        citation=result.citations[0],
        check={"source": "census", "series_id": f"acs1/{row.variable}/{NATION}"},
        tool="census_get_acs",
        arguments={
            "variables": [row.variable],
            "geographies": [NATION],
            "years": [int(row.period)],
        },
    )


async def read_born(country: str) -> Part:
    """People born there, in the nation and in the states with the most."""
    table = await acs.get_acs([BIRTHPLACES], [NATION], None, "1-year")
    wanted = trade.words(country)
    lines = [v for v in table.variables if trade.words(_last(v)) == wanted]
    if len(lines) != 1:
        raise NotFound(
            f"The ACS has no line of its own for people born in {country}, or gives it "
            f"another name. census_search_acs with 'born in' lists table {BIRTHPLACES}."
        )
    variable = lines[0].variable
    nation = next(o for o in table.observations if o.variable == variable)
    label = f"People born in {country} who live in the United States"
    figure = _people("born_there", label, BORN, nation, table)

    year = int(nation.period)
    arguments: dict[str, Any] = {
        "variables": [variable],
        "geographies": ["all states"],
        "years": [year],
    }
    result = await acs.get_acs([variable], ["all states"], [year], "1-year")
    known = sorted(
        (o for o in result.observations if o.estimate),
        key=lambda o: -(o.estimate or 0),
    )
    states = CountryStates(
        label=f"People born in {country}, by state of residence",
        period=nation.period,
        states=[
            StatePeople(
                state=o.geography,
                people=round(o.estimate or 0),
                margin_of_error=o.margin_of_error,
            )
            for o in known[:TOP_STATES]
        ],
        note=STATES,
        citation=result.citations[0],
        tool="census_get_acs",
        arguments=arguments,
    )
    return Part([figure], table.provenance, [], None, states if known else None)


async def read_origin(country: str) -> Part:
    people = PEOPLE_OF.get(country)
    if people is None:
        raise NotFound(
            f"The ACS counts origin in table {ORIGINS} for Spanish-speaking countries "
            "only. Table B04006 has ancestry for others."
        )
    result = await acs.get_acs([questions.ORIGINS[people]], [NATION], None, "1-year")
    # Census could move the line: its label must still name these people.
    if _last(result.variables[0]).lower() != people:
        raise NotFound(f"Census changed the lines of table {ORIGINS}.")
    label = f"People of {people.title()} origin who live in the United States"
    figure = _people("origin", label, ORIGIN, result.observations[0], result)
    return Part([figure], result.provenance, [])


def _elsewhere(country: str) -> list[str]:
    return [
        (
            "The legal tariff of a product, and the rates in force today: the "
            "Harmonized Tariff Schedule at https://hts.usitc.gov/. No tool here has "
            "them."
        ),
        (
            f"Green cards, new citizens and border encounters of people from {country}: "
            "dhs_get_immigration and dhs_get_border_encounters."
        ),
        f"U.S. government money spent in {country}: usaspending_get_awards.",
        "Trade in services, remittances and investment are not covered.",
    ]


@tool(annotations={"readOnlyHint": True})
async def us_get_country_profile(country: str = "Ecuador") -> CountryProfile:
    """Get the key official U.S. figures on one country: trade, tariffs and people.

    Use it for "Ecuador and the United States": one call gives U.S. exports, imports and
    balance in goods, the main products each way, the duties on what the U.S. imports
    from there with their average rate, and the people from there who live in the United
    States, with margins of error and the states where most live. Each figure has its own
    period and citation. The average rate is what was estimated on real imports, not the
    legal tariff. `country` defaults to Ecuador. For several years, more products or one
    topic, use the tool that each part names.
    Keywords: bilateral relationship, country profile, Ecuador United States, exports,
    imports, tariffs, duties, immigrants from, diaspora, Ecuadorians in the US.
    """
    code, name, warnings = await product_trade.find_country(country)
    deadline = time_left()
    todo = [
        ("Trade in goods", partial(read_trade, code)),
        ("Imports by product and duties", partial(read_products, code, "imports")),
        ("People born there", partial(read_born, name)),
        ("People of that origin", partial(read_origin, name)),
        ("Exports by product", partial(read_products, code, "exports")),
    ]
    found = await together(
        [partial(attempt, label, read, deadline) for label, read in todo]
    )
    parts = [part for part in found if not isinstance(part, Missing)]
    missing = [part for part in found if isinstance(part, Missing)]
    if not parts:
        reasons = dict.fromkeys(m.reason for m in missing)
        raise UpstreamUnavailable(f"No source answered for {name}. {' '.join(reasons)}")
    warnings += [
        "Each figure has its own period: give it, and do not mix two in one comparison.",
        *(warning for part in parts for warning in part.warnings),
    ]
    return CountryProfile(
        country=name,
        figures=[figure for part in parts for figure in part.figures],
        products=[part.products for part in parts if part.products],
        states=next((part.states for part in parts if part.states), None),
        missing=missing,
        elsewhere=_elsewhere(name),
        warnings=list(dict.fromkeys(warnings)),
        provenance=list({p.url: p for part in parts for p in part.provenance}.values()),
    )
