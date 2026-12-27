"""The profile of a place, over real answers of the agencies cut to a few rows.

`place_answers.json` holds them by address, read on 2026-12-26. An address it lacks does
not exist, as on the agencies' sites.
"""

import asyncio
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest
import xlwt

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import http
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.planner.tools import plan_query
from unitedstats.profile import places, tools
from unitedstats.profile.compare import by_intervals, by_margins
from unitedstats.profile.schemas import Estimate
from unitedstats.profile.tools import us_get_place_profile
from unitedstats.reproduce.tools import reproduce_code

FILE = Path(__file__).parent / "place_answers.json"
ANSWERS = json.loads(FILE.read_text(encoding="utf-8"))


def _sheet(rows):
    book = xlwt.Workbook()
    sheet = book.add_sheet("est")
    for number, row in enumerate(rows):
        for column, value in enumerate(row):
            sheet.write(number, column, value)
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def _zipped(name, text):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(name, text)
    return file.getvalue()


def content(key):
    text = ANSWERS[key]
    if key.endswith(".xls"):
        return _sheet(json.loads(text))
    if key.endswith(".zip"):
        return _zipped(key.rpartition("/")[2].replace(".zip", ".csv"), text)
    return text.encode()


@pytest.fixture
def broken(monkeypatch):
    """Words of the addresses that fail, and how: an error, or 'hangs'."""
    faults = {}

    async def send(method, url, timeout, past_end, **sent):
        for word, fault in faults.items():
            if word in url:
                if fault == "hangs":
                    await asyncio.sleep(3600)
                raise fault
        key = url.split("&startdate")[0]
        if "data.cdc.gov" in url:
            key = json.dumps([url, sent], sort_keys=True)
        if key not in ANSWERS:
            raise NotFound(f"{url} does not exist (HTTP 404).")
        return httpx.Response(200, content=content(key))

    monkeypatch.setattr(http, "_send", send)
    return faults


def profile(place):
    return asyncio.run(us_get_place_profile(place))


def by_name(result):
    return {figure.name: figure for figure in result.figures}


def test_a_county(broken):
    result = profile("cook county, il")
    assert (result.place, result.level) == ("Cook County, Illinois", "county")
    figures = by_name(result)
    assert len(figures) == 15 and not result.missing

    income = figures["median_household_income"]
    assert (income.place.value, income.place.margin_of_error) == (87711, 1919)
    assert (income.reference.value, income.reference.margin_of_error) == (84780, 215)
    assert (income.period, income.comparison) == ("2025", "above")
    # Census gave these lines other numbers in 2025, so they are found by their labels.
    assert figures["bachelors_degree"].place.value == 44.43
    assert figures["poverty_rate"].place.low == 13.1
    assert "SAIPE" in figures["poverty_rate"].label
    assert figures["population"].comparison == "not compared"
    # The interval of the county, 27.7 to 34.6, holds that of the nation.
    assert figures["obesity"].comparison == "no clear difference"
    assert figures["good_air_days"].reference is None
    assert figures["area_in_drought"].period == "2026-12-22"

    assert "LAUCN170310000000003" in result.elsewhere[0]
    assert "bls_get_series" in result.elsewhere[0]
    assert all(figure.citation and figure.why for figure in result.figures)
    assert any(p.notice and "Drought Monitor" in p.notice for p in result.provenance)
    assert len({p.url for p in result.provenance}) == len(result.provenance)
    assert len(result.model_dump_json()) < 40_000


def test_a_state(broken):
    result = profile("Texas")
    figures = by_name(result)
    assert len(figures) == 15 and not result.missing
    assert "ACS" in figures["poverty_rate"].label
    assert "not the official" in " ".join(figures["poverty_rate"].notes)
    prices = figures["house_price_change"]
    assert (prices.place.value, prices.reference.value) == (1.45, 2.52)
    assert prices.comparison == "not compared"
    # CDC has no U.S. rate in the survey of the states.
    obesity = figures["obesity"]
    assert "Median of the states" in obesity.reference_is
    assert obesity.comparison == "not compared"
    assert "good_air_days" not in figures
    assert "LASST480000000000003" in result.elsewhere[0]


def test_a_small_county_takes_five_years_for_both(broken):
    result = profile("48301")
    figures = by_name(result)
    income = figures["median_household_income"]
    assert income.period == "2020-2024"
    assert income.reference.value == 80734
    assert "five years" in " ".join(income.notes)
    # None in a sample of a few dozen people is no proof of a difference.
    degree = figures["bachelors_degree"]
    assert (degree.place.value, degree.place.margin_of_error) == (0, 48.39)
    assert degree.comparison == "no clear difference"
    reasons = {m.label: m.reason for m in result.missing}
    assert "too few sample" in reasons["Median gross rent"]
    assert "Loving County" in reasons["Adults with obesity"]
    assert "no monitor" in reasons["Days with good air"]


def test_the_figures_pass_check_answer_and_have_scripts(broken):
    for place in ("Cook County, Illinois", "Texas"):
        result = profile(place)
        cited = [
            CitedFigure(
                **{"geography": place}
                | {"value": figure.place.value, "period": figure.period}
                | figure.check
            )
            for figure in result.figures
        ]
        checked = asyncio.run(check_answer(f"Tell me about {place}", cited))
        assert not checked.problems and not checked.not_checked
        for figure in result.figures:
            code = reproduce_code(figure.tool, figure.arguments, "python")
            assert code.scripts


def test_one_source_down(broken):
    broken["data.cdc.gov"] = UpstreamUnavailable("data.cdc.gov is down.")
    broken["file_list.csv"] = UpstreamError("Not laid out as expected.")
    result = profile("Cook County, Illinois")
    assert {m.label: m.reason for m in result.missing} == {
        "Adults with obesity, and adults who smoke": "data.cdc.gov is down.",
        "Days with good air": "Not laid out as expected.",
    }
    assert len(result.figures) == 12


def test_a_site_that_hangs_does_not_take_the_others_with_it(broken, monkeypatch):
    broken["census.gov"] = "hangs"
    monkeypatch.setattr(tools, "SECONDS", 3)
    result = profile("Cook County, Illinois")
    assert set(by_name(result)) == {
        "obesity",
        "smoking",
        "good_air_days",
        "area_in_drought",
    }
    assert len(result.missing) == 8
    assert {m.reason for m in result.missing} == {
        "The agency's site did not answer in time."
    }


@pytest.mark.parametrize(
    "text, name",
    [
        ("Texas", "Texas"),
        ("48", "Texas"),
        ("Washington, D.C.", "District of Columbia"),
        ("11001", "District of Columbia"),
        ("COOK COUNTY, IL", "Cook County, Illinois"),
        ("0500000US17031", "Cook County, Illinois"),
        ("St. Mary's County, Maryland", "St. Mary's County, Maryland"),
    ],
)
def test_places(text, name):
    assert places.find(text).name == name


@pytest.mark.parametrize(
    "text, error, words",
    [
        ("", InvalidInput, "Give a state or a county"),
        ("x" * 5000, InvalidInput, "at most 100"),
        ("Cook County", InvalidInput, "Cook County, Illinois"),
        ("Houston, Texas", NotFound, "Houston County, Texas"),
        ("Hartford County, Connecticut", NotFound, "planning region"),
    ],
)
def test_places_it_refuses(text, error, words):
    with pytest.raises(error, match=words):
        places.find(text)


def test_a_place_without_margins_is_not_compared():
    known, bare = Estimate(value=10, margin_of_error=1), Estimate(value=20)
    assert by_margins(bare, known).comparison == "not compared"
    assert by_intervals(bare, Estimate(value=1, low=0, high=2)).comparison == (
        "not compared"
    )


@pytest.mark.parametrize(
    "question, place",
    [
        ("tell me about cook county in illinois.", "Cook County, Illinois"),
        # Three states have one, and the tool says which.
        ("Tell me about Cook County", "Cook County"),
        ("How does Ohio compare with the rest of the country?", "Ohio"),
        ("Háblame del condado de Cook en Illinois", "Cook County, Illinois"),
    ],
)
def test_plans(question, place):
    topic = plan_query(question).topics[0]
    assert topic.label.startswith("Key figures of a state")
    assert [(s.tool, s.arguments) for s in topic.steps] == [
        ("us_get_place_profile", {"place": place})
    ]


@pytest.mark.parametrize(
    "question",
    [
        "Tell me about Texas unemployment",
        "Tell me about the poorest county in Texas",
        "Tell me about Houston, Texas",
    ],
)
def test_a_question_on_one_topic_is_not_a_profile(question):
    steps = [s.tool for t in plan_query(question).topics for s in t.steps]
    assert "us_get_place_profile" not in steps
