"""Offline tests of the BEA tools. No reply here came from the real API.

The rows marked "from the documentation" copy samples that BEA publishes: its API guide
(apps.bea.gov/api/_pdf/bea_web_service_api_user_guide.pdf) and the pages of its Python
program (us-bea.github.io/beaapi). The others have their shape, with figures of BEA's
releases of December 2026. scripts/live_check_bea.py asks the real API.
"""

import asyncio
import json
import logging
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest
from fastmcp import Client
from test_reproduce import run_script

from unitedstats import server
from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.bea import api, tables, tools
from unitedstats.core import cache, http, keys
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.search import closest
from unitedstats.hosting import settings
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

KEY = "0A1B2C3D-MADE-UP-KEY-0000-111122223333"
YEAR = datetime.now(UTC).year


def nipa(line, code, label, metric, unit, power, values):
    return [
        {
            "TableName": "T",
            "SeriesCode": code,
            "LineNumber": str(line),
            "LineDescription": label,
            "TimePeriod": period,
            "METRIC_NAME": metric,
            "CL_UNIT": unit,
            "UNIT_MULT": power,
            "DataValue": value,
            "NoteRef": "T",
        }
        for period, value in values.items()
    ]


def note(text):
    return [{"NoteRef": "T", "NoteText": f"{text} - LastRevised: December 23, 2026"}]


def growth(line, code, label, values):
    rate = "Percent change, annual rate"
    return nipa(line, code, label, "Fisher Quantity Index", rate, "0", values)


GDP = "Gross domestic product"
QUARTERS = {"2025Q4": "0.2", "2026Q1": "2.5", "2026Q2": "2.2", "2026Q3": "4.3"}
RATES = note("Table 1.1.1. [Percent] Seasonally adjusted at annual rates")
NATIONAL = {
    ("T10101", "Q"): {
        "Data": growth(1, "A191RL", GDP, QUARTERS)
        + growth(2, "DPCERL", "Personal consumption expenditures", {"2026Q2": "-1.0"}),
        "Notes": RATES,
    },
    ("T10101", "A"): {
        "Data": growth(1, "A191RL", GDP, {"2025": "2.1"}),
        "Notes": RATES,
    },
    ("T10105", "Q"): {
        "Data": nipa(
            1,
            "A191RC",
            GDP,
            "Current Dollars",
            "Level",
            "6",
            {"2026Q2": "32,563,030", "2026Q3": "33,067,806"},
        ),
        "Notes": note("Table 1.1.5. [Billions of dollars]"),
    },
    # Table 7.1 is in dollars per person, so its power of ten is 0.
    ("T70100", "Q"): {
        "Data": nipa(
            1, "A939RC", GDP, "Current Dollars", "Level", "0", {"2026Q3": "96,000"}
        ),
        "Notes": note("Table 7.1. [Dollars]"),
    },
    ("T20804", "M"): {
        "Data": nipa(
            1, "DPCERG", "PCE", "Fisher Price Index", "Level", "0", {"2026M9": "132.0"}
        )
        + nipa(
            1, "DPCERG", "PCE", "Fisher Price Index", "Level", "0", {"2026M10": "(NA)"}
        ),
        "Notes": note("Table 2.8.4. Price Indexes"),
    },
    # A single row comes without the list around it.
    ("U20405", "A"): {
        "Data": nipa(
            1, "DPCERC", "PCE", "Current Dollars", "Level", "6", {"2025": "21,000,000"}
        )[0],
        "Notes": note("Table 2.4.5U."),
    },
}


def place(name, fips, period, value, unit, power, marks=""):
    return {
        "Code": "X-1",
        "GeoFips": fips,
        "GeoName": name,
        "TimePeriod": period,
        "CL_UNIT": unit,
        "UNIT_MULT": power,
        "DataValue": value,
        "NoteRef": marks,
    }


def places(unit, power, values, periods=("2024", "2025")):
    return [
        place(name, "00000", period, value, unit, power)
        for name, both in values.items()
        for period, value in zip(periods, both, strict=True)
    ]


UPDATED = {
    "NoteRef": " ",
    "NoteText": "Last updated: December 10, 2026-- new for 2025.",
}
STATES = {
    # From the documentation: example 2 of the Regional dataset in BEA's guide.
    ("SAINC1", "3"): {
        "Statistic": "Per capita personal income (dollars)",
        "Data": [
            place("United States", "00000", "2013", "44402", "Dollars", "0", "2"),
            place("Alabama", "01000", "2013", "35706", "Dollars", "0", "2"),
            place("Alaska *", "02000", "2013", "52252", "Dollars", "0", "2 *"),
            place("Arizona", "04000", "2013", "36918", "Dollars", "0", "2"),
            place("Far West *", "98000", "2013", "46860", "Dollars", "0", "2 *"),
        ],
        "Notes": [
            {"NoteRef": "2", "NoteText": "Income divided by midyear population."},
            {"NoteRef": "*", "NoteText": "Estimates prior to 1950 are not available."},
        ],
    },
    ("SARPP", "1"): {
        "Data": places(
            "Index",
            "0",
            {
                "United States": ("100.000", "100.000"),
                "Arkansas": ("86.750", "86.075"),
                "California": ("110.912", "111.341"),
                "Hawaii *": ("109.657", "109.812"),
                "Iowa": ("87.919", "(NA)"),
                "Far West": ("105.0", "106.0"),
            },
        ),
        "Notes": [UPDATED],
    },
    ("SARPI", "1"): {
        "Data": places(
            "Millions of constant 2017 dollars",
            "6",
            {
                "United States": ("20,245,301.9", "20,751,871.1"),
                "Iowa": ("193,120.8", "192,027.3"),
                "Texas": ("-5", "10"),
            },
        ),
        "Notes": UPDATED,
    },
    ("SQINC1", "1"): {
        "Data": places(
            "Dollars",
            "6",
            {"United States": ("26,000,000", "26,300,000")},
            ("2026Q2", "2026Q3"),
        ),
        "Notes": [],
    },
}
LINES = {
    "SARPP": {"1": "RPPs: All items 1/", "2": "RPPs: Goods"},
    "SARPI": {"1": "Real personal income"},
    "SAINC1": {"1": "Personal income", "2": "Population", "3": "Per capita income"},
    "SQINC1": {"1": "Personal income"},
}


def answer(params):
    """What the API would send. Like the real one, it repeats the key."""
    if params["UserID"] != KEY:
        error = {"APIErrorCode": "1", "APIErrorDescription": "Invalid API UserId."}
        found = {"Error": error}
    elif params["method"] == "GetParameterValuesFiltered":
        table = params["TableName"]
        found = {
            "ParamValue": [
                {"Key": number, "Desc": f"[{table}] {label}"}
                for number, label in reversed(LINES[table].items())
            ]
        }
    elif params["datasetname"] in ("NIPA", "NIUnderlyingDetail"):
        assert params["TableName"].startswith("U") == (params["datasetname"] != "NIPA")
        found = NATIONAL.get((params["TableName"], params["Frequency"]))
    else:
        assert params["GeoFips"] == "STATE"
        found = STATES.get((params["TableName"], params["LineCode"]))
    text = f"Invalid value for UserID {params['UserID'].lower()}"
    none = {"Error": {"APIErrorCode": "101", "APIErrorDescription": text}}
    echo = [{"ParameterName": "USERID", "ParameterValue": params["UserID"]}]
    return {"BEAAPI": {"Request": {"RequestParam": echo}, "Results": found or none}}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(api, "allowance", api.Allowance())
    monkeypatch.setattr(keys, "_held", {api.KEY: KEY})


@pytest.fixture
def asked(monkeypatch):
    """The parameters of each request."""
    sent = []

    async def get_page(url, params=None, **_):
        assert url == api.API_URL
        sent.append(params)
        content = json.dumps(answer(params)).encode()
        return http.Download(content, datetime(2026, 12, 26, tzinfo=UTC))

    monkeypatch.setattr(api, "get_page", get_page)
    return sent


def reply_with(monkeypatch, content):
    async def get_page(url, params=None, **_):
        return http.Download(content, datetime.now(UTC))

    monkeypatch.setattr(api, "get_page", get_page)


def table(*args, **kwargs):
    return asyncio.run(tools.bea_get_table(*args, **kwargs))


def states(*args, **kwargs):
    return asyncio.run(tools.bea_get_state_data(*args, **kwargs))


def values(series):
    return [(o.period, o.value) for o in series.observations]


def test_newest_quarters_of_a_line(asked):
    result = table("1.1.1", [1], last_n=2)
    [series] = result.series
    assert values(series) == [("2026-Q3", 4.3), ("2026-Q2", 2.2)]
    assert series.units == "Percent change, annual rate"
    assert result.last_revised == "December 23, 2026"
    assert "T10101" not in result.citation and "Table 1.1.1." in result.citation
    assert any("far smaller" in w for w in result.warnings)
    assert result.provenance.notice == api.NOTICE
    [sent] = asked
    years = sent.pop("Year").split(",")
    assert years[-1] == str(YEAR) and len(years) == tables.RECENT_YEARS
    assert sent == {
        "UserID": KEY,
        "method": "GetData",
        "ResultFormat": "JSON",
        "datasetname": "NIPA",
        "TableName": "T10101",
        "Frequency": "Q",
    }


def test_old_years_need_every_year(asked):
    with pytest.raises(NotFound, match="those years"):
        table("T10101", [1], start_year=1950, end_year=1951)
    assert [sent["Year"] for sent in asked] == ["ALL"]


def test_a_year_has_no_annual_rate(asked):
    result = table("T10101", [1], "A")
    assert result.series[0].units == "Percent change from the year before"
    assert not any("annual rate" in w for w in result.warnings)


def test_dollars_take_their_scale_from_the_answer(asked):
    total = table("T10105", [1], last_n=1)
    assert total.series[0].units == "Millions of dollars"
    assert values(total.series[0]) == [("2026-Q3", 33067806.0)]
    assert any("do not add periods up" in w for w in total.warnings)
    assert table("T70100").series[0].units == "Dollars"


def test_months_and_codes_instead_of_numbers(asked):
    [series] = table("T20804", [1], "M").series
    assert values(series) == [("2026-10", None), ("2026-09", 132.0)]
    assert "not available" in series.observations[0].missing


def test_underlying_detail_is_another_dataset(asked):
    assert values(table("U20405", None, "A").series[0]) == [("2025", 21e6)]
    assert asked[0]["datasetname"] == "NIUnderlyingDetail"


def test_a_line_that_ended_early_is_not_current(asked):
    result = table("T10101", [1, 2], last_n=1)
    assert [s.line for s in result.series] == [1]
    assert any("Line 2" in w and "no figure" in w for w in result.warnings)


@pytest.mark.parametrize(
    "arguments, message",
    [
        (("T99999",), "Not a national table"),
        (("T10101", None, "Q", 0), "last_n"),
    ],
)
def test_wrong_arguments_never_reach_bea(asked, arguments, message):
    with pytest.raises(InvalidInput, match=message):
        table(*arguments)
    assert not asked


def test_a_missing_line_is_looked_for_in_every_year(asked):
    with pytest.raises(InvalidInput, match="has no line 99"):
        table("T10101", [99])
    assert asked[-1]["Year"] == "ALL"


# From the documentation: us-bea.github.io/beaapi, first quarters of table 2.3.5.
def test_the_sample_of_beas_own_program(monkeypatch):
    rows = nipa(
        1,
        "DPCERC",
        "Personal consumption expenditures (PCE)",
        "Current Dollars",
        "Level",
        "6",
        {"2015Q1": "12119763", "2015Q2": "12264140"},
    )
    results = {"Data": rows, "Notes": note("Table 2.3.5.")}
    # That program reads the answer as ISO-8859-1.
    body = json.dumps({"BEAAPI": {"Results": [results]}, "x": "ñ"}, ensure_ascii=False)
    reply_with(monkeypatch, body.encode("latin-1"))
    [series] = table("2.3.5", [1], start_year=2015, end_year=2015).series
    assert values(series) == [("2015-Q2", 12264140.0), ("2015-Q1", 12119763.0)]
    assert series.units == "Millions of dollars"


def test_the_guide_spells_a_field_another_way(monkeypatch):
    rows = [
        {("Metric_Name" if k == "METRIC_NAME" else k): v for k, v in row.items()}
        for row in growth(1, "A191RL", GDP, {"2026Q3": "4.3"})
    ]
    reply_with(
        monkeypatch, json.dumps({"BEAAPI": {"Results": {"Data": rows}}}).encode()
    )
    assert table("T10101").series[0].observations[0].value == 4.3


def test_states_are_ranked_after_the_nation(asked):
    result = states("sarpp", 1)
    names = [a.area for a in result.areas]
    assert names == ["United States", "California", "Hawaii", "Arkansas", "Iowa"]
    iowa = result.areas[-1].observations[0]
    assert iowa.value is None and "not available" in iowa.missing
    assert result.label == "RPPs: All items"
    assert result.last_updated.startswith("December 10, 2026")
    assert "last updated December 10, 2026" in result.citation
    assert asked[-1]["Year"] == "LAST10" and asked[-1]["LineCode"] == "1"
    assert result.notes == []


def test_change_is_computed_and_says_so(asked):
    result = states("SARPI", 1, ["Iowa", "us", "TX"], percent_change=True)
    changes = [(a.area, a.observations[0].percent_change) for a in result.areas]
    # From -5 to 10 there is no percent change.
    assert changes == [("Iowa", -0.6), ("United States", 2.5), ("Texas", None)]
    assert result.units == "Millions of constant 2017 dollars"
    assert any("computed by UnitedStats" in w for w in result.warnings)


def test_quarterly_income_is_at_an_annual_rate(asked):
    result = states("SQINC1", 1, ["US"], percent_change=True)
    assert result.units == "Millions of dollars"
    assert result.areas[0].observations[0].percent_change == 1.2
    text = " ".join(result.warnings)
    assert "annual rates" in text and "one quarter, not the annual rate" in text


def test_notes_say_which_places_they_are_for(asked):
    result = states("SAINC1", 3, ["AK", "Alabama"], start_year=2013, end_year=2013)
    assert [a.observations[0].value for a in result.areas] == [52252, 35706]
    assert result.units == "Dollars"
    assert result.notes == [
        "Income divided by midyear population.",
        "Alaska: Estimates prior to 1950 are not available.",
    ]


@pytest.mark.parametrize(
    "arguments, message",
    [
        (("CAINC1", 1), "Not a state table"),
        (("SARPP", 1, ["Puerto Rico"]), "Puerto Rico and the other territories"),
        (("SARPP", 9), "has no line 9"),
    ],
)
def test_wrong_state_arguments(asked, arguments, message):
    with pytest.raises(InvalidInput, match=message):
        states(*arguments)
    assert not any(sent["method"] == "GetData" for sent in asked)


def search(**kwargs):
    return asyncio.run(tools.bea_search_tables(**kwargs))


@pytest.mark.parametrize(
    "query, best",
    [
        ("real GDP growth", "T10101"),
        ("core PCE inflation", "T20307"),
        ("state GDP growth", "SAGDP11"),
    ],
)
def test_search_finds_the_table(asked, query, best):
    assert search(query=query).matches[0].table == best
    assert not asked


def test_lines_of_a_table(asked):
    assert [x.line for x in search(table="1.1.1").lines] == [1, 2]
    found = search(table="SARPP")
    assert [(x.line, x.label) for x in found.lines] == [
        (1, "RPPs: All items"),
        (2, "RPPs: Goods"),
    ]
    with pytest.raises(InvalidInput, match="not both"):
        search()


def test_a_refusal_is_not_asked_again(asked):
    for _ in range(2):
        with pytest.raises(NotFound, match="no monthly figures, try another"):
            table("T10105", [1], "M")
    assert [sent["Year"] for sent in asked][1:] == ["ALL"]


def failure(code, text="Something"):
    error = {"APIErrorCode": code, "APIErrorDescription": text}
    return json.dumps({"BEAAPI": {"Error": error}}).encode()


def test_bea_says_the_key_went_over(monkeypatch):
    reply_with(monkeypatch, failure("7", "exceeded Requests per minute quota."))
    with pytest.raises(UpstreamUnavailable, match="Try again in 60 seconds"):
        table("T10101")
    api.allowance.blocked_until = 0
    with pytest.raises(UpstreamUnavailable, match="Try again in 120 seconds"):
        table("T10101")


def test_a_429_also_stops_the_calls(monkeypatch):
    sent = []

    async def get_page(url, params=None, **_):
        sent.append(url)
        raise UpstreamUnavailable(f"{url} answered HTTP 429.")

    monkeypatch.setattr(api, "get_page", get_page)
    for _ in range(3):
        with pytest.raises(UpstreamUnavailable, match="Try again in"):
            table("T10101")
    assert len(sent) == 1


@pytest.mark.parametrize(
    "calls",
    [
        [api.Call(0, 1, False)] * api.MAX_CALLS,
        [api.Call(0, 1, True)] * api.MAX_FAILED,
        [api.Call(0, api.MAX_BYTES, False)],
    ],
)
def test_the_server_stays_under_beas_limits(asked, monkeypatch, calls):
    monkeypatch.setattr(api.time, "monotonic", lambda: 30.0)
    api.allowance.calls.extend(calls)
    with pytest.raises(UpstreamUnavailable, match="Try again in 30 seconds"):
        table("T10101")
    assert not asked
    monkeypatch.setattr(api.time, "monotonic", lambda: 61.0)
    assert table("T10101").series


@pytest.mark.parametrize("content", [b"<html>Error</html>", b"[]", b'{"BEAAPI": {}}'])
def test_an_unexpected_answer(monkeypatch, content):
    reply_with(monkeypatch, content)
    with pytest.raises(UpstreamError, match="unexpected shape"):
        table("T10101")


def test_the_key_shows_nowhere(monkeypatch, caplog):
    """On success, on a refusal that repeats it, and without a connection."""
    caplog.set_level(logging.DEBUG)
    names, texts = [], []
    load = cache.load

    async def spy(name, *args):
        names.append(name)
        return await load(name, *args)

    monkeypatch.setattr(cache, "load", spy)

    def respond(request):
        params = dict(parse_qsl(urlsplit(str(request.url)).query))
        if params.get("TableName") == "T10106":
            raise httpx.ConnectError(f"no route to {request.url}")
        return httpx.Response(200, json=answer(params))

    transport = httpx.MockTransport(respond)
    real = httpx.AsyncClient
    monkeypatch.setattr(
        http.httpx, "AsyncClient", lambda **more: real(transport=transport, **more)
    )

    async def no_wait(_):
        pass

    monkeypatch.setattr(http.asyncio, "sleep", no_wait)
    texts.append(table("T10101").model_dump_json())
    texts.append(states("SARPP", 1).model_dump_json())
    # The refusal repeats the key in small letters.
    for wanted in ("T10110", "T10106"):
        with pytest.raises((NotFound, UpstreamUnavailable)) as refused:
            table(wanted)
        texts.append(str(refused.value))
    assert "<BEA_API_KEY>" in texts[2]
    keys.hold({api.KEY: "ANOTHER-MADE-UP-KEY"})
    cache.clear()
    with pytest.raises(UpstreamUnavailable, match="did not accept the key") as refused:
        table("T10101")
    texts.append(str(refused.value))
    for tool in ("bea_get_table", "bea_get_state_data"):
        arguments = {"table": "T10101"} if "get_table" in tool else SCRIPTS[tool]
        texts.append(reproduce_code(tool, arguments).model_dump_json())
    everything = " ".join([*texts, *names, caplog.text]).lower()
    assert names and KEY.lower() not in everything
    assert "another-made-up-key" not in everything


def test_without_a_key_the_error_says_how_to_get_one(asked, monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    with pytest.raises(InvalidInput, match="https://apps.bea.gov/API/signup/"):
        table("T10101")
    assert not asked


NAMES = {"bea_search_tables", "bea_get_table", "bea_get_state_data"}


def test_the_tools_are_there_only_with_a_key(monkeypatch):
    async def seen():
        async with Client(server.mcp) as client:
            found = await client.call_tool("search_tools", {"query": "bea GDP table"})
            return {name for name in NAMES if name in found.content[0].text}

    assert not asyncio.run(seen())
    monkeypatch.setattr(closest, "tools", list(closest.tools))
    monkeypatch.setattr(server.clear_errors, "names", list(server.clear_errors.names))
    server.offer_with_keys({api.KEY: KEY})
    try:
        assert asyncio.run(seen()) == NAMES
    finally:
        for name in NAMES:
            server.mcp.local_provider.remove_tool(name)


def test_a_web_server_may_hold_the_key():
    chosen = settings.read({api.KEY: KEY, "UNITEDSTATS_TRANSPORT": "http"})
    assert chosen.keys == {api.KEY: KEY} and KEY not in repr(chosen)


# The planner


def planned(question):
    plan = plan_query(question)
    return [
        (s.arguments["table"], s.arguments.get("states"))
        for topic in plan.topics
        for s in topic.steps
        if s.tool.startswith("bea_")
    ]


@pytest.mark.parametrize(
    "question, first",
    [
        ("How fast did real GDP grow?", ("T10101", None)),
        ("Which state has the highest GDP?", ("SAGDP2", None)),
        (
            "Did personal income in Iowa rise after inflation?",
            ("SARPI", ["Iowa", "US"]),
        ),
        ("Which states have the highest cost of living?", ("SARPP", None)),
        ("What is PCE inflation?", ("T20804", None)),
        ("GDP of Puerto Rico", ("T10105", None)),
    ],
)
def test_the_plan_with_a_key(question, first):
    assert planned(question)[0] == first


@pytest.mark.parametrize(
    "question",
    [
        "Is the cost of living rising?",
        "Is child care expensive in the United States?",
        "What is the median household income in Iowa?",
    ],
)
def test_other_agencies_keep_their_questions(question):
    assert not planned(question)


def test_the_plan_without_a_key(monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    plan = plan_query("Which state has the highest GDP?")
    [gap] = plan.not_covered
    assert not plan.topics
    assert (gap.key, gap.on_fred) == (api.KEY, True)


# check_answer


def check(series_id, value, period, **more):
    figure = CitedFigure(
        value=value, period=period, source="bea", series_id=series_id, **more
    )
    return asyncio.run(check_answer("How did it go?", [figure]))


def test_check_answer_reads_them_again(asked):
    right = check(
        "national/T10101/1", "4.3", "2026-Q3", unit="percent", measure="level"
    )
    assert right.confirmed == [0] and not right.problems
    wrong = check(
        "national/T10101/1", "2.2", "2026-Q3", unit="percent", measure="level"
    )
    assert "4.3" in wrong.problems[0].problem + wrong.problems[0].fix
    scaled = check(
        "national/T10105/1", "33.1", "2026-Q3", unit="trillion dollars", measure="level"
    )
    assert scaled.confirmed == [0], scaled
    state = check("state/SARPP/1/California", "111.3", "2025", measure="level")
    assert state.confirmed == [0], state
    assert "has no figures for Wyoming" in (
        check("state/SARPP/1/WY", "1", "2025").problems[0].problem
    )


def test_check_answer_without_a_key(asked, monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    result = check("national/T10101/1", "4.3", "2026-Q3")
    assert not result.problems and "BEA_API_KEY" in result.not_checked[0].note


# The scripts


SCRIPTS = {
    "bea_get_table": {"table": "1.1.1", "lines": [1], "last_n": 2},
    "bea_get_state_data": {
        "table": "SARPI",
        "line": 1,
        "states": ["IA", "US", "Texas"],
        "percent_change": True,
    },
}


@pytest.fixture
def fake_bea():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(answer(dict(parse_qsl(urlsplit(self.path).query))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    found = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=found.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{found.server_port}"
    found.shutdown()


def written(tool, arguments, language, url):
    result = reproduce_code(tool, arguments, language)
    scripts = [
        s.model_copy(update={"code": s.code.replace(api.API_URL, url)})
        for s in result.scripts
    ]
    return result.model_copy(update={"scripts": scripts})


def kept(folder, tool):
    return " ".join(
        path.read_text(encoding="utf-8")
        for path in (folder / f"data/raw/{tool}").iterdir()
    )


@pytest.mark.parametrize("language", ["python", "r"])
def test_national_script_runs(language, fake_bea, tmp_path, monkeypatch):
    monkeypatch.setenv(api.KEY, KEY)
    tool = "bea_get_table"
    result = written(tool, SCRIPTS[tool], language, fake_bea)
    rows = run_script(result, language, "", tmp_path)
    assert [(r["period"], float(r["value"]), r["unit_mult"]) for r in rows] == [
        ("2026-Q3", 4.3, "0"),
        ("2026-Q2", 2.2, "0"),
    ]
    assert KEY.lower() not in kept(tmp_path, tool).lower()


@pytest.mark.parametrize("language", ["python", "r"])
def test_monthly_script_pads_the_month(language, fake_bea, tmp_path, monkeypatch):
    monkeypatch.setenv(api.KEY, KEY)
    arguments = {"table": "T20804", "frequency": "M", "start_year": 2026}
    result = written("bea_get_table", arguments, language, fake_bea)
    rows = run_script(result, language, "", tmp_path)
    assert [r["period"] for r in rows] == ["2026-10", "2026-09"]
    assert rows[0]["value"] == "NA" and float(rows[1]["value"]) == 132


@pytest.mark.parametrize("language", ["python", "r"])
def test_state_script_runs(language, fake_bea, tmp_path, monkeypatch):
    monkeypatch.setenv(api.KEY, KEY)
    tool = "bea_get_state_data"
    result = written(tool, SCRIPTS[tool], language, fake_bea)
    rows = run_script(result, language, "", tmp_path)
    found = {r["area"]: r["percent_change"] for r in rows}
    assert float(found["Iowa"]) == -0.6 and float(found["United States"]) == 2.5
    assert found["Texas"] == "NA"
    assert KEY.lower() not in kept(tmp_path, tool).lower()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize("key, says", [("", "Set BEA_API_KEY"), ("WRONG", "no data")])
def test_scripts_stop_without_a_good_key(
    language, key, says, fake_bea, tmp_path, monkeypatch
):
    monkeypatch.setenv(api.KEY, key)
    tool = "bea_get_table"
    result = written(tool, SCRIPTS[tool], language, fake_bea)
    with pytest.raises(AssertionError, match=says):
        run_script(result, language, "", tmp_path)


def test_scripts_refuse_what_is_not_a_table():
    for table_id in ('T10101"; import os', "T99999"):
        with pytest.raises(InvalidInput, match="Not a national table"):
            reproduce_code("bea_get_table", {"table": table_id})
