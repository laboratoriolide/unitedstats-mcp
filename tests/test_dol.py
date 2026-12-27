"""Offline tests of the weekly claims.

dol_release.txt has the text that pypdf gives for pages 1, 4, 5, 6 and 7 of the news
release of 2026-12-23, without blank lines. dol_reports.csv has rows of ar539.csv as
published on 2026-12-25.
"""

import asyncio
import csv
import os
import shutil
import subprocess
import sys
import threading
from datetime import UTC, date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache, http
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.dol import release, reports
from unitedstats.dol.constants import RELEASE, REPORTS
from unitedstats.dol.tools import dol_get_weekly_claims
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

TOOL = "dol_get_weekly_claims"
READ = datetime(2026, 12, 25, 21, tzinfo=UTC)
HERE = Path(__file__).parent
TEXT = (HERE / "dol_release.txt").read_text(encoding="utf-8")
ROWS = (HERE / "dol_reports.csv").read_bytes()
FEW = ["California", "Mississippi", "Texas", "Virgin Islands"]


def parse(text=TEXT):
    return release.parse(text.split("\f"), READ)


@pytest.fixture(autouse=True)
def served(monkeypatch):
    cache.clear()
    asked = []

    async def get_file(url):
        asked.append(url)
        return http.Download({RELEASE: b"PDF", REPORTS: ROWS}[url], READ)

    monkeypatch.setattr(release, "get_file", get_file)
    monkeypatch.setattr(reports, "get_file", get_file)
    monkeypatch.setattr(release, "read", lambda content, at: parse())
    yield asked
    cache.clear()


def get(*args, **kwargs):
    return asyncio.run(dol_get_weekly_claims(*args, **kwargs))


def says(result, text):
    return any(text in warning for warning in result.warnings)


def cells(result):
    return [
        (r.state, r.week_ending, r.initial_claims, r.insured_unemployment)
        for r in result.states
    ]


# The nation


def test_the_nation_as_the_news_gives_it():
    result = get()
    newest, before = result.nation[:2]
    assert len(result.nation) == 13 and result.states == []
    assert (result.release_date, result.newest_week) == ("2026-12-23", "2026-12-19")
    assert newest.model_dump() == {
        "week_ending": "2026-12-19",
        "initial_claims": 181_000,
        "initial_claims_4_week_average": 184_500,
        "insured_unemployment": None,
        "insured_unemployment_4_week_average": None,
        "insured_unemployment_rate": None,
        "advance": ["initial_claims", "initial_claims_4_week_average"],
    }
    assert (before.insured_unemployment, before.insured_unemployment_rate) == (
        1_652_000,
        1.1,
    )
    assert "insured_unemployment" in before.advance
    assert result.nation[2].advance == []
    assert "news release of 2026-12-23" in result.warnings[0]
    assert "advance" in result.warnings[0]
    assert says(result, "current release only")
    assert "news release of 2026-12-23, weeks ending" in result.citation
    assert "not affiliated" in result.provenance[0].notice


def test_unadjusted_national_figures_are_apart():
    result = get()
    found = {
        week.week_ending: tuple(week.model_dump().values())[1:]
        for week in result.nation_unadjusted
    }
    assert found == {
        "2026-12-19": (218_957, None, None),
        "2026-12-12": (208_440, 1_716_019, 1.1),
        "2026-12-05": (266_674, 1_645_661, 1.1),
        "2026-11-28": (None, 1_750_977, 1.1),
        "2025-12-20": (264_566, None, None),
        "2025-12-13": (None, 1_984_259, 1.3),
    }
    assert says(result, "Never mix the two")


def test_there_are_no_older_national_weeks():
    with pytest.raises(NotFound, match="2025-12-13 to 2026-12-19.*no older national"):
        get(start="2020-03", end="2020-04")
    result = get(start="2020")
    assert len(result.nation) == 54
    assert "start on 2025-12-13" in result.warnings[0]


def test_a_day_stands_for_its_week():
    # A Wednesday: its week ends on Saturday the 5th.
    result = get(start="2026-12-02", end="2026-12-02")
    assert [row.week_ending for row in result.nation] == ["2026-12-05"]


# The layout of the release


@pytest.mark.parametrize(
    "old, new, message",
    [
        # Page 6: a figure, a change, an average and a date.
        ("November 28, 2026 181 -10", "November 28, 2026 188 -10", "change to Nov"),
        ("195 14 192.25", "195 14 192.75", "average of December 5"),
        ("1,653 -59 1,710.75", "1,563 -59 1,710.75", "change to November 28"),
        ("November 21, 2026 191", "November 22, 2026 191", "weeks out of order"),
        ("December 12, 2026 181 -14", "December 12, 2026 -14", "unread week"),
        # Page 4.
        ("(SA) 181,000 181,000 0", "(SA) 182,000 181,000 +1,000", "differs"),
        ("(NSA) 218,957", "(NSA) 219,957", "change in Initial Claims"),
        ("ENDING December 19 December 12", "ENDING December 26 December 19", "WEEK"),
        # Page 1.
        ("claims was 181,000", "claims was 187,000", "the headline says 187,000"),
        ("was 1,652,000", "was 1,562,000", "the headline says 1,562,000"),
        ("the advance figure for", "the figure for", "no headline sentence"),
        ("Wednesday, December 23, 2026", "soon", "no release date"),
        ("Seasonally Adjusted US Weekly UI Claims", "Claims", "0 pages"),
    ],
)
def test_another_layout_or_number_is_an_error(old, new, message):
    assert old in TEXT
    with pytest.raises(UpstreamError, match=message) as error:
        parse(TEXT.replace(old, new))
    assert "no figure was taken" in str(error.value)


@pytest.mark.parametrize(
    "old, new",
    [
        ("7,937 7,639 298", "7,973 7,639 298"),
        # The change fits, and the total does not.
        ("7,937 7,639 298", "7,947 7,639 308"),
        ("Texas  7,639 -8,068", "Texas  7,693 -8,068"),
        ("Week Ended December 19 Insured", "Week Ended December 12 Insured"),
        ("Wyoming", ""),
    ],
)
def test_a_wrong_table_of_states_is_not_used(monkeypatch, old, new):
    flat = "\f".join(" ".join(page.split()) for page in TEXT.split("\f"))
    old = " ".join(old.split())
    assert old in flat
    broken = parse(flat.replace(old, " ".join(new.split())))
    assert broken.states is None and broken.newest == date(2026, 12, 19)
    monkeypatch.setattr(release, "read", lambda content, at: broken)
    result = get(["CA"])
    assert "could not be read safely" in result.warnings[0]
    # The state's own report: 42,742 claims and 88 of workshare.
    assert cells(result)[0][:3] == ("California", "2026-12-19", 42_830)
    assert result.states[0].advance == []


def test_a_file_that_is_no_pdf_is_an_error(monkeypatch):
    monkeypatch.undo()
    with pytest.raises(UpstreamError, match="cannot be read as a PDF"):
        release.read(b"<html>Sorry</html>", READ)


@pytest.mark.parametrize(
    "old, new",
    [
        (b'"rptdate"', b'"date"'),
        (b"2026-12-12,42742", b"2026-12-19,42742"),
        (b'"CA","2026-12-19"', b'"ZZ","2026-12-19"'),
    ],
)
def test_another_layout_of_the_reports_is_an_error(old, new):
    assert old in ROWS
    with pytest.raises(UpstreamError, match="unexpected layout"):
        reports.parse(ROWS.replace(old, new))
    with pytest.raises(UpstreamError, match="has nothing for Alabama"):
        reports.parse(b"\n".join(ROWS.split(b"\n")[:1]))


# The states


def test_a_state_has_each_figure_in_its_own_week():
    result = get(["ca"], start="2026-11-28")
    # The release has 39,820 and 336,805 for the weeks before the advance ones.
    assert cells(result) == [
        ("California", "2026-12-19", 43_157, None),
        ("California", "2026-12-12", 39_820, 367_656),
        ("California", "2026-12-05", 50_590, 336_805),
        ("California", "2026-11-28", 34_759, 379_881),
    ]
    rates = [row.insured_unemployment_rate for row in result.states]
    assert rates == [None, None, 1.87, 2.11]
    assert [row.advance for row in result.states] == [
        ["initial_claims"],
        ["insured_unemployment"],
        [],
        [],
    ]
    assert result.nation == result.nation_unadjusted == []
    assert says(result, "not seasonally adjusted: DOL adjusts only the nation")
    assert says(result, "Do not add the states up")
    assert says(result, "calculated here")
    assert not says(result, "no report") and not says(result, "Mississippi")
    assert [p.url for p in result.provenance] == [REPORTS, RELEASE]


def test_a_report_that_did_not_arrive_is_not_zero():
    result = get(["Mississippi"], start="2026-11-28")
    assert cells(result) == [
        ("Mississippi", "2026-12-19", None, None),
        # The file has 0, and the release DOL's estimate.
        ("Mississippi", "2026-12-12", 1_179, None),
        ("Mississippi", "2026-12-05", 1_179, 5_978),
        ("Mississippi", "2026-11-28", 973, 5_978),
    ]
    estimated = [row.estimated for row in result.states]
    assert estimated == [[], ["initial_claims"], ["insured_unemployment"], []]
    assert says(result, "not zero claims, for Mississippi (2026-12-19)")
    assert says(result, "The release prints 0 for Mississippi")
    assert says(get(), "The release prints 0 for Mississippi")


def test_the_release_marks_estimates():
    rows = get(["Connecticut", "New Jersey"], start="2026-12-05").states
    marks = {(row.state, row.week_ending): row.estimated for row in rows}
    assert marks["Connecticut", "2026-12-19"] == ["initial_claims"]
    assert marks["Connecticut", "2026-12-12"] == [
        "initial_claims",
        "insured_unemployment",
    ]
    # Only the initial claims have the star: 10,403*.
    assert marks["New Jersey", "2026-12-12"] == ["initial_claims"]
    assert marks["New Jersey", "2026-12-05"] == []


def test_all_states_by_default_have_three_weeks():
    result = get(["all states"])
    assert len(result.states) == 159
    assert says(result, "mostly the largest")
    assert len(result.model_dump_json()) < 60_000


def test_old_weeks():
    result = get(["TX"], start="1986", end="1986")
    # The first report also has the insured unemployment of the week before.
    assert cells(result)[-1][:2] == ("Texas", "1986-02-15")
    assert not says(result, "advance")
    assert result.release_date == "2026-12-23"
    assert says(get(["TX"], start="2020-04", end="2020-04"), "programs of the pandemic")


def test_rankings():
    result = get(rank_by="initial_claims", top=3)
    # Page 5 of the release.
    assert [(r.state, r.initial_claims) for r in result.states] == [
        ("California", 43_157),
        ("Illinois", 14_844),
        ("Pennsylvania", 12_236),
    ]
    assert says(result, "in the week ending 2026-12-19 only")
    assert says(result, "The ranking leaves them out")
    # The newest week with rates. Page 3: New Jersey (2.2), Washington (2.2).
    result = get(rank_by="insured_unemployment_rate", top=4)
    assert [(r.state, r.insured_unemployment_rate) for r in result.states] == [
        ("Washington", 2.22),
        ("New Jersey", 2.2),
        ("Massachusetts", 1.98),
        ("California", 1.87),
    ]
    assert {r.week_ending for r in result.states} == {"2026-12-05"}
    result = get(FEW, end="2025-12-06", rank_by="insured_unemployment", lowest=True)
    assert result.states[0].state == "Virgin Islands"
    assert {r.week_ending for r in result.states} == {"2025-12-06"}


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"states": ["Cook County"]}, "has no counties"),
        ({"states": ["United States"]}, "leave `states` out"),
        ({"states": []}, "at least one state"),
        ({"rank_by": "initial_claims", "start": "2026"}, "for one week"),
        ({"top": 3}, "rank_by"),
        ({"states": ["TX"], "end": "1980"}, "start in the week of 1986"),
        ({"start": "last week"}, "is not a date"),
        ({"start": "2026-13"}, "is not a date"),
        ({"start": "2026", "end": "2025"}, "start is after end"),
    ],
)
def test_bad_requests_reach_no_agency(served, arguments, message):
    with pytest.raises(InvalidInput, match=message):
        get(**arguments)
    assert served == []


def test_too_many_rows_are_refused():
    with pytest.raises(InvalidInput, match="over 450 rows"):
        get(["all states"], start="1986")


def test_files_are_read_once(served):
    get(["TX"])
    get()
    assert sorted(served) == sorted([RELEASE, REPORTS])


# Other tools


def cited(series_id, period, value, unit="claims", **more):
    return CitedFigure(
        source="dol",
        series_id=series_id,
        period=period,
        value=value,
        unit=unit,
        **more,
    )


def test_check_answer_reads_the_claims():
    figures = [
        cited("initial_claims/United States", "2026-12-19", "181,000"),
        # Not adjusted for season, and cited as if it were.
        cited("initial_claims/United States", "2026-12-19", "218,957"),
        cited("initial_claims-nsa/United States", "2026-12-19", "218,957"),
        cited("insured_unemployment/United States", "2026-12-12", "1.652", "million"),
        cited("insured_unemployment_rate/California", "2026-12-05", "1.9", "percent"),
        cited("initial_claims/Mississippi", "2026-12-19", "0"),
        cited("initial_claims_4_week_average/US", "2026-12-19", "184,500"),
    ]
    result = asyncio.run(check_answer("What were jobless claims?", figures))
    assert result.confirmed == [0, 2, 3, 4, 6]
    assert {problem.figure for problem in result.problems} == {1, 5}


def test_check_answer_compares_with_the_same_week_a_year_before():
    """The week ending 2025-12-20, 364 days before, and not the one before it."""
    figure = cited(
        "initial_claims/United States",
        "2026-12-19",
        "-15.8",  # From 215,000 to 181,000.
        "percent",
        measure="percent_change_12_months",
    )
    result = asyncio.run(check_answer("Change in jobless claims?", [figure]))
    assert result.confirmed == [0]


@pytest.mark.parametrize(
    "question, arguments",
    [
        ("How many people filed for unemployment last week?", {}),
        ("¿Cuántas solicitudes iniciales del seguro de desempleo hubo?", {}),
        ("Continuing claims in October 2026", {"start": "2026-10", "end": "2026-10"}),
        ("Jobless claims in Texas", {"states": ["Texas"]}),
        ("Unemployment claims by state", {"states": ["all states"]}),
        (
            "Which state has the highest insured unemployment rate?",
            {"rank_by": "insured_unemployment_rate"},
        ),
        (
            "Which state had the fewest jobless claims in 2024?",
            {"rank_by": "initial_claims", "lowest": True, "end": "2024-12"},
        ),
    ],
)
def test_plans(question, arguments):
    plan = plan_query(question)
    assert plan.not_covered == []
    [topic] = plan.topics
    [step] = topic.steps
    assert (step.tool, step.arguments) == (TOOL, arguments)


def test_a_plan_says_there_are_no_old_national_weeks():
    plan = plan_query("Initial jobless claims in April 2020")
    assert any("so it has nothing for 2020" in text for text in plan.guidance)


def test_who_gets_the_insurance_is_still_a_gap():
    for question in (
        "Who gets unemployment benefits?",
        "How long does unemployment insurance last?",
        "Unemployment benefits by race",
    ):
        plan = plan_query(question)
        assert [g.label[:22] for g in plan.not_covered] == ["Unemployment insurance"]
        assert plan.topics == [], question


# Scripts


@pytest.fixture
def fake_server():
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers["User-Agent"])
            self.send_response(200)
            self.send_header("Content-Length", str(len(ROWS)))
            self.end_headers()
            self.wfile.write(ROWS)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", seen
    server.shutdown()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "arguments",
    [
        {"states": ["CA", "TX"], "start": "2025-12", "end": "2026-12-05"},
        {"states": FEW, "end": "2026-09-05"},
        {"states": FEW, "end": "2026-11-28", "rank_by": "insured_unemployment_rate"},
        {
            "states": FEW,
            "end": "2025-12-10",
            "rank_by": "initial_claims",
            "top": 2,
            "lowest": True,
        },
    ],
)
def test_scripts_give_the_rows_of_the_tool(fake_server, tmp_path, language, arguments):
    """In weeks whose figures are not from the release."""
    runner = sys.executable if language == "python" else shutil.which("Rscript")
    if not runner:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    address, seen = fake_server
    code = reproduce_code(TOOL, arguments, language).scripts[0].code
    save = {
        "python": '\ndata.write_csv("out.csv")\n',
        "r": '\nwrite.csv(data, "out.csv", row.names = FALSE, na = "")\n',
    }
    path = tmp_path / "script"
    path.write_text(code.replace(REPORTS, address) + save[language], encoding="utf-8")
    done = subprocess.run(
        [runner, str(path)],
        check=False,
        cwd=tmp_path,
        env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert seen == [http.USER_AGENT]
    with open(tmp_path / "out.csv", encoding="utf-8") as file:
        rows = [
            {
                k: v if k in ("state", "week_ending") else float(v or -1)
                for k, v in r.items()
            }
            for r in csv.DictReader(file)
        ]
    expected = [
        {k: -1 if getattr(row, k) is None else getattr(row, k) for k in rows[0]}
        for row in get(**arguments).states
        if row.initial_claims or row.insured_unemployment
    ]
    assert rows == expected


def test_what_has_no_script():
    with pytest.raises(InvalidInput, match="no script for the nation"):
        reproduce_code(TOOL, {})
    with pytest.raises(InvalidInput, match="not in DOL's file"):
        reproduce_code(TOOL, {"states": ['Texas"; import os']})


def test_states_do_not_need_the_release(monkeypatch):
    def broken(content, at):
        raise UpstreamError("the release has a new layout")

    monkeypatch.setattr(release, "read", broken)
    result = get(["Texas"])
    assert result.release_date is None
    assert cells(result)
    assert says(result, "The news release could not be read")
    with pytest.raises(UpstreamError):
        get()
