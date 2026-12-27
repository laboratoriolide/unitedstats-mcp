"""Offline tests, against a stand-in for the College Scorecard API (scorecard_api.py)."""

import asyncio
import csv
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import traceback
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest
from scorecard_api import COHORTS, answer, dictionary

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache, http, keys
from unitedstats.core.errors import (
    InvalidInput,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.http import Download
from unitedstats.reproduce.tools import reproduce_code
from unitedstats.scorecard import client, constants, tools

KEY = "a-secret-key"
HARVARD, OHIO_STATE, LIMA, DAWN, BIBLE = 166027, 204796, 204671, 130873, 102580
COLUMBUS, BERKELEY, DESIGN = 202222, 110635, 113582


@pytest.fixture(autouse=True)
def asked(monkeypatch):
    made = []

    async def get_page(url, params, headers):
        assert url == constants.SCHOOLS and headers == {"X-Api-Key": KEY}
        made.append(params)
        return Download(json.dumps(answer(params)).encode(), datetime.now(UTC))

    async def get_file(url):
        assert url == constants.DICTIONARY
        return Download(dictionary(), datetime.now(UTC))

    monkeypatch.setattr(client, "get_page", get_page)
    monkeypatch.setattr(client, "get_file", get_file)
    monkeypatch.setattr(keys, "_held", {constants.KEY: KEY})
    cache.clear()
    return made


def get(*ids, measures=None):
    return asyncio.run(tools.scorecard_get_colleges(list(ids), measures))


def figures(college):
    return {f.measure: f for f in college.figures}


def compare(state, measure, **more):
    return asyncio.run(tools.scorecard_compare_state(state, measure, **more))


def test_each_figure_has_its_own_year_and_students():
    found = figures(get(OHIO_STATE).colleges[0])
    shown = {m: (f.value, f.period, f.students) for m, f in found.items()}
    # As in the department's own file: see scripts/live_check_scorecard.py.
    assert shown == {
        "undergraduates": (45638, "2024", None),
        "admission_rate": (60.57, "2024", None),
        "tuition_in_state": (13641, "2025-2026", None),
        "tuition_out_of_state": (42423, "2025-2026", None),
        "tuition_program": (None, None, None),
        "cost_of_attendance": (31162, "2024-2025", None),
        "average_net_price": (17269, "2024-2025", None),
        "graduation_rate": (86.59, "2019", 7702),
        "award_rate_8_years": (82.58, "2017-2018", None),
        "pell_grant_rate": (23.0, "2024-2025", None),
        "federal_loan_rate": (28.71, "2024-2025", None),
        "median_debt_of_graduates": (19500, "2024-2025", 10816),
        "earnings_4_years_after_completing": (70682, "2022-2023", 12019),
        "earnings_10_years_after_entry": (67080, "2022-2023", 15958),
    }
    assert found["graduation_rate"].group == COHORTS["C150_4"]


def test_a_figure_that_is_not_there_is_not_a_zero():
    result = get(BIBLE, COLUMBUS, DESIGN)
    bible, columbus, design = map(figures, result.colleges)
    assert bible["median_debt_of_graduates"].value is None
    assert "not a zero" in bible["median_debt_of_graduates"].note
    assert "Open admission" in columbus["admission_rate"].note
    # This one does choose whom it admits, and its rate is withheld.
    assert "Withheld" in design["admission_rate"].note
    assert "Only 4 students" in bible["graduation_rate"].note


def test_a_state_in_order():
    result = compare("ohio", "graduation_rate")
    assert [(r.id, r.value) for r in result.colleges] == [
        (OHIO_STATE, 86.59),
        (LIMA, 23.94),
    ]
    assert (result.state, result.total, result.compared) == ("OH", 2, 2)
    assert "not a ranking of quality" in result.warnings[0]
    lowest = compare("OH", "graduation_rate", order="lowest", limit=1)
    assert [r.id for r in lowest.colleges] == [LIMA]
    assert any("1 of the 2" in w for w in lowest.warnings)


def test_colleges_out_of_the_order_are_named():
    result = compare("CA", "graduation_rate")
    assert [r.id for r in result.colleges] == [BERKELEY]
    assert result.few_students == ["Design Institute of San Diego"]
    result = compare("CA", "admission_rate")
    assert result.no_figure == ["Design Institute of San Diego"]


# The key.


def through_the_web(monkeypatch, reply):
    """The real download code, with a transport that gives `reply`."""
    sent = []

    def handle(request):
        sent.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply

    real = httpx.AsyncClient

    def make(**settings):
        return real(transport=httpx.MockTransport(handle), **settings)

    monkeypatch.setattr(client, "get_page", http.get_page)
    monkeypatch.setattr(http.httpx, "AsyncClient", make)
    monkeypatch.setattr(http, "ATTEMPTS", 1)
    return sent


def test_the_key_is_in_no_result_address_or_cache_name(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    kept = []
    load = cache.load

    async def watched(name, *rest):
        kept.append(name)
        return await load(name, *rest)

    monkeypatch.setattr(cache, "load", watched)
    query = {"id": str(HARVARD), "fields": ",".join(client.ALL_FIELDS)}
    reply = answer(query | {"per_page": "100"})
    sent = through_the_web(monkeypatch, httpx.Response(200, json=reply))
    result = get(HARVARD)
    assert sent[0].headers["X-Api-Key"] == KEY and KEY not in str(sent[0].url)
    assert KEY not in result.model_dump_json()
    assert kept and not any(KEY in name for name in kept)
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    ("reply", "error", "says"),
    [
        # As api.data.gov answers a wrong key, with the key added to be sure.
        (
            httpx.Response(403, json={"error": {"code": "API_KEY_INVALID", "k": KEY}}),
            InvalidInput,
            "did not accept the key",
        ),
        (httpx.Response(429, text=KEY), UpstreamUnavailable, "1,000 an hour"),
        (httpx.Response(500, text=KEY), UpstreamUnavailable, "HTTP 500"),
        (httpx.Response(200, text=KEY), UpstreamError, "expected form"),
        (httpx.ConnectError(f"no route for {KEY}"), UpstreamUnavailable, "not reach"),
    ],
)
def test_the_key_is_in_no_error(monkeypatch, caplog, reply, error, says):
    caplog.set_level(logging.DEBUG)
    through_the_web(monkeypatch, reply)
    with pytest.raises(error, match=says) as caught:
        get(HARVARD)
    assert KEY not in str(caught.value) and KEY not in caplog.text
    # What a client or a log would print of it.
    assert KEY not in "".join(traceback.format_exception_only(caught.value))


def test_a_key_with_other_characters_is_not_sent(monkeypatch, asked):
    monkeypatch.setattr(keys, "_held", {constants.KEY: "half a\nkey"})
    with pytest.raises(InvalidInput, match="is not a key") as caught:
        get(HARVARD)
    assert "half" not in str(caught.value) and not asked


# The answer check.


def cite(series_id, value, unit, period):
    return CitedFigure(
        source="scorecard",
        series_id=series_id,
        value=value,
        unit=unit,
        period=period,
    )


def check(*cited):
    return asyncio.run(check_answer("What is this college like?", list(cited)))


def test_check_answer_reads_the_figures(asked):
    result = check(
        cite("graduation_rate/204796", "87", "percent", "2019"),
        cite("average_net_price/166027", "19,148", "dollars", "2024-2025"),
        cite("average_net_price/166027", "17,269", "dollars", "2024-2025"),
        cite("undergraduates/110635", "33068", "students", "2024"),
    )
    assert result.confirmed == [0, 1, 3]
    assert [(p.figure, p.check) for p in result.problems] == [(2, "value")]
    # One request for all the colleges.
    assert len(asked) == 1


# The scripts.


@pytest.fixture(scope="module")
def web():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith(".xlsx"):
                body, status = dictionary(), 200
            elif self.headers["X-Api-Key"] == KEY and KEY not in self.path:
                query = dict(parse_qsl(urlsplit(self.path).query))
                body, status = json.dumps(answer(query)).encode(), 200
            else:
                body, status = b"{}", 403
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    site = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=site.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{site.server_port}/"
    site.shutdown()


SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}


def run(tool, arguments, language, web, folder):
    rscript = shutil.which("Rscript")
    if language == "r" and not rscript:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    code = reproduce_code(tool, arguments, language).scripts[0].code
    assert KEY not in code
    code = code.replace(constants.SCHOOLS, f"{web}schools")
    code = code.replace(constants.DICTIONARY, f"{web}dictionary.xlsx")
    path = folder / "script"
    path.write_text(code + SAVE[language], encoding="utf-8")
    return subprocess.run(
        [sys.executable if language == "python" else rscript, str(path)],
        check=False,
        cwd=folder,
        env={
            **os.environ,
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
            "PYTHONIOENCODING": "utf-8",
            constants.KEY: KEY,
        },
        capture_output=True,
        encoding="utf-8",
        timeout=120,
    )


def rows_of(done, folder):
    assert done.returncode == 0, done.stderr
    assert KEY not in done.stdout + done.stderr
    files = [f for f in (folder / "data/raw").rglob("*") if f.is_file()]
    assert len(files) >= 2
    assert not any(KEY.encode() in f.read_bytes() for f in files)
    with open(folder / "out.csv", encoding="utf-8") as file:
        return [
            (
                int(row["id"]),
                row["measure"],
                None if row["value"] == "NA" else float(row["value"]),
                None if row["students"] == "NA" else int(row["students"]),
                None if row["group"] == "NA" else row["group"],
            )
            for row in csv.DictReader(file)
        ]


@pytest.mark.parametrize("language", ["python", "r"])
def test_college_scripts_match_the_tool(language, web, tmp_path):
    ids = [OHIO_STATE, DAWN, BIBLE, HARVARD]
    done = run("scorecard_get_colleges", {"ids": ids}, language, web, tmp_path)
    ours = [
        (c.id, f.measure, f.value, f.students, f.group)
        for c in get(*ids).colleges
        for f in c.figures
    ]
    assert rows_of(done, tmp_path) == [
        # The script keeps the number of students of a figure that is withheld.
        (*row[:3], theirs[3] if row[2] is None else row[3], row[4])
        for row, theirs in zip(ours, rows_of(done, tmp_path), strict=True)
    ]
