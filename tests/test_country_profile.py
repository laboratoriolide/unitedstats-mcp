"""Trade by product, its duties and the profile of a country, over small made-up files."""

import asyncio
from datetime import UTC, datetime

import census_files
import product_trade_files
import pytest
from local_server import serve
from script_runner import script_rows

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.census import acs, constants, product_trade
from unitedstats.chart.points import read
from unitedstats.chart.shapes import SHAPES
from unitedstats.core import cache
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
        monkeypatch.setattr(constants, "IMPORT_PRODUCTS_PAGE", f"{url}/IMDB.html")
        monkeypatch.setattr(constants, "EXPORT_PRODUCTS_PAGE", f"{url}/EXDB.html")
        monkeypatch.setattr(constants, "PRODUCT_FILES", f"{url}/files")

        class Today(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 31, tzinfo=UTC)

        monkeypatch.setattr(acs, "datetime", Today)
        cache.clear()
        yield files


def products(partner="Ecuador", flow="imports", **asked):
    settings = {"year": None, "digits": 4, "products": None, "top": 10} | asked
    return asyncio.run(product_trade.get_products(partner, flow, **settings))


def test_imports_with_their_duties(served):
    result = products()
    assert (result.partner, result.period, result.months) == ("Ecuador", "2025", None)
    total = result.total
    assert (total.value, total.dutiable_value, total.calculated_duty) == (
        2000,
        1250,
        125,
    )
    # Of all the imports, not of the dutiable ones.
    assert total.average_duty_rate == 6.25
    # Both districts count, the other country does not, and equal values go by code.
    assert [(p.code, p.value, p.average_duty_rate) for p in result.products] == [
        ("0306", 1000, 10.0),
        ("0803", 1000, 2.5),
    ]
    assert result.products[0].name.startswith("CRUSTACEANS")
    assert product_trade.DUTY in result.warnings


def test_detail_and_chosen_products(served):
    ten = products(digits=10, top=1)
    assert (ten.products[0].code, ten.total_products) == ("0306170004", 2)
    assert ten.products[0].name == "SHRIMP, FROZEN, COUNT SIZE UNDER 33"
    chosen = products(products=["08.03", "0306.17", "99"])
    assert {p.code: p.value for p in chosen.products} == {"0803": 1000, "030617": 1000}
    assert any("no imports under 99" in w for w in chosen.warnings)
    with pytest.raises(NotFound):
        products(products=["99"])


def test_exports_of_a_year_that_is_not_over(served):
    result = products(flow="exports")
    assert (result.period, result.months) == ("2026", "January to February")
    assert (result.total.value, result.total.calculated_duty) == (7, None)
    assert any("Do not compare" in w for w in result.warnings)
    assert "January to February 2026" in result.citation


def test_what_is_refused(served):
    for asked in ({"digits": 5}, {"top": 0}, {"products": ["shrimp"]}):
        with pytest.raises(InvalidInput):
            products(**asked)
    with pytest.raises(InvalidInput, match="group of countries"):
        products("European Union")
    with pytest.raises(NotFound, match="2024 to 2025"):
        products(year=2012)


def test_a_file_laid_out_in_another_way_gives_no_figure(served):
    path = "/files/2025/Merch/im_m/IMDB2512.ZIP"
    for wrong in (
        product_trade_files.imports_zip(2025, 12, length=700),
        product_trade_files.imports_zip(2025, 11),
        b"PK not a zip",
    ):
        served[path] = wrong
        cache.clear()
        with pytest.raises(UpstreamError):
            products()
    served["/IMDB.html"] = b"<html>Moved</html>"
    cache.clear()
    with pytest.raises(UpstreamError, match="no longer lists"):
        products()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "arguments",
    [
        {"partner": "Ecuador"},
        {"partner": "3310", "year": 2024, "digits": 10, "top": 1},
        {"partner": "ecuador", "products": ["0803", "03"]},
        {"partner": "Ecuador", "flow": "exports", "digits": 2},
    ],
)
def test_scripts_match_the_tool(served, arguments, language, tmp_path):
    tool = "census_get_trade_by_product"
    code = reproduce_code(tool, arguments, language).scripts[0].code
    rows = script_rows(code, language, tmp_path)
    result = products(**{"flow": "imports"} | arguments)
    expected = [result.total, *result.products]
    assert [r["code"] for r in rows] == [p.code for p in expected]
    for row, product in zip(rows, expected, strict=True):
        assert float(row["value"]) == product.value
        assert row["name"] == product.name
        assert float(row["share_of_value"]) == pytest.approx(
            product.share_of_value, 0.1
        )
        if product.average_duty_rate is not None:
            rate = float(row["average_duty_rate"])
            assert rate == pytest.approx(product.average_duty_rate)


def test_a_chart_of_the_products(served):
    answer = products().model_dump(mode="json")
    shape = SHAPES["census_get_trade_by_product"]
    drawing = read(answer, shape, "average_duty_rate", {"partner": "Ecuador"})
    assert [point.value for point in drawing.points] == [10.0, 2.5]


def check(value, series, period="2025", **more):
    figure = CitedFigure(
        value=value, source="census", series_id=series, period=period, **more
    )
    return asyncio.run(check_answer("", [figure]))


def test_check_answer_reads_products(served):
    rate = "product/imports/average_duty_rate/0306/Ecuador"
    assert check("10.0", rate, unit="percent").confirmed == [0]
    assert check("12.0", rate, unit="percent").problems
    assert check("2000", "product/imports/value/all/3310").confirmed == [0]
    assert check("5", "product/exports/calculated_duty/all/Ecuador").problems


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
    assert figures["average_duty_rate", "2025"].value == 6.25
    assert product_trade.AVERAGE in figures["average_duty_rate", "2025"].notes
    born, origin = figures["born_there", "2025"], figures["origin", "2025"]
    assert (born.value, origin.value) == (500, 1068919)
    assert born.margin_of_error and origin.margin_of_error
    assert "never add the two" in origin.notes[0]
    # A state without an estimate is left out, not shown as zero.
    assert [s.state for s in result.states.states] == ["New York", "Texas"]
    assert {p.flow: p.period for p in result.products} == {
        "imports": "2025",
        "exports": "2026",
    }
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
    del people["/files/2025/Merch/im_m/IMDB2512.ZIP"]
    result = asyncio.run(country.us_get_country_profile("Ecuador"))
    assert [m.label for m in result.missing] == ["Imports by product and duties"]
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
            "census_get_trade_by_product",
            {"partner": "Ecuador", "flow": "imports", "year": 2025},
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
