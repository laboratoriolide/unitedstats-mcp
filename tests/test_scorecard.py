"""Offline tests, with rows cut from the College Scorecard file (scorecard_files.py)."""

import asyncio
import csv
import os
import shutil
import subprocess
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from scorecard_files import LINK, PAGE, archive, dictionary

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache
from unitedstats.core.errors import UpstreamError
from unitedstats.core.http import Download
from unitedstats.reproduce.tools import reproduce_code
from unitedstats.scorecard import constants, files, tools

OHIO_STATE, LIMA, HARVARD, BERKELEY = 204796, 204671, 166027, 110635
COLUMBUS, BIBLE, DESIGN, DAWN = 202222, 102580, 113582, 130873
FILES = {constants.PAGE: PAGE, LINK: archive(), constants.DICTIONARY: dictionary()}


@pytest.fixture(autouse=True)
def published(monkeypatch):
    found = dict(FILES)

    async def get_file(url, page=False):
        return Download(found[url], datetime.now(UTC))

    monkeypatch.setattr(files, "get_file", get_file)
    cache.clear()
    return found


def get(*ids):
    return asyncio.run(tools.scorecard_get_colleges(list(ids)))


def figures(college):
    return {f.measure: f for f in college.figures}


def compare(state, measure, **more):
    return asyncio.run(tools.scorecard_compare_state(state, measure, **more))


def test_each_figure_has_its_own_year_and_students():
    result = get(OHIO_STATE)
    found = figures(result.colleges[0])
    assert {m: (f.value, f.period, f.students) for m, f in found.items()} == {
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
    assert result.edition == "2026-11-02"


def test_withheld_and_missing_figures_are_not_zeros():
    bible, columbus, design, dawn, lima = map(
        figures, get(BIBLE, COLUMBUS, DESIGN, DAWN, LIMA).colleges
    )
    debt = bible["median_debt_of_graduates"]
    assert debt.value is None and "Withheld" in debt.note
    assert "Not reported" in bible["tuition_program"].note
    assert "Only 4 students" in bible["graduation_rate"].note
    assert "Open admission" in columbus["admission_rate"].note
    assert "Withheld" in design["admission_rate"].note
    # It charges by program, and its students started later.
    assert dawn["tuition_program"].value == 15795
    assert "largest program" in dawn["average_net_price"].note
    assert (dawn["graduation_rate"].value, dawn["graduation_rate"].period) == (
        75.83,
        "2022",
    )
    assert "all its campuses" in lima["median_debt_of_graduates"].note


@pytest.mark.parametrize(
    ("name", "ids", "says"),
    [
        ("University of California, Berkeley", [BERKELEY], []),
        ("Ohio State University", [OHIO_STATE, LIMA], ["Ask the person", "one figure"]),
        ("St. John's University", [174792, 195809], ["Ask the person"]),
        # Ohio State does not list these initials, and Oregon State does.
        ("OSU", [209542], ["Only another name", "one figure"]),
    ],
)
def test_names_that_fit_several_colleges(name, ids, says):
    result = asyncio.run(tools.scorecard_search_colleges(name))
    assert sorted(c.id for c in result.colleges) == sorted(ids)
    assert len(result.warnings) == len(says)
    for part, warning in zip(says, result.warnings, strict=True):
        assert part in warning


def test_a_state_in_order_names_who_is_left_out():
    result = compare("ohio", "graduation_rate")
    shown = [(r.id, r.value) for r in result.colleges]
    assert shown == [(OHIO_STATE, 86.59), (LIMA, 23.94)]
    assert "not a ranking of quality" in result.warnings[0]
    assert compare("OH", "graduation_rate", order="lowest").colleges[0].id == LIMA
    result = compare("CA", "graduation_rate")
    assert [r.id for r in result.colleges] == [BERKELEY]
    assert result.few_students == ["Design Institute of San Diego"]
    result = compare("CA", "admission_rate")
    assert result.no_figure == ["Design Institute of San Diego"]


def test_a_page_without_the_link_is_an_error(published):
    published[constants.PAGE] = b"<html>Coming soon</html>"
    with pytest.raises(UpstreamError, match="no longer links to the file"):
        get(HARVARD)


ON_THE_WEB = """
import asyncio
from fastmcp import Client
from unitedstats.server import leave_out_local_only, mcp

async def main():
    leave_out_local_only()
    async with Client(mcp) as client:
        question = "What is the graduation rate of Ohio State University?"
        plan = await client.call_tool("plan_query", {"question": question})
        gap = plan.structured_content["not_covered"][0]
        assert gap["agency"] == "Department of Education", plan
        assert "own computer" in str(plan.structured_content["guidance"])
        found = await client.call_tool("search_tools", {"query": "college admission rate"})
        assert "scorecard_" not in str(found), found
        call = {"name": "scorecard_get_colleges", "arguments": {"colleges": ["1"]}}
        answer = await client.call_tool("call_tool", call, raise_on_error=False)
        assert answer.is_error and "There is no tool" in str(answer), answer

asyncio.run(main())
"""


def test_a_web_server_leaves_the_college_tools_out_and_says_why():
    # In a process of its own, because it changes the server for good.
    run = subprocess.run(
        [sys.executable, "-c", ON_THE_WEB], check=False, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stderr


def test_check_answer_reads_the_figures():
    cited = [
        CitedFigure(
            source="scorecard", series_id=series, value=value, unit=unit, period=period
        )
        for series, value, unit, period in (
            ("graduation_rate/204796", "87", "percent", "2019"),
            ("average_net_price/166027", "19,148", "dollars", "2024-2025"),
            ("average_net_price/166027", "17,269", "dollars", "2024-2025"),
            ("median_debt_of_graduates/102580", "0", "dollars", "2024-2025"),
        )
    ]
    result = asyncio.run(check_answer("What are these colleges like?", cited))
    assert result.confirmed == [0, 1]
    assert {p.figure for p in result.problems} == {2, 3}


# The scripts.


@pytest.fixture(scope="module")
def web():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            here = f"http://127.0.0.1:{self.server.server_port}/"
            body = {
                "/page": PAGE.replace(b"https://", here.encode()),
                "/dictionary": FILES[constants.DICTIONARY],
            }.get(self.path, FILES[LINK])
            self.send_response(200)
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
    code = next(
        s.code
        for s in reproduce_code(tool, arguments).scripts
        if s.language == language
    )
    code = code.replace(f'"{constants.PAGE}"', f'"{web}page"')
    code = code.replace(constants.DICTIONARY, f"{web}dictionary")
    code = code.replace('"https://ed-public', f'"{web}ed-public')
    path = folder / "script"
    path.write_text(code + SAVE[language], encoding="utf-8")
    done = subprocess.run(
        [sys.executable if language == "python" else rscript, str(path)],
        check=False,
        cwd=folder,
        env={
            **os.environ,
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
            "PYTHONIOENCODING": "utf-8",
        },
        capture_output=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    with open(folder / "out.csv", encoding="utf-8") as file:
        return [
            (
                int(row["id"]),
                None if row["value"] == "NA" else float(row["value"]),
                None if row["group"] == "NA" else row["group"],
            )
            for row in csv.DictReader(file)
        ]


@pytest.mark.parametrize("language", ["python", "r"])
def test_scripts_match_the_tools(language, web, tmp_path):
    ids = [OHIO_STATE, DAWN, BIBLE, HARVARD]
    rows = run("scorecard_get_colleges", {"ids": ids}, language, web, tmp_path)
    assert rows == [
        (c.id, f.value, f.group) for c in get(*ids).colleges for f in c.figures
    ]
    asked = {"state": "OH", "measure": "graduation_rate", "order": "lowest"}
    rows = run("scorecard_compare_state", asked, language, web, tmp_path)
    ours = compare("OH", "graduation_rate", order="lowest").colleges
    assert [row[:2] for row in rows] == [(r.id, r.value) for r in ours]
