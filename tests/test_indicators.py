"""Offline tests of Census's economic indicators."""

import asyncio
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

import pytest
from indicator_files import FILES, HV, MARTS
from script_runner import script_rows

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.census import archive, files, indicators
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import Download
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

SALES = "MARTS/44X72/SM/US/SA"
STARTS = "RESCONST/ASTARTS/TOTAL/US/SA"


@pytest.fixture(autouse=True)
def downloads(monkeypatch):
    cache.clear()
    urls = []

    async def get_file(url):
        urls.append(url)
        return Download(FILES[url], datetime(2026, 12, 25, tzinfo=UTC))

    monkeypatch.setattr(files, "get_file", get_file)
    yield urls
    cache.clear()


def get(*args):
    return asyncio.run(indicators.get_indicators(*args))


def search(query):
    return [m.indicator for m in asyncio.run(indicators.search(query)).matches]


def test_adjusted_and_unadjusted_are_two_series():
    adjusted, raw = get([SALES, "marts/44x72/sm/us/nsa"], 2026, 2026).series
    assert (adjusted.seasonally_adjusted, raw.seasonally_adjusted) == (True, False)
    assert adjusted.observations[0].value == 748700
    assert raw.observations[0].value == 760100
    assert ", seasonally adjusted, series MARTS/44X72/SM/US/SA" in adjusted.citation
    assert "not seasonally adjusted" in raw.citation


def test_the_old_file_goes_when_census_publishes(monkeypatch):
    class HourBefore(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 23, 12, 35, tzinfo=UTC)

    monkeypatch.setattr(cache, "datetime", HourBefore)
    monkeypatch.setattr(cache.time, "monotonic", lambda: 0.0)
    asyncio.run(indicators.load("MARTS"))
    assert cache._store[indicators.URL + "MARTS"].expires == 60 * 60


def test_titles_units_and_errors():
    def about(name):
        [series] = get([name], 2025, 2026).series
        newest = series.observations[0]
        return series.title, series.units, newest.period, newest.value

    assert about(SALES)[:2] == (
        "Retail Trade and Food Services: Sales - Monthly",
        "Millions of dollars",
    )
    # Z rounds to zero.
    assert about("MARTS/44X72/MPCSM/US/SA")[1:] == ("Percent", "2026-11", 0.0)
    assert about(STARTS)[1:] == ("Thousands of units, annual rate", "2026-11", 1191)
    assert about("RESCONST/STARTS/TOTAL/NO/NSA") == (
        "Housing Units Started: Total Units, Northeast",
        "Thousands of units",
        "2026-11",
        9.1,
    )
    assert about("HV/RATE/HOR/US/NSA")[0] == "Homeownership Rate"

    [sales] = get([SALES], 2026, 2026).series
    assert sales.sampling_error_is == "CV of Sales - Monthly"
    assert [o.sampling_error for o in sales.observations] == [0.5, None]
    assert "updated 2026-12-16" in sales.citation


def test_newest_month_is_marked_and_withheld_ones_reported():
    assert "2026-11 is advance" in get([SALES], 2026).warnings[0]
    assert not get([SALES], 2025, 2025).warnings
    assert not get(["HV/RATE/HOR/US/NSA"], 2026).warnings
    assert "withholds" in get(["MRTS/454/SM/US/NSA"], 2025, 2026).warnings[0]


def test_quarters_of_the_housing_survey_that_do_not_compare():
    def said(start, end):
        return " ".join(indicators.survey_warnings(["HV"], start, end))

    assert "67 percent in 2020-Q2" in said(2019, 2020) and "October" in said(2025, 2026)
    assert not said(2015, 2019) and not said(2022, 2024) and not said(2026, 2026)
    assert not indicators.survey_warnings(["MARTS"], 2020, 2025)
    home = "HV/RATE/HOR/US/NSA"
    assert "November and December only" in get([home], 2025).warnings[-1]
    arguments = {"indicators": [home], "start_year": 2020, "end_year": 2021}
    notes = reproduce_code("census_get_indicators", arguments).notes
    assert any("visits to homes stopped" in note for note in notes)


def test_permits_are_revised_before_the_next_release():
    assert "permits some days before" in get([STARTS], 2026).warnings[0]


def test_provenance_and_cache(downloads):
    result = get([SALES, STARTS], 2026)
    assert "name the U.S. Census Bureau and the program" in result.provenance.licence
    assert result.provenance.url.count("programCode=") == 2
    assert not result.provenance.cached
    assert get([SALES], 2026).provenance.cached and len(downloads) == 2


def test_wrong_requests():
    assert "not in Census's MARTS file" in get([SALES, "MARTS/1/SM/US/SA"]).warnings[-1]
    with pytest.raises(NotFound, match="runs from 2025-11 to 2026-11"):
        get([SALES], 1990, 1991)
    for arguments in (
        ([],),
        (['X"); import os #'],),
        (["NOPE/44X72/SM/US/SA"],),
        (["MARTS/44X72/SM/US"],),
        ([SALES], 2026, 2020),
        ([f"MARTS/{n}/SM/US/SA" for n in range(26)],),
    ):
        with pytest.raises(InvalidInput):
            get(*arguments)


def test_too_many_values(monkeypatch):
    monkeypatch.setattr(indicators, "MAX_OBSERVATIONS", 1)
    with pytest.raises(InvalidInput, match="2 values"):
        get([SALES], 2026, 2026)


def test_search():
    assert search("retail sales")[0] == SALES
    assert search("online sales")[0] == "MARTS/454/SM/US/SA"
    assert search("housing starts")[0] == STARTS
    assert search("housing starts in the Northeast")[0] == (
        "RESCONST/STARTS/TOTAL/NO/NSA"
    )
    assert search("construction spending")[0] == "VIP/AXXXX/T/US/SA"
    assert search("homeownership rate")[0].startswith("HV/RATE/")
    assert search("zebra") == []
    assert SALES in search("")


def test_changed_layout(monkeypatch):
    async def get_file(url):
        return Download(b"not a zip", datetime(2026, 12, 25, tzinfo=UTC))

    with pytest.raises(ValueError, match="data columns"):
        text = MARTS.replace("per_idx,cat_idx", "cat_idx,per_idx")
        indicators.parse_csv(text.encode(), "MARTS")
    monkeypatch.setattr(files, "get_file", get_file)
    with pytest.raises(UpstreamError, match="not laid out as expected"):
        get([SALES])


def test_archive_ignores_a_new_zip_of_the_same_data(monkeypatch):
    kept = {f.file_id: f for f in archive.ARCHIVED}
    homes = kept["census-indicators-hv"]

    async def get_file(url):
        now = datetime.now(UTC)
        return Download(FILES[url], now, now)

    monkeypatch.setattr(archive, "get_file", get_file)
    download = asyncio.run(homes.download())
    assert download.content == HV.encode() and download.last_modified is None
    reading = homes.read(download.content, homes.example_series)
    assert reading.values["2026-Q3"] == 65.3
    assert homes.read(download.content, "NOPE") is None


def check(series_id, value, period, question="What is it now?", **more):
    figure = CitedFigure(
        source="census",
        series_id=f"indicator/{series_id}",
        value=value,
        period=period,
        **more,
    )
    return asyncio.run(check_answer(question, [figure]))


@pytest.mark.parametrize(
    "series_id, value, period, more",
    [
        (SALES, "748.7", "2026-11", {"unit": "billion dollars"}),
        (SALES, "6.2", "2026-11", {"measure": "percent_change_12_months"}),
        ("MARTS/44X72/MPCSM/US/SA", "0.0", "2026-11", {"unit": "percent"}),
        (STARTS, "1,191,000", "2026-11", {}),
        (STARTS, "-7.1", "2026-11", {"measure": "percent_change"}),
        ("HV/RATE/HOR/US/NSA", "65.3", "2026-Q3", {"margin_of_error": "0.5"}),
    ],
)
def test_right_figures_are_confirmed(series_id, value, period, more):
    result = check(series_id, value, period, **more)
    assert result.confirmed == [0], result.problems


@pytest.mark.parametrize(
    "series_id, value, period, more, problem",
    [
        (SALES, "760.1", "2026-11", {"unit": "billion"}, "value"),
        (SALES, "748.7", "2026-11", {"unit": "million"}, "scale"),
        (
            SALES,
            "748,700",
            "2026-11",
            {"unit": "million", "seasonally_adjusted": False},
            "seasonal_adjustment",
        ),
        (
            "RESCONST/STARTS/TOTAL/US/NSA",
            "-17.6",
            "2026-11",
            {"measure": "percent_change"},
            "seasonal_adjustment",
        ),
        (STARTS, "1,282", "2026-10", {"unit": "thousand"}, "newer_period"),
        (STARTS, "1,191", "2026-11", {"unit": "thousand", "geography": "Texas"},
         "geography"),
        ("HV/RATE/HOR/US/NSA", "65.3", "2026-Q3", {"margin_of_error": "0.1"},
         "margin_of_error"),
        ("MARTS/NOPE/SM/US/SA", "1", "2026-11", {}, "series"),
    ],
)  # fmt: skip
def test_wrong_figures_are_caught(series_id, value, period, more, problem):
    result = check(series_id, value, period, **more)
    assert problem in [p.check for p in result.problems], result


def test_preliminary_and_adjusted_twin():
    notes = " ".join(n.note for n in check(STARTS, "1191000", "2026-11").notes)
    assert "preliminary" in notes and "seasonally adjusted" in notes
    names = asyncio.run(indicators.load("RESCONST")).value.series
    twin = indicators.adjusted_twin("RESCONST/STARTS/TOTAL/US/NSA", names)
    assert twin == STARTS
    names = asyncio.run(indicators.load("HV")).value.series
    twin = indicators.adjusted_twin("HV/RATE/HOR/US/NSA", names)
    assert twin == "HV/RATE/SAHOR/US/SA"


@pytest.mark.parametrize(
    "question, label",
    [
        ("How much did retail sales grow last month?", "Retail sales"),
        ("How many housing starts were there?", "Home building"),
        ("Are building permits falling?", "Home building"),
        ("How much was spent on construction?", "Construction spending"),
        ("What is the homeownership rate?", "Homeownership"),
        ("What is the rental vacancy rate?", "Homeownership"),
    ],
)
def test_plans(question, label):
    topics = plan_query(question).topics
    assert topics[0].label.startswith(label)
    for step in topics[0].steps:
        indicators.read_names(step.arguments["indicators"])


def test_plans_with_a_year_or_a_state():
    [topic] = plan_query("What were retail sales in 2025?").topics
    assert topic.steps[0].arguments["start_year"] == 2024
    [topic] = plan_query("What is the homeownership rate in Texas?").topics
    assert topic.steps[0].tool == "census_get_acs"
    assert topic.steps[0].arguments["geographies"] == ["Texas"]


NEW_HOMES = "RESSALES/ASOLD/TOTAL/US/SA"
APPLICATIONS = "BFS/TOTAL/BA_BA/US/SA"


def test_new_home_sales():
    names = [NEW_HOMES, "RESSALES/SOLD/TOTAL/US/NSA", "RESSALES/SOLD/MEDIAN/US/NSA"]
    result = get([*names, "RESSALES/FORSALE/MONSUP/US/SA"], 2026)
    rate, count, price, supply = result.series
    assert [s.observations[0].value for s in result.series] == [562, 38, 411800, 10.1]
    assert rate.units == "Thousands of units, annual rate"
    assert count.units == "Thousands of units" and not count.seasonally_adjusted
    assert price.units == "Dollars" and price.title.endswith("Median Sales Price")
    assert supply.units == "Months"
    warnings = " ".join(result.warnings)
    assert "next three releases, total sales by 6.7 percent" in warnings
    # 562 less and plus 1.645 times 8 percent.
    assert "interval of 562 in 2026-11 is about 488 to 636" in warnings
    assert "National Association of Realtors" in warnings
    assert "not adjusted for season" in warnings
    assert "MONSUP/US/SA: the 90 percent" not in warnings


def test_business_applications():
    result = get([APPLICATIONS, "BFS/TOTAL/BA_BA/TX/SA", "BFS/NAICS72/BA_BA/US/SA"])
    nation, texas, restaurants = result.series
    assert (nation.title, nation.units) == ("Business Applications", "Number")
    assert texas.title == "Business Applications, Texas"
    assert restaurants.title == "Accommodation and Food Services: Business Applications"
    assert [s.observations[0].value for s in result.series] == [513508, 49159, 25206]
    assert nation.sampling_error_is is None
    warnings = " ".join(result.warnings)
    assert "not a business that opened" in warnings
    assert "not an annual rate" in warnings
    assert "December 30, 2025" in warnings
    assert "internet" not in warnings and "projection" not in warnings
    propensity = " ".join(get(["BFS/TOTAL/BA_HBA/US/SA"]).warnings)
    assert "leave out corporations in internet sales" in propensity


def test_formations_say_where_the_projection_starts():
    result = get(["BFS/TOTAL/BF_SBF4Q/US/SA"], 2023)
    assert "up to 2023-12. The figures after it are proj" in result.warnings[0]
    [duration] = get(["BFS/TOTAL/BF_DUR4Q/US/NSA"], 2023).series
    assert (duration.units, duration.observations[0].value) == ("Quarters", 1.61)
    with pytest.raises(NotFound, match="no value"):
        get(["BFS/TOTAL/BF_BF8Q/AK/SA"], 2004, 2004)


@pytest.mark.parametrize(
    "question, best",
    [
        ("new home sales", NEW_HOMES),
        ("median price of new homes", "RESSALES/SOLD/MEDIAN/US/NSA"),
        ("business applications", APPLICATIONS),
        ("startups", APPLICATIONS),
        ("business applications in Texas", "BFS/TOTAL/BA_BA/TX/SA"),
        ("retail sales", SALES),
        ("housing starts", STARTS),
    ],
)
def test_search_finds_new_homes_and_businesses(question, best):
    assert search(question)[0] == best


def test_answers_on_new_homes_and_businesses():
    right = check(NEW_HOMES, "562,000", "2026-11")
    notes = " ".join(n.note for n in right.notes)
    assert right.confirmed == [0]
    assert "preliminary" in notes and "Existing homes are not in them" in notes
    assert check(NEW_HOMES, "38,000", "2026-11").problems
    right = check(APPLICATIONS, "513,508", "2026-11")
    assert right.confirmed == [0]
    assert "not a business that opened" in right.notes[-1].note
    wrong = check(APPLICATIONS, "513,508", "2026-11", geography="Texas")
    assert "geography" in [p.check for p in wrong.problems]
    notes = check("BFS/TOTAL/BF_SBF4Q/US/SA", "27,360", "2026-11").notes
    assert any("is a forecast" in n.note for n in notes)
    notes = check("BFS/TOTAL/BF_SBF4Q/US/SA", "24,413", "2023-12").notes
    assert not any("is a forecast" in n.note for n in notes)


def test_new_existing_and_started_homes_are_not_confused():
    def labels(question):
        plan = plan_query(question)
        return [t.label.split()[0] for t in plan.topics], bool(plan.not_covered)

    assert labels("How many new homes were sold last month?") == (["Sales"], False)
    assert labels("How many home sales were there?") == (["Sales"], True)
    assert labels("How many existing homes were sold?") == ([], True)
    assert labels("Are pending home sales up?") == ([], True)
    assert labels("Are new and existing home sales up?") == (["Sales"], True)
    assert labels("How many housing starts were there?") == (["Home"], False)
    assert labels("How many new homes were built?") == (["Home"], False)
    [gap] = plan_query("How many existing home sales were there?").not_covered
    assert "Realtors" in gap.agency


def test_plans_on_new_businesses():
    def step(question):
        [topic] = plan_query(question).topics
        return topic.steps[0].arguments["indicators"]

    assert step("How many business applications were filed?")[0] == APPLICATIONS
    question = "How many people started a business in Texas?"
    assert step(question) == ["BFS/TOTAL/BA_BA/TX/SA", "BFS/TOTAL/BA_HBA/TX/SA"]
    assert "are national" not in " ".join(plan_query(question).guidance)
    asked = plan_query("Which state has the most new businesses?")
    assert "does not rank the states" in " ".join(asked.guidance)


@pytest.fixture
def fake_server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urlsplit(self.path).query
            self.send_response(200)
            self.end_headers()
            self.wfile.write(next(f for u, f in FILES.items() if u.endswith(query)))

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize("language", ["python", "r"])
def test_script_runs(language, fake_server, tmp_path):
    arguments = {
        "indicators": [
            "MARTS/44X72/MPCSM/US/SA",
            "MRTS/454/SM/US/NSA",
            "HV/RATE/HOR/US/NSA",
            "RESSALES/ASOLD/TOTAL/US/SA",
            "BFS/TOTAL/BA_BA/US/SA",
        ],
        "start_year": 2025,
        "end_year": 2026,
    }
    code = reproduce_code("census_get_indicators", arguments, language).scripts[0].code
    code = code.replace("https://www.census.gov", fake_server)
    rows = [
        (r["indicator"], r["date"], float(r["value"]))
        for r in script_rows(code, language, tmp_path)
    ]
    assert rows == [
        ("BFS/TOTAL/BA_BA/US/SA", "2026-11-01", 513508.0),
        ("BFS/TOTAL/BA_BA/US/SA", "2026-10-01", 500859.0),
        ("BFS/TOTAL/BA_BA/US/SA", "2025-11-01", 547644.0),
        ("HV/RATE/HOR/US/NSA", "2026-07-01", 65.3),
        ("HV/RATE/HOR/US/NSA", "2026-04-01", 65.0),
        ("MARTS/44X72/MPCSM/US/SA", "2026-11-01", 0.0),
        ("MARTS/44X72/MPCSM/US/SA", "2026-10-01", 0.3),
        ("MRTS/454/SM/US/NSA", "2025-11-01", 120000.0),
        ("RESSALES/ASOLD/TOTAL/US/SA", "2026-11-01", 562.0),
        ("RESSALES/ASOLD/TOTAL/US/SA", "2026-10-01", 632.0),
        ("RESSALES/ASOLD/TOTAL/US/SA", "2025-11-01", 757.0),
    ]
