import asyncio
import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import traceback
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import eia_api as api
import httpx
import pytest
from fastmcp import Client
from pydantic import ValidationError

from unitedstats import server
from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache, http, keys
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    NotPublic,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.http import Download
from unitedstats.core.search import closest
from unitedstats.eia import client
from unitedstats.eia.constants import API, KEY, MEASURES
from unitedstats.eia.energy import get_energy, resolve, write
from unitedstats.eia.routes import search_routes
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

SECRET = "a-secret-key"
NOW = datetime(2026, 12, 26, tzinfo=UTC)


@pytest.fixture(autouse=True)
def eia(monkeypatch):
    """What was asked, and the answers to give: one for all, or one by route."""
    asked = []
    answers = {"": api.answer(api.PRICES)}

    async def get_page(url, params):
        asked.append((url, params))
        route = url.removeprefix(f"{API}/")
        return Download(answers.get(route, answers[""]), NOW)

    monkeypatch.setattr(client, "get_page", get_page)
    monkeypatch.setattr(keys, "_held", {KEY: SECRET})
    cache.clear()
    yield asked, answers
    cache.clear()


def get(measure="electricity_price", *places, **more):
    request = resolve(measure, list(places) or None, **more)
    return asyncio.run(get_energy(request))


def figures(result):
    return {
        (s.place, s.category): {o.period: o.value for o in s.observations}
        for s in result.series
    }


def says(result, text):
    return any(text in warning for warning in result.warnings)


def test_prices_by_state(eia):
    result = get("electricity_price", "US", "ca")
    assert figures(result) == {
        ("United States", "residential"): {"2026-10": 18.64},
        ("California", "residential"): {"2026-09": 30.86, "2026-10": 32.78},
    }
    assert result.units == "cents per kilowatthour"
    assert says(result, "not the rate of any plan") and says(result, "preliminary")
    url, params = eia[0][0]
    assert url == f"{API}/electricity/retail-sales/data"
    assert params["facets[stateid][]"] == ["US", "CA"]
    assert params["facets[sectorid][]"] == ["RES"]
    assert params["data[]"] == "price" and params["frequency"] == "monthly"
    assert params["api_key"] == SECRET
    assert "public domain" in result.provenance.licence.lower()
    assert "Energy Information Administration" in result.provenance.notice


def test_the_rows_of_the_documentation(eia):
    eia[1][""] = api.answer(api.COLORADO)
    result = get(
        "electricity_price", "CO", frequency="annual", start="2001", end="2002"
    )
    assert figures(result) == {
        ("Colorado", "residential"): {"2001": 7.47, "2002": 7.37}
    }


def test_a_price_of_zero_is_missing(eia):
    eia[1][""] = api.answer([api.ARIZONA])
    more = {"frequency": "annual", "start": "2010", "end": "2010"}
    result = get("electricity_price", "AZ", categories=["transportation"], **more)
    assert figures(result) == {("Arizona", "transportation"): {"2010": None}}
    assert says(result, "had no customers")


def test_what_is_not_a_number_is_missing(eia):
    rows = [
        api.of_series("2026-09", "N3010CA3", None, "$/MCF"),
        api.of_series("2026-08", "N3010CA3", "21.25", "$/MCF"),
        api.of_series("2026-07", "N3010CA3", "W", "$/MCF"),
    ]
    eia[1][""] = api.answer(rows)
    result = get("natural_gas_price", "California")
    assert figures(result) == {
        ("California", "residential"): {
            "2026-07": None,
            "2026-08": 21.25,
            "2026-09": None,
        }
    }
    assert result.units == "dollars per thousand cubic feet"


def test_generation_is_of_all_producers(eia):
    eia[1][""] = api.answer(
        [
            api.generated("2025", "TX", "ALL", "600981.97951"),
            api.generated("2025", "TX", "WND", "130135.82024"),
        ]
    )
    more = {"categories": ["all", "wind"], "frequency": "annual", "start": "2025"}
    result = get("electricity_generation", "Texas", **more)
    assert eia[0][0][1]["facets[sectorid][]"] == ["99"]
    assert figures(result)["Texas", "wind"] == {"2025": 130135.82024}
    assert says(result, "small-scale solar") and says(result, "not what it uses")


def test_series_codes_of_places(eia):
    rows = [api.of_series("2026-12-21", "EMM_EPMR_PTE_SFL_DPG", "3.227", "$/GAL")]
    eia[1][""] = api.answer(rows)
    result = get("gasoline_price", "Florida")
    assert figures(result) == {("Florida", None): {"2026-12-21": 3.227}}
    assert says(result, "include taxes") and says(result, "not adjusted for inflation")

    def codes(measure, *places):
        return [key[0] for key in resolve(measure, places).chosen]

    assert codes("crude_oil_production", "US", "Texas", "Michigan") == [
        "MCRFPUS2",
        "MCRFPTX2",
        "MCRFP_SMI_2",
    ]
    assert codes("natural_gas_storage", "East") == ["NW2_EPG0_SWO_R31_BCF"]
    assert len(codes("electricity_price", "all states")) == 51


def test_without_dates_only_the_newest_periods(eia):
    rows = [
        api.of_series(f"{year}", "MCRFPTX2", "5000", "MBBL/D")
        for year in range(2025, 2017, -1)
    ]
    eia[1][""] = api.answer(rows)
    result = get("crude_oil_production", "Texas", frequency="annual")
    assert list(figures(result)["Texas", None]) == [f"{y}" for y in range(2021, 2026)]


def test_states_that_are_not_all(eia):
    rows = [api.of_series("2026-09", "MCRFPTX2", "5706", "MBBL/D")]
    eia[1][""] = api.answer(rows)
    result = get("crude_oil_production", "all states")
    assert says(result, "states only") and says(result, "no figures in these dates")


def test_an_unknown_unit_is_shown(eia):
    eia[1][""] = api.answer([api.emitted("2024", "TX", "679.9", unit="Tons")])
    result = get("co2_emissions", "Texas")
    assert result.units == "Tons" and says(result, "as this server expected")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (api.answer(api.PRICES, total=5001), "has 5001 figures for this and gave 3"),
        # A filter that EIA did not understand gives every state.
        (api.answer([api.sale("2026-10", "NV", "RES", "price", "1")]), "not asked for"),
        (api.answer([api.sale("2026", "US", "RES", "price", "1")]), "not asked for"),
        (api.answer([api.sale("2026-10", "US", "RES", "sales", "1")]), "not asked for"),
        (
            api.answer(
                [api.sale("2026-10", "US", "RES", "price", v) for v in ("1", "2")]
            ),
            "two figures",
        ),
        (b'{"error": "a-secret-key"}', "did not answer as documented"),
    ],
)
def test_an_answer_that_is_not_the_one_asked_for(eia, content, message):
    eia[1][""] = content
    with pytest.raises(UpstreamError, match=message) as error:
        get()
    assert SECRET not in str(error.value)


def test_no_rows(eia):
    eia[1][""] = api.answer([])
    with pytest.raises(NotFound, match="no monthly electricity_price"):
        get()


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"name": "gasoline_price", "places": ["Georgia"]}, "no gasoline_price for"),
        ({"name": "electricity_price", "categories": ["homes"]}, "no category 'homes'"),
        ({"name": "electricity_price", "frequency": "daily"}, "no daily"),
        ({"name": "crude_oil_price", "start": "2026-02-31"}, "not a real date"),
        ({"name": "electricity_price", "start": "2025", "end": "2024"}, "is after"),
    ],
)
def test_what_cannot_be_asked(eia, arguments, message):
    with pytest.raises(InvalidInput, match=message):
        resolve(**arguments)


@pytest.mark.parametrize(
    ("text", "frequency", "first", "last"),
    [
        ("2025", "monthly", "2025-01", "2025-12"),
        ("2025", "quarterly", "2025-Q1", "2025-Q4"),
        ("2025-q3", "weekly", "2025-07-01", "2025-09-30"),
        ("2024-02", "daily", "2024-02-01", "2024-02-29"),
    ],
)
def test_periods(text, frequency, first, last):
    assert write(text, frequency, False) == first
    assert write(text, frequency, True) == last


def test_every_measure_can_be_asked_for():
    for name, measure in MEASURES.items():
        assert set(measure.usual) <= measure.categories.keys()
        assert measure.written[0] == measure.written[0].lower()
        for frequency in measure.frequencies:
            request = resolve(name, list(measure.places), None, frequency)
            assert request.start and not any(
                "{" in code for key in request.chosen for code in key
            )


# The search of routes.


def test_routes(eia):
    eia[1]["electricity"] = api.described(api.TOP)
    eia[1][""] = api.described(api.RETAIL)
    result = asyncio.run(search_routes(None, "electricity"))
    assert [r.route for r in result.routes] == [
        "electricity/retail-sales",
        "electricity/electric-power-operational-data",
    ]
    found = asyncio.run(search_routes("average price", "electricity"))
    assert found.routes[0].route == "electricity/retail-sales"
    leaf = asyncio.run(search_routes(None, "electricity/retail-sales"))
    assert leaf.columns[0].units == "cents per kilowatthour"
    assert [f.id for f in leaf.facets] == ["stateid", "sectorid"]
    assert (leaf.first_period, leaf.last_period) == ("2001-01", "2022-07")
    assert SECRET not in found.model_dump_json() + leaf.model_dump_json()
    with pytest.raises(InvalidInput, match="is not a route"):
        asyncio.run(search_routes(None, "../electricity?x=1"))


# The key.


def watch_the_cache(monkeypatch):
    kept = []
    load = cache.load

    async def watched(name, *rest):
        kept.append(name)
        return await load(name, *rest)

    monkeypatch.setattr(cache, "load", watched)
    return kept


def test_the_key_is_not_in_a_result(monkeypatch, caplog):
    caplog.set_level("DEBUG")
    kept = watch_the_cache(monkeypatch)
    result = get("electricity_price", "US", "CA")
    assert SECRET not in result.model_dump_json()
    assert "api_key=" not in result.provenance.url + result.citation
    assert get("electricity_price", "US", "CA").provenance.cached
    assert kept and SECRET not in "".join(kept) + caplog.text


@pytest.mark.parametrize(
    ("reply", "kind", "message"),
    [
        (403, NotPublic, "did not accept the key in EIA_API_KEY"),
        (429, UpstreamUnavailable, "paused this key"),
        (400, UpstreamError, "did not accept this request"),
        (
            httpx.ConnectError(f"no route to ?api_key={SECRET}"),
            UpstreamUnavailable,
            "Could not reach",
        ),
    ],
)
def test_the_key_is_not_in_an_error(monkeypatch, caplog, reply, kind, message):
    """Through the real client, with only the network replaced."""
    caplog.set_level("DEBUG")
    sent = []

    def respond(request):
        sent.append(str(request.url))
        if isinstance(reply, Exception):
            raise reply
        # EIA repeats the key when it refuses it.
        return httpx.Response(reply, text=f"API_KEY_INVALID {SECRET}")

    async def no_wait(*_):
        return None

    real = httpx.AsyncClient

    def replaced(**more):
        return real(**(more | {"transport": httpx.MockTransport(respond)}))

    monkeypatch.setattr(httpx, "AsyncClient", replaced)
    monkeypatch.setattr(http.asyncio, "sleep", no_wait)
    monkeypatch.setattr(client, "get_page", http.get_page)
    kept = watch_the_cache(monkeypatch)
    with pytest.raises(kind, match=message) as error:
        get()
    assert sent and f"api_key={SECRET}" in sent[0]
    assert SECRET not in "".join(traceback.format_exception(error.value))
    assert SECRET not in "".join(kept) + caplog.text


def test_without_a_key(eia, monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    with pytest.raises(InvalidInput, match=r"https://www\.eia\.gov/opendata/register"):
        get()
    assert not eia[0]


def test_the_tools_are_there_only_with_a_key(monkeypatch):
    names = ("eia_get_energy", "eia_search_routes")

    async def found():
        async with Client(server.mcp) as asking:
            answers = [
                await asking.call_tool("search_tools", {"query": name})
                for name in names
            ]
            return [n in a.content[0].text for n, a in zip(names, answers, strict=True)]

    assert asyncio.run(found()) == [False, False]
    monkeypatch.setattr(closest, "tools", list(closest.tools))
    monkeypatch.setattr(server.clear_errors, "names", list(server.clear_errors.names))
    server.offer_with_keys({KEY: SECRET})
    try:
        assert asyncio.run(found()) == [True, True]
    finally:
        for name in names:
            server.mcp.local_provider.remove_tool(name)


# The plan.


@pytest.mark.parametrize(
    ("question", "arguments"),
    [
        (
            "Which state has the most expensive electricity?",
            [{"measure": "electricity_price", "places": ["all states"]}],
        ),
        (
            "How much of the electricity in Ohio comes from coal?",
            [
                {
                    "measure": "electricity_generation",
                    "places": ["Ohio"],
                    "categories": ["all", "coal"],
                }
            ],
        ),
        (
            "Crude oil production in Texas in 2024",
            [
                {
                    "measure": "crude_oil_production",
                    "places": ["Texas"],
                    "frequency": "annual",
                    "start": "2024",
                    "end": "2024",
                }
            ],
        ),
        (
            "Diesel prices on the West Coast",
            [{"measure": "diesel_price", "places": ["West Coast"]}],
        ),
        # Tools without a key answer these.
        ("What is the price of gasoline?", []),
        ("How much has electricity gone up?", []),
        ("How many jobs are in electric power generation?", []),
    ],
)
def test_plan(question, arguments, monkeypatch):
    def asked():
        plan = plan_query(question)
        steps = [s for topic in plan.topics for s in topic.steps]
        return plan, [s.arguments for s in steps if s.tool == "eia_get_energy"]

    assert asked()[1] == arguments
    for given in arguments:
        resolve(given["measure"], *(given.get(n) for n in ("places", "categories")))
    monkeypatch.setattr(keys, "_held", {})
    plan, steps = asked()
    assert steps == []
    gaps = [gap for gap in plan.not_covered if gap.key == KEY]
    assert len(gaps) == bool(arguments)


# check_answer.


def cited(value, period, series_id, units):
    return CitedFigure(
        value=str(value), period=period, series_id=series_id, unit=units, source="eia"
    )


def verify(figure, question="What is it?"):
    return asyncio.run(check_answer(question, [figure]))


def test_check_answer_reads_the_figure_again(eia):
    eia[1][""] = api.answer(api.PRICES[1:])
    name = "electricity_price/residential/California"
    good = verify(cited(32.78, "2026-10", name, "cents per kilowatthour"))
    assert good.confirmed and not good.problems and not good.not_checked
    dollars = verify(cited(0.3278, "2026-10", name, "dollars per kilowatthour"))
    assert dollars.confirmed and not dollars.problems
    bad = verify(cited(23.78, "2026-10", name, "cents per kilowatthour"))
    assert bad.problems and not bad.confirmed
    assert SECRET not in bad.model_dump_json() + good.model_dump_json()


def test_check_answer_reads_the_frequency_of_the_period(eia):
    eia[1][""] = api.answer(api.YEARS)
    name = "electricity_price/residential/United States"
    result = verify(cited(17.23, "2025", name, "cents per kilowatthour"))
    assert result.confirmed and eia[0][0][1]["frequency"] == "annual"


@pytest.mark.parametrize(
    "series_id",
    ["electricity_price/Texas", "gasoline_price/all/Texas"],
)
def test_check_answer_explains_a_wrong_id(series_id):
    assert verify(cited(1, "2025", series_id, "dollars")).problems


def test_check_answer_without_a_key(eia, monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    name = "electricity_price/residential/Texas"
    result = verify(cited(1, "2025", name, "cents per kilowatthour"))
    assert not result.confirmed and not result.problems and not eia[0]
    assert KEY in str(result.not_checked)


# The scripts.


SAVE = {
    "python": '\ndata.select("place", "category", "period", "value")'
    '.write_csv("out.csv")\n',
    "r": '\nwrite.csv(select(data, place, category, period, value), "out.csv", '
    'row.names = FALSE, na = "")\n',
}


@pytest.fixture
def fake_server():
    """Answers with what the request asks for, and repeats the key, as EIA does."""
    served = {"rows": [], "asked": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = parse_qs(urlsplit(self.path).query)
            served["asked"].append(query)
            body = api.answer(served["rows"], key=query["api_key"][0])
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    served["address"] = f"http://127.0.0.1:{server.server_port}/v2"
    yield served
    server.shutdown()


def run_script(language, code, folder, env):
    runner = sys.executable if language == "python" else shutil.which("Rscript")
    if not runner:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    path = folder / "script"
    path.write_text(code + SAVE[language], encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != KEY} | env
    return subprocess.run(
        [runner, str(path)],
        check=False,
        cwd=folder,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    ("arguments", "rows"),
    [
        (
            {
                "measure": "electricity_price",
                "places": ["Arizona", "Arkansas"],
                "categories": ["all", "transportation"],
                "frequency": "annual",
                "start": "2010",
            },
            [api.ARIZONA, api.ARKANSAS],
        ),
        (
            {"measure": "crude_oil_price", "frequency": "annual"},
            [
                api.of_series(f"{year}", code, value, "$/BBL")
                for year in range(2025, 2018, -1)
                for code, value in (("RWTC", "65.39"), ("RBRTE", None))
            ],
        ),
    ],
)
def test_scripts_give_the_figures_of_the_tool(
    eia, fake_server, tmp_path, language, arguments, rows
):
    # A key with characters that an address cannot hold as they are.
    secret = "se/cret+key"
    fake_server["rows"] = rows
    eia[1][""] = api.answer(rows)
    code = reproduce_code("eia_get_energy", arguments, language).scripts[0].code
    assert SECRET not in code
    code = code.replace(API, fake_server["address"])
    done = run_script(language, code, tmp_path, {KEY: secret})
    assert done.returncode == 0, done.stderr
    with open(tmp_path / "out.csv", encoding="utf-8") as file:
        got = {
            (r["place"], r["category"], r["period"]): float(r["value"])
            if r["value"]
            else None
            for r in csv.DictReader(file)
        }
    given = {("name" if k == "measure" else k): v for k, v in arguments.items()}
    result = asyncio.run(get_energy(resolve(**given)))
    assert got == {
        (*label, period): value
        for label, periods in figures(result).items()
        for period, value in periods.items()
    }
    assert fake_server["asked"][0].pop("api_key") == [secret]
    sent = eia[0][0][1]
    assert fake_server["asked"][0] == {
        k: v if isinstance(v, list) else [v] for k, v in sent.items() if k != "api_key"
    }
    raw = list((tmp_path / "data").rglob("*.json"))
    assert len(raw) == 1
    text = raw[0].read_text(encoding="utf-8")
    assert json.loads(text)["data"] and secret not in text and "api_key" not in text
    assert secret not in done.stdout + done.stderr


@pytest.mark.parametrize("language", ["python", "r"])
def test_scripts_stop_without_a_key(tmp_path, language):
    code = reproduce_code("eia_get_energy", {"measure": "co2_emissions"}, language)
    done = run_script(language, code.scripts[0].code, tmp_path, {})
    assert done.returncode and f"Set {KEY} to your own free key" in done.stderr


def test_scripts_refuse_what_the_tool_refuses():
    for arguments in ({"measure": "coal"}, {"measure": "co2_emissions", "key": "x"}):
        with pytest.raises((InvalidInput, ValidationError)):
            reproduce_code("eia_get_energy", arguments, "python")
