import asyncio
import json
import logging
from datetime import UTC, datetime

import httpx
import pytest
from fastmcp import Client

from unitedstats import server
from unitedstats.census import api_data, files, variables
from unitedstats.core import cache, http, keys
from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.http import Download
from unitedstats.core.search import closest
from unitedstats.hosting import settings

API = "http://api.census.gov/data"
KEY = "a-secret-key"
INCOME = "B19013_001E"


def dataset(path, year, **more):
    address = f"{API}/{year}/{path}" if year else f"{API}/{path}"
    return {
        "c_dataset": path.split("/"),
        "c_variablesLink": f"{address}/variables.json",
        "title": f"{path} title",
        "description": "A survey.",
        **({"c_vintage": year} if year else {}),
        **more,
    }


LISTS = {
    "data.json": {
        "dataset": [
            dataset("acs/acs5", 2024),
            dataset("cps/voting/nov", 2024, c_isMicrodata=True),
            dataset("timeseries/eits/marts", None),
            dataset("ecnbasic", 2022),
            dataset("acs/flows", 2022),
            dataset("timeseries/qwi/sa", None),
        ]
    },
    "acs5/variables.json": {
        "variables": {
            "for": {"label": "Census API FIPS 'for' clause"},
            # As in most datasets, the name of the place is not listed by itself.
            "GEO_ID": {
                "label": "Geography",
                "predicateType": "string",
                "attributes": "NAME",
            },
            INCOME: {
                "label": "Estimate!!Median household income",
                "predicateType": "int",
                "attributes": "B19013_001EA,B19013_001M,B19013_001MA",
            },
        }
    },
    "acs5/geography.json": {
        "fips": [
            {"name": "us"},
            {"name": "state"},
            {
                "name": "county",
                "requires": ["state"],
                "wildcard": ["state"],
                "optionalWithWCFor": "state",
            },
            {
                "name": "tract",
                "requires": ["state", "county"],
                "wildcard": ["county"],
                "optionalWithWCFor": "county",
            },
            {
                "name": "block",
                "requires": ["state", "county", "tract"],
                "wildcard": ["county", "tract"],
                "optionalWithWCFor": "tract",
            },
        ]
    },
    "ecnbasic/variables.json": {
        "variables": {
            "GEO_ID": {"label": "Geographic identifier code", "attributes": "NAME"},
            "RCPTOT": {
                "label": "Sales, value of shipments, or revenue ($1,000)",
                "predicateType": "int",
                "attributes": "RCPTOT_F",
            },
        }
    },
    "ecnbasic/geography.json": {"fips": [{"name": "us"}, {"name": "state"}]},
    # Here the estimate goes with its margin of error, and codes are called numbers.
    "flows/variables.json": {
        "variables": {
            "MOVEDIN_M": {
                "label": "Total inbound migration margin of error",
                "predicateType": "int",
                "attributes": "MOVEDIN",
            },
            "COUNTY2": {
                "label": "FIPS county code of second geography",
                "predicateType": "int",
            },
        }
    },
    "flows/geography.json": {"fips": [{"name": "us"}]},
    "qwi/sa/variables.json": {"variables": {"Emp": {"label": "Employment"}}},
    "qwi/sa/geography.json": {"fips": [{"name": "state", "wildcard": False}]},
    "nov/variables.json": {"variables": {"PES1": {"label": "Voted"}}},
    "marts/variables.json": {
        "variables": {
            "time": {"label": "ISO-8601 Date/Time value", "required": "true"},
            "cell_value": {"label": "Value", "predicateType": "string"},
            "category_code": {"label": "Industry", "required": "true"},
        }
    },
    "marts/geography.json": {"default": [{"isDefault": "true"}]},
}
# Laid out as in Census's guide to the API. No real answer was read: that needs a key.
TRACTS = [
    ["NAME", INCOME, "B19013_001M", "state", "county", "tract"],
    ["Tract 1", "81250", "9100", "06", "001", "400100"],
    ["Tract 2", "-666666666", "-222222222", "06", "001", "400200"],
]


@pytest.fixture(autouse=True)
def census(monkeypatch):
    asked = []
    answer = [json.dumps(TRACTS).encode()]

    async def get_file(url):
        content = next(v for k, v in LISTS.items() if url.endswith(k))
        return Download(json.dumps(content).encode(), datetime.now(UTC))

    async def get_page(url, params):
        asked.append((url, params))
        return Download(answer[0], datetime.now(UTC))

    monkeypatch.setattr(files, "get_file", get_file)
    monkeypatch.setattr(api_data, "get_page", get_page)
    monkeypatch.setattr(keys, "_held", {api_data.KEY: KEY})
    cache.clear()
    yield asked, answer
    cache.clear()


def get(dataset="acs/acs5", names=(INCOME,), **more):
    given = dict.fromkeys(("year", "geography", "within", "time")) | {"filters": {}}
    return asyncio.run(api_data.get_data(dataset, list(names), **(given | more)))


def test_figures_come_with_their_margin_of_error(census):
    result = get(geography="tract", within="state:06  county:001")
    url, params = census[0][0]
    assert url == "https://api.census.gov/data/2024/acs/acs5"
    assert params == {
        "get": f"NAME,{INCOME},B19013_001M",
        "for": "tract:*",
        "in": "state:06 county:001",
        "key": KEY,
    }
    assert [c.name for c in result.columns] == [INCOME, "B19013_001M"]
    assert result.rows[0][INCOME] == 81250 and result.rows[0]["B19013_001M"] == 9100
    # A code is not a number, although this one looks like it.
    assert result.rows[0]["state"] == "06"


def test_census_codes_are_not_figures():
    result = get(geography="tract", within="state:06")
    assert result.rows[1][INCOME] is None and result.rows[1]["B19013_001M"] is None
    assert any("too few sample observations" in w for w in result.warnings)


def test_a_withheld_figure_is_not_zero(census):
    # Census writes 0 for it, and the reason in the second column.
    census[1][0] = json.dumps(
        [
            ["NAME", "RCPTOT", "RCPTOT_F", "state"],
            ["Alabama", "0", "D", "01"],
            ["Alaska", "0", "b", "02"],
            ["Arizona", "0", None, "04"],
            ["Arkansas", "512", None, "05"],
        ]
    ).encode()
    result = get("ecnbasic", ["RCPTOT"], geography="state")
    assert census[0][0][1]["get"] == "NAME,RCPTOT,RCPTOT_F"
    assert [row["RCPTOT"] for row in result.rows] == [None, None, 0, 512]
    assert any("disclosing data of single companies" in w for w in result.warnings)


def test_an_open_ended_median_is_a_bound(census):
    census[1][0] = json.dumps(
        [["NAME", INCOME, "B19013_001M"], ["Tract 3", "250001", "-333333333"]]
    ).encode()
    result = get()
    assert result.rows[0][INCOME] is None
    assert any("Tract 3: The median is 250,000 or more" in w for w in result.warnings)


def test_an_estimate_listed_under_its_margin_of_error(census):
    census[1][0] = json.dumps(
        [["MOVEDIN", "MOVEDIN_M", "COUNTY2"], ["120", "35", "003"]]
    ).encode()
    result = get("acs/flows", ["MOVEDIN", "COUNTY2"])
    assert census[0][0][1]["get"] == "MOVEDIN,MOVEDIN_M,COUNTY2"
    assert result.rows == [{"MOVEDIN": 120, "MOVEDIN_M": 35, "COUNTY2": "003"}]
    assert result.columns[0].label == "Total inbound migration"


@pytest.mark.parametrize(
    ("geography", "within", "sent"),
    [
        ("county:*", None, {"for": "county:*"}),
        ("county:*", "State:06", {"for": "county:*", "in": "state:06"}),
        ("county:037", "state:06", {"for": "county:037", "in": "state:06"}),
        ("tract", "state:06", {"for": "tract:*", "in": "state:06"}),
        (
            "block",
            "county:001 state:06",
            {"for": "block:*", "in": "state:06 county:001"},
        ),
    ],
)
def test_places_follow_the_rules_of_census(census, geography, within, sent):
    get(geography=geography, within=within)
    params = census[0][0][1]
    assert {k: v for k, v in params.items() if k in ("for", "in")} == sent


def test_the_key_is_never_shown(census, monkeypatch):
    kept = []
    load = cache.load

    async def watched(name, *rest):
        kept.append(name)
        return await load(name, *rest)

    monkeypatch.setattr(cache, "load", watched)
    result = get()
    assert KEY not in result.model_dump_json()
    assert "not endorsed or certified" in result.provenance.notice
    # The same request is answered from memory, whose names do not hold the key either.
    assert get().provenance.cached and len(census[0]) == 1
    assert kept and not any(KEY in name for name in kept)


def test_the_web_client_does_not_log_a_key(caplog):
    caplog.set_level(logging.DEBUG)
    assert not logging.getLogger("httpcore").isEnabledFor(logging.INFO)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text="ok"))

    async def ask():
        async with httpx.AsyncClient(transport=transport) as client:
            await client.get("https://example.org", params={"key": KEY})

    asyncio.run(ask())
    assert KEY not in caplog.text


def test_no_figures_is_not_a_failure(monkeypatch):
    async def attempt(*arguments, **more):
        return httpx.Response(204)

    monkeypatch.setattr(http, "_attempt", attempt)
    with pytest.raises(NotFound, match="no figures"):
        asyncio.run(http.get_page("https://example.org", {"key": KEY}))


def test_every_key_turns_on_tools_and_says_where_to_get_it():
    assert keys.KEYS.keys() == server.WITH_KEY.keys()
    assert all(key.signup.startswith("https://") for key in keys.KEYS.values())
    assert keys.hide(f"https://example.org/?key={KEY}").endswith("=<CENSUS_API_KEY>")


def test_a_refused_key_is_explained(census):
    census[1][0] = b"<!DOCTYPE html><html><head><title>Invalid Key</title>"
    with pytest.raises(InvalidInput, match="did not accept the key"):
        get()
    # The refusal is not kept: the next call asks again.
    census[1][0] = json.dumps(TRACTS).encode()
    assert get().rows


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        ({"names": ["B19013"]}, "no variable 'B19013'"),
        ({"names": []}, "1 to 20 variables"),
        ({"geography": "zip"}, "no geography 'zip'"),
        ({"geography": "tract"}, "needs its state"),
        ({"geography": "tract", "within": "state:*"}, "needs its state"),
        ({"geography": "tract:400100", "within": "state:06"}, "needs its county"),
        ({"geography": "block", "within": "state:06"}, "needs its county"),
        ({"geography": "county:037"}, "needs its state"),
        ({"geography": "county", "within": "tract:1"}, "not within a tract"),
        ({"geography": "us", "within": "state:06"}, "Leave out `within`"),
        ({"geography": "county", "within": "California"}, "Not a place"),
        ({"within": "state:06"}, "needs a `geography`"),
        (
            {
                "dataset": "timeseries/qwi/sa",
                "names": ["Emp"],
                "geography": "state:*",
            },
            "every state at once",
        ),
        ({"geography": "state=06&x"}, "Not a geography"),
        ({"time": "2025-01"}, "not a `time`"),
        ({"time": "last month"}, "Not a period"),
        ({"time": "2024-01 to 2025-06"}, "Not a period"),
        ({"filters": {"SEX": "1"}}, "'SEX' to filter by"),
        ({"dataset": "cps/voting/nov", "names": ["PES1"]}, "survey weight"),
        (
            {"dataset": "timeseries/eits/marts", "names": ["cell_value"]},
            "time, category_code",
        ),
    ],
)
def test_what_census_would_refuse_is_explained_first(census, arguments, says):
    with pytest.raises((InvalidInput, NotFound), match=says):
        get(**arguments)
    assert not census[0]


def test_time_series_takes_a_period_and_filters(census):
    get(
        "timeseries/eits/marts",
        ["cell_value"],
        time="from 2025-01 to 2025-06",
        filters={"category_code": "44X72"},
    )
    assert census[0][0][1] == {
        "get": "cell_value",
        "time": "from 2025-01 to 2025-06",
        "category_code": "44X72",
        "key": KEY,
    }


def test_symbols_of_the_monthly_indicators(census):
    census[1][0] = json.dumps(
        [["cell_value", "time"], ["700000", "2025-01"], ["(S)", "2025-02"]]
    ).encode()
    result = get(
        "timeseries/eits/marts",
        ["cell_value"],
        time="to 2025-02",
        filters={"category_code": "44X72"},
    )
    assert [row["cell_value"] for row in result.rows] == [700000, "(S)"]
    assert any(w.startswith("(S) means withheld") for w in result.warnings)


def test_search_says_whether_the_figures_can_be_read():
    def note(has_key):
        found = variables.search_variables("income", "acs/acs5", None, has_key)
        return asyncio.run(found).warnings[0]

    assert "CENSUS_API_KEY" in note(False)
    assert "census_get_api_data" in note(True)


def test_the_tool_is_there_only_with_a_key(monkeypatch):
    async def names():
        async with Client(server.mcp) as client:
            found = await client.call_tool(
                "search_tools", {"query": "census_get_api_data"}
            )
            return found.content[0].text

    assert "census_get_api_data" not in asyncio.run(names())
    monkeypatch.setattr(closest, "tools", list(closest.tools))
    monkeypatch.setattr(server.clear_errors, "names", list(server.clear_errors.names))
    server.offer_with_keys({api_data.KEY: KEY})
    try:
        assert "census_get_api_data" in asyncio.run(names())
    finally:
        server.mcp.local_provider.remove_tool("census_get_api_data")


def test_a_web_server_refuses_a_census_key():
    chosen = settings.read({"CENSUS_API_KEY": KEY})
    assert chosen.keys == {api_data.KEY: KEY} and KEY not in repr(chosen)
    with pytest.raises(ValueError, match="local use") as refused:
        settings.read({"CENSUS_API_KEY": KEY, "UNITEDSTATS_TRANSPORT": "http"})
    assert KEY not in str(refused.value)
