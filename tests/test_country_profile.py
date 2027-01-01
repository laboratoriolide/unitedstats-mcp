"""Trade by product, its duties and the profile of a country, over small made-up files."""

import asyncio
from datetime import UTC, date, datetime

import census_files
import product_trade_files
import pytest
from local_server import serve
from script_runner import script_rows

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.census import acs, constants, duties, product_trade
from unitedstats.core import cache, http
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.planner.tools import plan_query
from unitedstats.profile import country
from unitedstats.reproduce.tools import reproduce_code

BIRTHPLACE = "Total > Americas > Latin America > South America"


@pytest.fixture
def served(monkeypatch):
    """What the site has, by path. Take a path out and the site lacks it."""
    files = census_files.files() | product_trade_files.files()
    with serve(files) as url:
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        monkeypatch.setattr(constants, "TRADE_FILE", f"{url}/country.xlsx")
        monkeypatch.setattr(constants, "ACS_FILES", f"{url}/acs")
        monkeypatch.setattr(constants, "END_USE_FILES", f"{url}/enduse")
        monkeypatch.setattr(constants, "DUTY_FILES", f"{url}/downloads")
        monkeypatch.setattr(http, "PAUSE", 0)

        class Today(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 31, tzinfo=UTC)

        monkeypatch.setattr(acs, "datetime", Today)
        cache.clear()
        yield files


def products(partner="Ecuador", flow="imports", year=None, products=None, top=10):
    return asyncio.run(product_trade.get_products(partner, flow, year, products, top))


def get_duties(partners=("Ecuador",), year=None):
    return asyncio.run(duties.get_duties(list(partners), year))


def test_products_of_the_newest_year(served):
    result = products(top=2)
    assert (result.partner, result.period, result.total_products) == (
        "Ecuador",
        "2025",
        4,
    )
    assert [(p.name, p.value) for p in result.products] == [
        ("Cocoa beans", 947777858),
        ("Fruits, frozen juices", 878614420),
    ]
    assert result.total.value == 1831842652
    assert result.products[0].share_of_value == 51.74
    # Not in the list of a year without trade, and a zero if asked for.
    assert products(year=2016).total_products == 3
    assert products(year=2016, products=["00100"]).products[0].value == 0


def test_products_that_cannot_be_given(served):
    for asked in ({"top": 0}, {"products": ["shrimp"]}):
        with pytest.raises(InvalidInput):
            products(**asked)
    with pytest.raises(InvalidInput, match="group of countries"):
        products("European Union")
    with pytest.raises(NotFound, match="2016 to 2025"):
        products(year=2012)


def test_duties_of_the_year_so_far_and_of_the_month(served):
    # October has totals by country but no file of duties yet.
    result = get_duties(["Ecuador", "World"])
    ecuador, world = result.partners
    year, month = ecuador.observations
    assert (year.period, year.months) == ("2026", "January to September")
    assert (year.imports, year.dutiable_value, year.calculated_duty) == (
        2000,
        1000,
        125,
    )
    # Of all the imports, not of the dutiable ones.
    assert (year.average_duty_rate, year.dutiable_share) == (6.25, 50.0)
    assert (month.period, month.average_duty_rate) == ("2026-09", 10.0)
    assert (world.name, world.observations[0].average_duty_rate) == (
        "All countries",
        3.12,
    )
    assert duties.DUTY in result.warnings and duties.AVERAGE in result.warnings
    assert "no file of duties for October 2026" in result.warnings[0]
    past = get_duties(year=2025).partners[0].observations[0]
    assert (past.period, past.months) == ("2025", None)


def test_a_file_laid_out_in_another_way_gives_no_figure(served):
    path = "/downloads/2026/Merch/im_m/IMDB2609.ZIP"
    good = served[path]
    for wrong in (
        product_trade_files.duties_zip(2026, 9, length=600),
        product_trade_files.duties_zip(2026, 8),
        product_trade_files.duties_zip(2026, 9, rows=product_trade_files.DUTIES * 2),
        # Cut short, and with a byte of the packed file changed.
        good[:-100],
        good.replace(b"IMP_CTY.TXT", b"IMP_XXX.TXT"),
        good[:200_100] + bytes([good[200_100] ^ 255]) + good[200_101:],
    ):
        served[path] = wrong
        cache.clear()
        with pytest.raises(UpstreamError):
            get_duties()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "arguments",
    [
        {"partner": "Ecuador"},
        {"partner": "3310", "year": 2016, "top": 1},
        {"partner": "ecuador", "products": ["00120", "00100"], "year": 2016},
        {"partner": "Ecuador", "flow": "exports"},
    ],
)
def test_scripts_match_the_products(served, arguments, language, tmp_path):
    tool = "census_get_trade_by_product"
    code = reproduce_code(tool, arguments, language).scripts[0].code
    rows = script_rows(code, language, tmp_path)
    result = products(**arguments)
    expected = [result.total, *result.products]
    assert [(r["code"], float(r["value"]), r["name"]) for r in rows] == [
        (p.code, p.value, p.name) for p in expected
    ]
    for row, product in zip(rows, expected, strict=True):
        assert float(row["share_of_value"]) == pytest.approx(
            product.share_of_value, abs=0.01
        )


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize("year", [None, 2025])
def test_scripts_match_the_duties(served, year, language, tmp_path):
    # The scripts look for the newest file from the day they run.
    today = date.today()
    newest = product_trade_files.duties_zip(today.year, today.month)
    folder = f"/downloads/{today.year}/Merch/im_m"
    served[f"{folder}/IMDB{today.year % 100}{today.month:02d}.ZIP"] = newest
    arguments = {"partners": ["Ecuador", "World"]} | ({"year": year} if year else {})
    tool = "census_get_import_duties"
    code = reproduce_code(tool, arguments, language).scripts[0].code
    rows = {(r["code"], r["period"]): r for r in script_rows(code, language, tmp_path)}
    expected = str(year or today.year)
    assert float(rows["3310", expected]["average_duty_rate"]) == 6.25
    assert float(rows["world", expected]["average_duty_rate"]) == 3.125
    assert float(rows["3310", expected]["dutiable_share"]) == 50
    assert len(rows) == 4


def check(value, series, period="2025", **more):
    figure = CitedFigure(
        value=value, source="census", series_id=series, period=period, **more
    )
    return asyncio.run(check_answer("", [figure]))


def test_check_answer_reads_products_and_duties(served):
    fruit = "product/imports/00120/Ecuador"
    assert check("878.6", fruit, unit="million dollars").confirmed == [0]
    assert check("825.1", fruit, unit="million dollars").problems
    assert check("1831842652", "product/imports/all/3310").confirmed == [0]
    rate = "duty/average_duty_rate/Ecuador"
    assert check("6.25", rate, unit="percent").confirmed == [0]
    assert check("10.0", rate, "2026-09", unit="percent").confirmed == [0]
    assert check("12.0", rate, unit="percent").problems


@pytest.fixture
def people(served, monkeypatch):
    """The two ACS tables the profile reads, with made-up numbers."""
    real = acs.get_acs
    lines = {
        "B05006_001": ("Total", {"United States": 900}),
        "B05006_165": (
            f"{BIRTHPLACE} > Ecuador",
            {"United States": 500, "New York": 200, "Texas": 20, "Ohio": None},
        ),
        "B03001_021": (
            "Total > Hispanic or Latino > South American > Ecuadorian",
            {"United States": 1068919},
        ),
    }

    async def get_acs(variables, geographies, years, dataset):
        chosen = [v for v in lines if v.startswith(variables[0])]
        assert chosen, f"the profile asked for {variables}"
        # The real function gives the shape; only the figures are replaced.
        result = await real(["B03001_021"], ["United States"], [2025], dataset)
        [seen], [line] = result.observations, result.variables
        states = geographies == ["all states"]
        return result.model_copy(
            update={
                "variables": [
                    line.model_copy(update={"variable": v, "label": lines[v][0]})
                    for v in chosen
                ],
                "observations": [
                    seen.model_copy(
                        update={"variable": v, "geography": place, "estimate": people}
                    )
                    for v in chosen
                    for place, people in lines[v][1].items()
                    if states == (place != "United States")
                ],
            }
        )

    monkeypatch.setattr(acs, "get_acs", get_acs)
    return served


def test_the_profile_of_ecuador(people):
    result = asyncio.run(country.us_get_country_profile())
    assert result.country == "Ecuador" and not result.missing
    figures = {(f.name, f.period): f for f in result.figures}
    # The last full year, and the months of this one.
    assert round(figures["goods_balance", "2025"].value, 1) == -543.3
    this_year = figures["goods_imports", "2026"]
    assert this_year.months == "January to October"
    rate = figures["average_duty_rate", "2026"]
    assert (rate.value, rate.months) == (6.25, "January to September")
    assert rate.notes == [duties.AVERAGE]
    assert figures["average_duty_rate_world", "2026"].value == 3.12
    born, origin = figures["born_there", "2025"], figures["origin", "2025"]
    assert (born.value, origin.value) == (500, 1068919)
    assert born.margin_of_error and origin.margin_of_error
    assert "never add the two" in origin.notes[0]
    # A state without an estimate is left out, not shown as zero.
    assert [s.state for s in result.states.states] == ["New York", "Texas"]
    assert [(p.flow, p.products[0].name) for p in result.products] == [
        ("imports", "Cocoa beans"),
        ("exports", "Wheat"),
    ]
    assert all(f.citation for f in result.figures)


def test_each_figure_passes_check_answer(people):
    result = asyncio.run(country.us_get_country_profile())
    figures = [
        CitedFigure(value=f.value, period=f.period, **f.check)
        for f in result.figures
        if f.name.startswith("goods") or "dut" in f.name
    ]
    checked = asyncio.run(check_answer("", figures))
    assert checked.confirmed == list(range(len(figures))), checked.problems


def test_a_part_that_fails_is_named_and_the_rest_is_given(people):
    del people["/downloads/2026/Merch/im_m/IMDB2609.ZIP"]
    result = asyncio.run(country.us_get_country_profile("Ecuador"))
    assert [m.label for m in result.missing] == ["Duties on imports"]
    assert {f.name for f in result.figures} >= {"goods_balance", "born_there"}


@pytest.mark.parametrize(
    "question, tool, arguments",
    [
        (
            "What does the US import from Ecuador?",
            "census_get_trade_by_product",
            {"partner": "Ecuador", "flow": "imports"},
        ),
        (
            "What are the main US exports to Ecuador in 2024?",
            "census_get_trade_by_product",
            {"partner": "Ecuador", "flow": "exports", "year": 2024},
        ),
        (
            "¿Qué arancel pagaron los productos de Ecuador en 2025?",
            "census_get_import_duties",
            {"partners": ["Ecuador", "World"], "year": 2025},
        ),
        ("Tell me about Ecuador", "us_get_country_profile", {"country": "Ecuador"}),
        (
            "Dame un perfil de Ecuador y Estados Unidos",
            "us_get_country_profile",
            {"country": "Ecuador"},
        ),
    ],
)
def test_plans(question, tool, arguments):
    planned = [
        (step.tool, step.arguments)
        for topic in plan_query(question).topics
        for step in topic.steps
    ]
    assert (tool, arguments) in planned
