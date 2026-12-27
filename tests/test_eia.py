"""EIA's files, made small, with figures that the real ones had on 2026-12-26."""

import asyncio
import io
from datetime import UTC, date, datetime

import pytest
import xlwt
from openpyxl import Workbook

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import Download
from unitedstats.eia import files
from unitedstats.eia.constants import ELECTRICITY, MEASURES
from unitedstats.eia.energy import get_energy, resolve
from unitedstats.planner.tools import plan_query

NOW = datetime(2026, 12, 26, tzinfo=UTC)
PAGE = b"""
<a href="xls/861/HS861 2010-.xlsx"> <a href="xls/861/HS861 1960-1989.xlsx">
<a href="xls/861m/HS861M 2010-.xlsx"> <a href="xls/861m/HS861M 1990-2009.xlsx">
<a href="annual_generation_state.xlsx"> <a href="generation_monthly.xlsx">
"""


def xlsx(**sheets):
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name.replace("__", "-").replace("_and_", " "))
        for row in rows:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def xls(rows):
    book = xlwt.Workbook()
    cover = book.add_sheet("Contents")
    cover.write(0, 1, "Release Date:")
    cover.write(0, 2, "12/22/2026")
    sheet = book.add_sheet("Data 1")
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            if value is not None:
                sheet.write(i, j, value)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


SECTORS = ("RESIDENTIAL", "COMMERCIAL", "INDUSTRIAL", "TRANSPORTATION", "TOTAL")


def sales(labels, *rows):
    """Four columns for each sector. The rows give the price of homes and of trains."""
    empty = [None] * len(labels)
    names = ["Revenue", "Sales", "Customers", "Price"]
    units = ["Thousand Dollars", "Megawatthours", "Count", "Cents/kWh"]
    head = [
        [*empty, *(x for s in SECTORS for x in (s, None, None, None))],
        [*empty, *names * 5],
        [*labels, *units * 5],
    ]
    body = [
        [*r[:-2], 1, 2000, 3, r[-2], *[1, 2, 3, 99] * 2, 0, 0, 0, r[-1], 1, 2, 3, 99]
        for r in rows
    ]
    return [*head, *body, ["A note about Puerto Rico"]]


STATE = ("Year", "Month", "State", "Data Status")
US = ("Year", "MONTH", "Data Status")
TOTAL = "Total Electric Power Industry"
MAKERS = "Electric Generators, Electric Utilities"
FILES = {
    "HS861M%202010-.xlsx": xlsx(
        Monthly__States=sales(
            STATE,
            (2026, 1, "TX", "Preliminary", 15.51, 0),
            (2010, 1, "TX", "Final", 10.61, "."),
        ),
        US__YTD=sales(
            US,
            (2026, ".", "Preliminary", 18.224774, 14),
            (2026, 1, "Preliminary", 17.236512, 14),
        ),
    ),
    "HS861M%201990-2009.xlsx": xlsx(
        Monthly=sales(STATE, (2009, 12, "TX", "Final", 11.5, 0)),
        US__YTD=sales(US, (2009, 12, "Final", 10.898642, 10.5)),
    ),
    "annual_generation_state.xlsx": xlsx(
        Net_Generation=[
            ["A title"],
            ["YEAR", "STATE", "TYPE OF PRODUCER", "ENERGY SOURCE"]
            + ["GENERATION (Megawatthours)"],
            [2025, "US-Total", TOTAL, "Coal", 734928492],
            [2025, "US-Total", MAKERS, "Coal", 5],
            [1990, "US-TOTAL", TOTAL, "Coal", 1594011479],
        ]
    ),
    "generation_monthly.xlsx": xlsx(
        **{
            "2005__2007_FINAL": [
                ["YEAR", "MONTH", "STATE", "TYPE OF PRODUCER", "ENERGY SOURCE"]
                + ["GENERATION\n(Megawatthours)"],
                [2006, 9, "US-TOTAL", TOTAL.lower(), "Coal", 161389846],
                [2005, 9, "US-TOTAL", TOTAL, "Coal", 1],
            ],
        }
    ),
    "PET_PRI_GND_A_EPMR_PTE_DPGAL_W.xls": xls(
        [
            ["Back to Contents"],
            ["Sourcekey", "EMM_EPMR_PTE_NUS_DPG", "EMM_EPMR_PTE_SFL_DPG"],
            ["Date", *["Weekly Retail Gasoline Prices  (Dollars per Gallon)"] * 2],
            # Excel counts the days from the end of 1899.
            *(
                [(date(2026, 12, day) - date(1899, 12, 30)).days, *prices]
                for day, *prices in (
                    (7, 3.4, None),
                    (14, 3.393, 3.261),
                    (21, 3.324, None),
                )
            ),
        ]
    ),
    "CO2_source.xlsx": xlsx(
        Contents=[["Release date: June 26, 2026"]],
        Natural_and_gas=[
            ["Natural gas total CO2 emissions, million metric tons CO2"],
            [],
            ["State", 2023, 2024, None],
            ["TX", 273.95, 283.33, None],
            ["US", 1761.995, None, None],
        ],
        Total=[
            ["Total, million metric tons CO2"],
            [],
            ["State", 2024],
            ["TX", 679.932],
        ],
    ),
}


@pytest.fixture(autouse=True)
def eia(monkeypatch):
    async def get_page(url):
        assert url == ELECTRICITY
        return Download(PAGE, NOW)

    async def get_file(url):
        return Download(FILES[url.rsplit("/", 1)[1]], NOW, NOW)

    monkeypatch.setattr(files, "get_page", get_page)
    monkeypatch.setattr(files, "get_file", get_file)
    cache.clear()
    yield
    cache.clear()


def get(measure, *places, **more):
    return asyncio.run(get_energy(resolve(measure, list(places), **more)))


def figures(result):
    return {
        (s.place, s.category): {o.period: o.value for o in s.observations}
        for s in result.series
    }


def test_electricity_prices():
    """From two files, without the year so far, and without a price of 0."""
    kinds = ["residential", "transportation"]
    result = get("electricity_price", "US", "TX", categories=kinds, start="2009")
    assert figures(result) == {
        ("United States", "residential"): {"2009-12": 10.9, "2026-01": 17.24},
        ("United States", "transportation"): {"2009-12": 10.5, "2026-01": 14},
        ("Texas", "residential"): {"2009-12": 11.5, "2010-01": 10.61, "2026-01": 15.51},
    }
    assert result.preliminary_from == "2026-01"
    assert any("had no customers" in text for text in result.warnings)


def test_generation_is_of_all_producers():
    more = {"categories": ["coal"], "start": "1990"}
    result = get("electricity_generation", "US", frequency="annual", **more)
    made = {"1990": 1594011.479, "2025": 734928.492}
    assert figures(result) == {("United States", "coal"): made}
    more = {"categories": ["coal"], "start": "2006", "end": "2006"}
    result = get("electricity_generation", "US", **more)
    assert figures(result) == {("United States", "coal"): {"2006-09": 161389.846}}


def test_fuel_prices():
    result = get("gasoline_price", "US", "Florida", start="2026-12")
    assert figures(result) == {
        ("United States", None): {
            "2026-12-07": 3.4,
            "2026-12-14": 3.393,
            "2026-12-21": 3.324,
        },
        ("Florida", None): {"2026-12-07": None, "2026-12-14": 3.261},
    }
    assert result.edition == "2026-12-22"


def test_another_unit_is_an_error(monkeypatch):
    changed = MEASURES["gasoline_price"]._replace(written="(Dollars per Liter)")
    monkeypatch.setitem(MEASURES, "gasoline_price", changed)
    with pytest.raises(UpstreamError, match=r"is not in \(Dollars per Liter\)"):
        get("gasoline_price", "US")


def test_emissions():
    result = get("co2_emissions", "TX", "US", categories=["natural_gas", "all"])
    assert figures(result) == {
        ("Texas", "natural_gas"): {"2023": 273.95, "2024": 283.33},
        ("Texas", "all"): {"2024": 679.932},
        ("United States", "natural_gas"): {"2023": 1761.995},
    }


def test_check_answer_reads_cents():
    figure = CitedFigure(
        value="15.51",
        unit="cents per kilowatthour",
        period="2026-01",
        source="eia",
        series_id="electricity_price/residential/Texas",
    )
    good = asyncio.run(check_answer("What is it?", [figure]))
    assert good.confirmed and not good.problems and not good.not_checked
    wrong = figure.model_copy(update={"value": "51.15"})
    assert asyncio.run(check_answer("What is it?", [wrong])).problems


@pytest.mark.parametrize(
    ("question", "arguments"),
    [
        (
            "How much of the electricity in Ohio comes from coal?",
            {
                "measure": "electricity_generation",
                "places": ["Ohio"],
                "categories": ["all", "coal"],
            },
        ),
        (
            "Crude oil production in Texas in 2024",
            {
                "measure": "crude_oil_production",
                "places": ["Texas"],
                "frequency": "annual",
                "start": "2024",
                "end": "2024",
            },
        ),
        # The consumer price index answers this.
        ("How much has electricity gone up?", None),
    ],
)
def test_plan(question, arguments):
    steps = [s for topic in plan_query(question).topics for s in topic.steps]
    asked = [s.arguments for s in steps if s.tool == "eia_get_energy"]
    assert asked == ([arguments] if arguments else [])
