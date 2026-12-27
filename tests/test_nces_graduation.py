"""Offline tests of high school graduation rates, with rows of the real table."""

import asyncio
import csv
import os
import shutil
import subprocess
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

import pytest
from graduation_file import LIST, TABLE, workbook

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import Download
from unitedstats.nces import graduation, graduation_table, tools
from unitedstats.nces.graduation_table import CURRENT, DIGEST, NATION, file_url
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

READ = datetime(2026, 12, 25, tzinfo=UTC)
FILE = workbook()


@pytest.fixture(autouse=True)
def served(monkeypatch):
    cache.clear()
    content = {CURRENT: LIST, file_url(2023): FILE}

    async def get(url):
        return Download(content[url], READ)

    monkeypatch.setattr(graduation_table, "get_page", get)
    monkeypatch.setattr(graduation_table, "get_file", get)
    return content


def rates(*places, **arguments):
    return asyncio.run(
        tools.nces_get_graduation_rates(places=list(places) or None, **arguments)
    )


def states(**arguments):
    return asyncio.run(tools.nces_compare_graduation_rates(**arguments))


def row_of(rows, **wanted):
    [found] = [r for r in rows if all(getattr(r, k) == v for k, v in wanted.items())]
    return found


def test_the_nation_every_school_year():
    result = rates()
    assert [r.school_year for r in result.rows][:2] == ["2021-22", "2020-21"]
    assert len(result.rows) == 11
    # nces.ed.gov/fastfacts/display.asp?id=805: 87 percent in 2021-22, 80 in 2011-12.
    assert [result.rows[i].published_as for i in (0, -1)] == [87, 80]
    assert result.rows[0].value == 86.6
    # The heading of this year stands on another line than the others.
    assert row_of(result.rows, school_year="2018-19").value == 85.8
    assert result.newest_school_year == "2021-22"
    assert "Digest of Education Statistics 2023, table 219.46" in result.citation
    assert "d23/tables/dt23_219.46.asp" in result.citation
    assert "public domain" in result.provenance.licence.lower()


def test_footnotes_stay_with_their_figures():
    rows = rates().rows
    assert rows[0].note == "Includes imputed data for New Mexico and Oklahoma."
    assert "Illinois and Texas" in row_of(rows, school_year="2019-20").note
    assert row_of(rows, school_year="2016-17").note is None
    [zero] = [
        r
        for r in rates(by_group=True, start="2021-22").rows
        if r.group == "american_indian_alaska_native"
    ]
    assert (zero.value, "count of zero" in zero.note) == (73.9, True)
    assert any("Alabama: Use data with caution" in w for w in rates("AL").warnings)
    assert not any("Alabama" in w for w in rates("TX").warnings)
    learners = row_of(states(group="english_learners").others, place="Puerto Rico")
    assert "Spanish is the language of instruction" in learners.note


def test_a_figure_that_is_missing_is_not_a_number():
    texas = row_of(rates("Texas").rows, school_year="2019-20")
    assert (texas.value, texas.published_as, texas.bound) == (None, None, None)
    assert texas.note == "Not available."
    illinois = row_of(rates("Illinois").rows, school_year="2020-21")
    assert (illinois.value, illinois.note) == (None, "Reporting standards not met.")


def test_a_hidden_figure_comes_in_words():
    result = rates("Alabama", by_group=True)
    hidden = row_of(result.rows, group="pacific_islander", school_year="2020-21")
    assert (hidden.value, hidden.published_as) == (None, None)
    assert hidden.bound == "at least 90 percent"
    assert any("never" in w or "do not rank" in w for w in result.warnings)


def test_groups_have_two_years():
    result = rates("Texas", by_group=True)
    found = {r.school_year for r in result.rows if r.group == "black"}
    assert found == {"2020-21", "2021-22"}
    assert row_of(result.rows, group="asian", school_year="2021-22").value == 96.8
    early = rates("Texas", by_group=True, end="2012-13")
    assert {r.group for r in early.rows} == {"all_students"}
    assert any("2020-21 and 2021-22 only" in w for w in early.warnings)


def test_the_warnings_follow_the_years():
    def about(text, result):
        return any(text in warning for warning in result.warnings)

    whole = rates()
    assert about("within 4 years", whole)
    assert about("dropout rate", whole)
    assert about("alternate diplomas", whole)
    assert about("pandemic", whole)
    assert not about("own requirements", whole)
    recent = rates("Ohio", start="2021-22")
    assert not about("alternate diplomas", recent)
    assert not about("pandemic", recent)
    assert about("own requirements", recent)


@pytest.mark.parametrize("place", ["Maine", "Hawaii"])
def test_two_years_with_the_same_figures_are_pointed_out(place):
    assert "the same figures for 2020-21 and 2021-22" in rates(place).warnings[0]
    assert not any("the same figures" in w for w in rates("Texas").warnings)


def test_states_in_order():
    result = states()
    assert result.school_year == "2021-22"
    assert (result.rows[0].place, result.rows[0].value) == ("West Virginia", 91.2)
    values = [r.value for r in result.rows]
    assert values == sorted(values, reverse=True)
    assert [r.place for r in result.without_figure] == ["New Mexico", "Oklahoma"]
    assert len(result.rows) + len(result.without_figure) == 51
    assert [r.place for r in result.others] == [
        "Bureau of Indian Education",
        "Puerto Rico",
    ]
    assert result.nation.value == 86.6


def test_hidden_figures_are_not_ranked():
    result = states(group="asian")
    west_virginia = row_of(result.without_figure, place="West Virginia")
    assert west_virginia.bound == "at least 95 percent"
    assert all(r.value is not None for r in result.rows)


@pytest.mark.parametrize(
    "call, error, words",
    [
        (lambda: rates("Houston"), InvalidInput, "districts"),
        (lambda: rates(*["TX", "CA", "NY", "FL", "OH", "AL"]), InvalidInput, "up to 5"),
        (lambda: rates(start="2022"), InvalidInput, "class of 2022"),
        (lambda: rates(start="2020-22"), InvalidInput, "not a school year"),
        (lambda: rates(start="2021-22", end="2019-20"), InvalidInput, "after"),
        (lambda: rates(start="2022-23"), NotFound, "2011-12 to 2021-22"),
        (lambda: states(school_year="2030-31"), NotFound, "It has"),
        (
            lambda: states(group="black", school_year="2018-19"),
            NotFound,
            "2020-21, 2021-22",
        ),
    ],
)
def test_wrong_arguments_say_what_to_change(call, error, words):
    with pytest.raises(error, match=words):
        call()


def test_places_and_years_may_be_written_in_other_ways():
    result = rates("tx", "US", "BIE", "pr", start="2021-2022", end="2021\N{EN DASH}22")
    assert [r.place for r in result.rows] == [
        "Texas",
        NATION,
        "Bureau of Indian Education",
        "Puerto Rico",
    ]


def test_a_new_edition_is_found_by_itself(served):
    served[CURRENT] = LIST.replace(b"d23/tables/dt23_219.46", b"d25/tables/dt25_219.46")
    # The same table with later years in place of its last two.
    later = TABLE.replace("2021-~22", "2023-~24").replace("2020-~21", "2022-~23")
    later = later.replace(r"\1\ 2021-22", r"\1\ 2023-24")
    later = later.replace(r"\1\ 2020-21", r"\1\ 2022-23")
    served[file_url(2025)] = workbook(later)
    result = rates(by_group=True)
    assert result.newest_school_year == "2023-24"
    assert {r.school_year for r in result.rows if r.group == "black"} == {
        "2022-23",
        "2023-24",
    }
    assert result.provenance.url == f"{DIGEST}d25/tables/xls/tabn219.46.xlsx"
    assert "Statistics 2025" in result.citation


@pytest.mark.parametrize(
    "old, new",
    [
        ("adjusted cohort graduation rate", "averaged freshman graduation rate"),
        ("|Black|", "|Another group|"),
        ("\nTexas |", "\nTejas |"),
        ("|96.7|", "|(X)|"),
    ],
)
def test_another_layout_is_an_error(old, new, served):
    assert old in TABLE
    served[file_url(2023)] = workbook(TABLE.replace(old, new))
    with pytest.raises(UpstreamError, match="expected layout"):
        rates()


def test_the_list_without_the_table_is_an_error(served):
    served[CURRENT] = b"<html></html>"
    with pytest.raises(UpstreamError, match="no longer lists"):
        rates()


def check(question, *figures):
    return asyncio.run(
        check_answer(
            question,
            [
                CitedFigure(
                    source="nces",
                    series_id=f"graduation/{series}",
                    period=period,
                    value=value,
                    unit="percent",
                )
                for series, period, value in figures
            ],
        )
    )


def test_answers_are_checked():
    result = check(
        "What was the graduation rate in Texas in 2021-22?",
        ("all_students/Texas", "2021-2022", "90"),
        ("all_students/TX", "2021-2022", "89.7"),
        ("black/Texas", "2021-2022", "88"),
    )
    assert result.confirmed == [0, 1]
    assert [p.check for p in result.problems] == ["value"]


def test_a_school_year_in_the_question_is_understood():
    figure = ("all_students/Texas", "2020-2021", "90")
    asked = check("What was the graduation rate in Texas in 2020-21?", figure)
    assert asked.confirmed == [0]
    newest = check("What is the graduation rate in Texas?", figure)
    assert [p.check for p in newest.problems] == ["newer_period"]


def test_a_bound_given_as_a_figure_is_caught():
    result = check(
        "Graduation of Pacific Islanders in Alabama in 2020-21?",
        ("pacific_islander/Alabama", "2020-2021", "90"),
        ("all_students/Texas", "2019-2020", "90"),
    )
    assert [p.check for p in result.problems] == ["not_published", "not_published"]
    assert "at least 90 percent" in str(result.problems[0])
    unknown = check("Rate?", ("everyone/Texas", "2021-2022", "90"))
    assert not unknown.confirmed


def steps(question):
    return [
        (step.tool, step.arguments)
        for topic in plan_query(question).topics
        for step in topic.steps
    ]


GET, COMPARE = "nces_get_graduation_rates", "nces_compare_graduation_rates"


@pytest.mark.parametrize(
    "question, tool, expected",
    [
        ("What is the high school graduation rate?", GET, {}),
        (
            "What was the graduation rate in Texas in 2020-21?",
            GET,
            {"places": ["Texas"], "start": "2020-21", "end": "2020-21"},
        ),
        (
            "What share of the class of 2022 graduated on time in Ohio?",
            GET,
            {"places": ["Ohio"], "start": "2021-22", "end": "2021-22"},
        ),
        (
            "Has the high school graduation rate risen since 2015?",
            GET,
            {"start": "2014-15"},
        ),
        (
            "Is the graduation rate in Alabama above the national average?",
            GET,
            {"places": ["Alabama", "United States"]},
        ),
        (
            "What is the graduation rate of Black students in Georgia?",
            GET,
            {"places": ["Georgia"], "by_group": True},
        ),
        ("Which state has the highest graduation rate?", COMPARE, {}),
        (
            "Which states had the lowest graduation rates in 2019?",
            COMPARE,
            {"school_year": "2018-19"},
        ),
        (
            "High school graduation rate of English learners by state",
            COMPARE,
            {"group": "english_learners"},
        ),
        ("What percent of students finish high school?", GET, {}),
    ],
)
def test_plans(question, tool, expected):
    assert steps(question) == [(tool, expected)]


def test_years_the_table_lacks_are_said():
    plan = plan_query("What was the high school graduation rate in 2024?")
    assert plan.topics[0].steps[0].arguments == {}
    assert "known to this plan is 2022" in " ".join(plan.guidance)


@pytest.mark.parametrize(
    "question",
    [
        "What is the college graduation rate?",
        "What are the graduation rates of public universities?",
        "What is the high school dropout rate?",
        "How many students drop out of high school?",
    ],
)
def test_other_measures_are_not_covered(question):
    plan = plan_query(question)
    # Of colleges, there are only the rates of each one.
    assert all(tool.startswith("scorecard_") for tool, _ in steps(question))
    assert "Dropout rates" in " ".join(gap.label for gap in plan.not_covered)


def test_a_question_about_both_gets_the_part_there_is():
    plan = plan_query("What are the high school and college graduation rates?")
    assert "High school graduation rates" in [topic.label for topic in plan.topics]
    assert plan.not_covered


@pytest.fixture(scope="module")
def server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            self.send_response(200)
            self.end_headers()
            self.wfile.write(LIST if path.endswith(".asp") else FILE)

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}/"
    http.shutdown()


SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE, fileEncoding = "UTF-8")\n',
}


def script_rows(tool, arguments, language, url, folder):
    rscript = shutil.which("Rscript")
    if language == "r" and not rscript:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    code = reproduce_code(tool, arguments, language).scripts[0].code
    path = folder / "script"
    path.write_text(code.replace(DIGEST, url) + SAVE[language], encoding="utf-8")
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
        errors="replace",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert list((folder / "data/raw").iterdir())
    with open(folder / "out.csv", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def as_text(value):
    return None if value in ("NA", None) else float(value)


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "tool, arguments",
    [
        (GET, {}),
        (GET, {"places": ["AL", "Texas", "PR"], "by_group": True, "start": "2018-19"}),
        (COMPARE, {}),
        (COMPARE, {"group": "pacific_islander", "school_year": "2020-21"}),
    ],
)
def test_scripts_match_the_tools(tool, arguments, language, server, tmp_path):
    result = asyncio.run(getattr(tools, tool)(**arguments))
    ours = list(result.rows)
    if tool == COMPARE:
        ours += [result.nation, *result.without_figure, *result.others]
    rows = script_rows(tool, arguments, language, server, tmp_path)
    assert {
        (r["place"], r["group"], r["school_year"]): (
            as_text(r["value"]),
            as_text(r["published_as"]),
        )
        for r in rows
    } == {(r.place, r.group, r.school_year): (r.value, r.published_as) for r in ours}
    assert len(rows) == len(ours)
    # What stands in place of a figure is kept as the table has it.
    hidden = {r.bound for r in ours if r.bound}
    assert {f"at least {r['cell'][2:]} percent" for r in rows if ">=" in r["cell"]} == (
        hidden
    )


def test_scripts_check_their_arguments():
    for tool, arguments in (
        (GET, {"places": ["Houston"]}),
        (GET, {"start": "2022"}),
        (COMPARE, {"school_year": "2021"}),
        (COMPARE, {"group": "everyone"}),
    ):
        with pytest.raises((InvalidInput, ValueError)):
            reproduce_code(tool, arguments)


def test_definition_reaches_the_script():
    result = reproduce_code(GET, {}, "r")
    assert graduation.DEFINITION in result.notes
