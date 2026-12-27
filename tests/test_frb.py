"""Offline tests of the Federal Reserve Board's releases."""

import asyncio
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from frb_files import G17, G19, H6, H10, H15
from frb_wealth_files import DFA, pack
from frb_wealth_files import FILES as WEALTH_FILES
from script_runner import script_rows

from unitedstats.answer_check.schemas import Wanted
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import Download
from unitedstats.frb import checks, client, wealth
from unitedstats.frb.archive import ARCHIVED
from unitedstats.frb.constants import RELEASES
from unitedstats.frb.parse import parse
from unitedstats.reproduce.tools import reproduce_code

FILES = {
    RELEASES["G17"].url: G17,
    RELEASES["G19"].url: G19,
    RELEASES["H15"].url: H15,
    RELEASES["H6"].url: H6,
    RELEASES["H10"].url: H10,
    wealth.URL: DFA,
}

EURO = "Exchange rate, EMU Members Euro (USD per EUR)"
POUND = "Exchange rate, United Kingdom Pound (USD per GBP)"
YEN = "Exchange rate, Japan Yen"
BOLIVAR = "Exchange rate, Venezuela Bolivar"
BROAD = "Nominal Broad Dollar Index"
OLD = "Nominal Major Currencies Dollar Index (Goods Only), discontinued after 2019"


@pytest.fixture(autouse=True)
def downloads(monkeypatch):
    cache.clear()
    urls = []

    async def get_file(url):
        urls.append(url)
        day = datetime(2026, 12, 24, tzinfo=UTC)
        return Download(FILES[url], day, day.replace(day=16))

    monkeypatch.setattr(client, "get_file", get_file)
    monkeypatch.setattr(wealth, "get_file", get_file)
    yield urls
    cache.clear()


def get(*args):
    return asyncio.run(client.get_series(*args))


def search(query):
    return [m.series_name for m in asyncio.run(client.search(query)).matches]


def test_titles_units_and_periods():
    found = parse(G17) | parse(G19)
    assert {n: (s.title, s.units, s.seasonally_adjusted) for n, s in found.items()} == {
        "IP.B50001.S": ("Industrial production: Total index", "Index 2022=100", True),
        "IP.B50001.S.Q": ("Industrial production: Total index", "Index 2022=100", True),
        "IP.TB56400.A": (
            "Industrial production: Finished processing--gross value",
            "Index 2022=100",
            None,
        ),
        "MVA.TOTASS.S": (
            "Motor vehicles: Total motor vehicle assemblies",
            "Millions of units, annual rate",
            True,
        ),
        "IP.G21.S": (
            "Industrial production: Mining (NAICS = 21)",
            "Index 2022=100",
            True,
        ),
        "CAPUTL.B50001.S": ("Capacity utilization: Total index", "Percent", True),
        "GVIP.T50030.S": (
            (
                "Gross value of products: Final products and nonindustrial supplies--gross "
                "value"
            ),
            "Billions of 2017 dollars, annual rate",
            True,
        ),
        "DTCTL_@%A_BA.M": (
            (
                "Percent change of total consumer credit, seasonally adjusted at an annual "
                "rate"
            ),
            "Percent",
            True,
        ),
        "DTCTL.M": (
            "Total consumer credit owned and securitized, seasonally adjusted level",
            "Millions of dollars",
            True,
        ),
        "DTCTLVENA_N.M": (
            (
                "Average amount financed for new car loans at finance companies, not "
                "seasonally adjusted"
            ),
            "Dollars",
            False,
        ),
    }
    assert list(found["IP.B50001.S"].values) == ["1919-01", "2026-11"]
    assert list(found["IP.B50001.S.Q"].values) == ["2026-Q3"]
    assert list(found["IP.TB56400.A"].values) == ["2025"]


def test_values_citation_and_cache(downloads):
    result = get(["ip.b50001.s", "DTCTL.M"], 2026, 2026)
    production, credit = result.series
    assert "newest months are preliminary" in result.warnings[-1]
    assert [(o.period, o.value) for o in production.observations] == [
        ("2026-11", 102.2902)
    ]
    assert credit.observations[0].value == 5224398.15
    assert "Board of Governors" in production.citation
    assert "IP.B50001.S, file of 2026-12-16" in production.citation
    assert "Public domain" in result.provenance.licence
    assert not result.provenance.cached
    assert get(["IP.B50001.S"], 2026).provenance.cached and len(downloads) == 2


def test_levels_of_consumer_credit_have_breaks():
    assert any("December 2024" in w for w in get(["DTCTL.M"], 2026).warnings)
    for name in ("DTCTL_@%A_BA.M", "IP.B50001.S"):
        assert not any("December 2024" in w for w in get([name], 2026).warnings)
    assert not client.has_breaks("DTCTL_XDF_BA.M")


def test_months_without_a_value_are_left_out_and_reported():
    result = get(["DTCTLVENA_N.M"], 2026, 2026)
    observations = result.series[0].observations
    assert [o.period for o in observations] == ["2026-09", "2026-06"]
    assert "2 of the 4 periods" in result.warnings[0]


def test_wrong_requests():
    assert "NOPE.M is not in the G19" in get(["DTCTL.M", "NOPE.M"], 2026).warnings[0]
    with pytest.raises(NotFound, match="runs from 2025 to 2025"):
        get(["IP.TB56400.A"], 1990, 1991)
    for arguments in (
        ([],),
        (['X"); import os #'],),
        (["IP.B50001.S"], 2026, 2020),
        ([f"IP.{n}" for n in range(26)],),
    ):
        with pytest.raises(InvalidInput):
            get(*arguments)


def test_too_many_values(monkeypatch):
    monkeypatch.setattr(client.constants, "MAX_OBSERVATIONS", 1)
    with pytest.raises(InvalidInput, match="2 values"):
        get(["IP.B50001.S"], 1919, 2026)


def test_search():
    assert search("factory capacity use")[0].startswith("CAPUTL")
    assert search("Total industrial production")[0] == "IP.B50001.S"
    assert search("cars built")[0] == "MVA.TOTASS.S"
    assert search("consumer debt growth")[0] == "DTCTL_@%A_BA.M"
    assert search("zebra") == []
    assert "DTCTL.M" in search("")


def test_changed_layout():
    with pytest.raises(UpstreamError, match="layout"):
        parse(b"not a zip")
    with pytest.raises(UpstreamError, match="layout"):
        parse(G19.replace(b"FREQ=", b"FRXQ="))


def test_archive_reads_one_series():
    g17, g19, h6, dfa = ARCHIVED
    assert g17.read(G17, g17.example_series).values["2026-11"] == 102.2902
    assert g19.read(G19, "dtctlvena_n.m").values["2026-07"] is None
    assert g19.read(G19, "NOPE") is None
    assert h6.read(H6, h6.example_series).values["2026-11"] == 23623.4
    assert dfa.read(DFA, dfa.example_series).values["2026-Q3"] == 29.0
    assert dfa.read(DFA, "wealth/net_worth/share/Nobody") is None


@pytest.fixture
def fake_server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(next(FILES[u] for u in FILES if u.endswith(self.path)))

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def run_script(tool, arguments, language, server, folder):
    """The rows of the CSV file that the script's table makes."""
    code = reproduce_code(tool, arguments, language).scripts[0].code
    code = code.replace("https://www.federalreserve.gov", server)
    return script_rows(code, language, folder)


@pytest.mark.parametrize("language", ["python", "r"])
def test_script_runs(language, fake_server, tmp_path):
    arguments = {
        "series_names": [
            "IP.B50001.S",
            "DTCTL_@%A_BA.M",
            "DTCTLVENA_N.M",
            "M2.M",
            "RXI$US_N.B.EU",
        ],
        "end_year": 2026,
        "latest": 1,
    }
    rows = run_script("frb_get_series", arguments, language, fake_server, tmp_path)
    assert {(r["series"], r["date"]): float(r["value"]) for r in rows} == {
        ("IP.B50001.S", "2026-11-30"): 102.2902,
        ("DTCTL_@%A_BA.M", "2026-10-31"): 1.42,
        ("DTCTLVENA_N.M", "2026-09-30"): 42734.14,
        ("M2.M", "2026-11-30"): 23623.4,
        ("RXI$US_N.B.EU", "2026-12-18"): 1.0693,
    }


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize("by", ["wealth", "race"])
def test_wealth_script_runs(by, language, fake_server, tmp_path):
    arguments = {"by": by, "component": "real_estate", "latest": 2}
    rows = run_script(
        "frb_get_wealth_distribution", arguments, language, fake_server, tmp_path
    )
    words = {label: word for word, label in wealth.LABELS.items()}
    # The top 1% is a word of the file only by income.
    words["Top 1%"] = "Top 1%"
    result = asyncio.run(wealth.get_distribution(**arguments))
    assert {
        (r["period"], r["group"]): (float(r["level"]), float(r["share"])) for r in rows
    } == {
        (o.period, words.get(g.group, g.group)): (o.level, o.share)
        for g in result.groups
        if g.group != wealth.EVERYONE
        for o in g.observations
    }


def test_interest_rates():
    found = parse(H15)
    assert set(found) == {
        "RIFLGFCY10_N.B",
        "RIFLGFCY10_N.M",
        "RIFLGFCY10_N.A",
        "RIFSPBLP_N.B",
        "RIFSPBLP_N.D",
    }
    ten = found["RIFLGFCY10_N.B"]
    assert (ten.units, ten.frequency) == ("Percent", "business days")
    assert ten.seasonally_adjusted is None
    assert ten.title == (
        "Market yield on U.S. Treasury securities at 10-year constant maturity, quoted "
        "on investment basis"
    )
    result = get(["RIFLGFCY10_N.B"], None, None, 2)
    assert [(o.period, o.value) for o in result.series[0].observations] == [
        ("2026-12-22", 5.02),
        ("2026-12-21", 5.02),
    ]
    assert not result.warnings
    assert "H.15 Selected Interest Rates" in result.series[0].citation
    assert search("10-year treasury yield")[:2] == ["RIFLGFCY10_N.M", "RIFLGFCY10_N.B"]
    with pytest.raises(InvalidInput, match="at least 1"):
        get(["RIFLGFCY10_N.B"], None, None, 0)


def test_a_series_that_stopped_says_so():
    warnings = get(["RIFSPBLP_N.B"], None, None, 1).warnings
    assert warnings == [
        (
            "The newest value of RIFSPBLP_N.B is for 1955-08-04. The Board has published "
            "none since, in a file that runs to 2026-12-22."
        )
    ]


def test_money_and_exchange_rates():
    found = parse(H6) | parse(H10)
    assert {
        n: (s.title, s.units, s.frequency, s.seasonally_adjusted)
        for n, s in found.items()
    } == {
        "M1.M": ("M1, seasonally adjusted", "Billions of dollars", "monthly", True),
        "M2.M": ("M2, seasonally adjusted", "Billions of dollars", "monthly", True),
        "M2_N.M": (
            "M2, not seasonally adjusted",
            "Billions of dollars",
            "monthly",
            False,
        ),
    } | {
        name: (title, units, often, None)
        for name, title, units, often in (
            ("RXI$US_N.B.EU", EURO, "U.S. dollars per EUR", "business days"),
            ("RXI$US_N.M.EU", EURO, "U.S. dollars per EUR", "monthly"),
            ("RXI$US_N.A.EU", EURO, "U.S. dollars per EUR", "annual"),
            ("RXI$US_N.M.UK", POUND, "U.S. dollars per GBP", "monthly"),
            ("RXI_N.B.JA", YEN, "Japan Yen per U.S. dollar", "business days"),
            (
                "RXI_N.B.VES",
                BOLIVAR,
                "Venezuela Bolivar per U.S. dollar",
                "business days",
            ),
            ("RXI_N.M.VE", BOLIVAR, "Venezuela Bolivar per U.S. dollar", "monthly"),
            ("JRXWTFB_N.B", BROAD, "Index, January 2006=100", "business days"),
            ("JRXWTFB_N.M", BROAD, "Index, January 2006=100", "monthly"),
            ("V0.JRXWTFN_N.M", OLD, "Index, March 1973=100", "monthly"),
        )
    }


def test_m1_is_not_compared_across_its_break():
    result = get(["M1.M", "M2.M"], 2020, 2020)
    assert [o.value for o in result.series[0].observations] == [16312.5, 4856.4]
    assert client.M1_BREAK in result.warnings and client.MONEY in result.warnings
    assert client.M1_BREAK not in get(["M2.M"], 2020, 2020).warnings
    assert client.has_m1_break("MDL_N.M") and not client.has_m1_break("MCU.M")


def test_an_exchange_rate_says_its_direction_and_leaves_out_holidays():
    result = get(["RXI$US_N.B.EU"], 2026)
    observations = result.series[0].observations
    assert [o.period for o in observations if o.period < "2026-12"] == ["2026-11-25"]
    assert all(o.value > 0 for o in observations)
    assert "1 of the 4 periods" in result.warnings[0]
    assert client.RATES in result.warnings and client.DIRECTION in result.warnings
    assert "H.10" in result.series[0].citation
    assert client.BOLIVAR in get(["RXI_N.M.VE"], 2018).warnings
    assert client.OLD_INDEXES in get(["V0.JRXWTFN_N.M"], 2019).warnings
    assert client.DOLLAR_INDEX in get(["JRXWTFB_N.B"], None, None, 1).warnings


def test_search_finds_money_and_exchange_rates():
    assert set(search("money supply")[:2]) == {"M1.M", "M2.M"}
    assert search("dollar to euro exchange rate")[0].startswith("RXI$US_N")
    assert search("dollar index")[0].startswith("JRXWTFB_N")


def test_a_rate_cited_for_a_month_or_a_year_is_the_average_of_the_board():
    def values(series_id):
        wanted = {series_id: Wanted({"2026-11"}, False)}
        reading = asyncio.run(checks.read_series(wanted))
        assert not reading.errors, reading.errors
        return {p: o.value for p, o in reading.series[series_id].observations.items()}

    euro = values("RXI$US_N.B.EU")
    assert (euro["2026-12-18"], euro["2026-11"], euro["2025"]) == (
        1.0693,
        1.1055,
        1.1306,
    )
    assert "2026-11-26" not in euro
    assert values("RXI_N.B.VES")["2026-11"] == 907.0376


def distribution(*args, **kwargs):
    return asyncio.run(wealth.get_distribution(*args, **kwargs))


def test_wealth_by_group():
    result = distribution(latest=2)
    groups = {g.group: g for g in result.groups}
    assert list(groups) == [
        "Top 0.1%",
        "Next 0.9%",
        "Next 9%",
        "Next 40%",
        "Bottom 50%",
        "All households",
        "Top 1%",
        "Top 10%",
    ]
    bottom = groups["Bottom 50%"]
    assert [(o.period, o.level, o.share) for o in bottom.observations] == [
        ("2026-Q3", 4666605, 2.5),
        ("2026-Q2", 4575975, 2.4),
    ]
    assert not bottom.combined and bottom.minimum_wealth is None
    top = groups["Top 1%"]
    assert top.combined and top.observations[0].level == 23961593 + 29977452
    assert top.observations[0].share == 29.0
    assert (top.minimum_wealth, top.minimum_wealth_period) == (13887521, "2025-Q3")
    assert groups["All households"].observations[0].level == 185996211
    assert groups["All households"].households == 134486431
    text = " ".join(result.warnings)
    for words in ("estimates", "revises", "inflation", "typical household"):
        assert words in text
    assert "file of 2026-12-16" in result.citation


def test_wealth_by_race_and_generation():
    race = distribution("race", "home_mortgages")
    assert {g.group for g in race.groups} == {
        "White",
        "Black",
        "Hispanic",
        "Other",
        "All households",
    }
    assert race.component == "Home mortgages"
    assert wealth.RACE in race.warnings and wealth.RANKED not in race.warnings
    groups = [g.group for g in distribution("generation").groups]
    assert "Gen X (born 1965-1980)" in groups


@pytest.mark.parametrize("by", ["wealth", "income", "age", "education", "race"])
def test_the_shares_are_those_the_levels_give(by):
    table = wealth.parse(DFA)[by]
    everyone = table.levels[wealth.EVERYONE]
    for group, periods in table.levels.items():
        for period, row in periods.items():
            for column, level in row.items():
                share = round(100 * level / everyone[period][column], 1)
                assert table.shares[group][period][column] == share


def test_wrong_requests_for_wealth():
    with pytest.raises(NotFound, match="from 2025-Q3 to 2026-Q3"):
        distribution(start_year=1970, end_year=1971)
    with pytest.raises(InvalidInput, match="quarters"):
        distribution(latest=0)
    changed = {
        name: text.replace("Net worth", "Worth") for name, text in WEALTH_FILES.items()
    }
    with pytest.raises(UpstreamError, match="layout"):
        wealth.parse(pack(changed))
