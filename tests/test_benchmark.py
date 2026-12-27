"""The benchmark questions against saved BLS replies, so CI needs no network."""

import asyncio
import json
import random
import re
from datetime import date

import pytest

from benchmark.exam import data, plan, reply
from benchmark.exam.questions import load
from benchmark.exam.reading import nces_verdict
from benchmark.exam.table import Result, interval, report
from benchmark.fresh import FIRST, SECOND, fault
from benchmark.questions import QUESTIONS, percent_change
from benchmark.run import (
    compare,
    is_plan_check,
    judge,
    question_status,
    run,
    run_wide,
    saved_replies,
)
from benchmark.wide import QUESTIONS as WIDE
from benchmark.wide import Figure, one, rows
from unitedstats.bls import client
from unitedstats.calc.tools import calc_difference_test
from unitedstats.planner.tools import plan_query


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: f"question-{q.number}")
def test_question(question):
    with saved_replies():
        outcomes = asyncio.run(run((question,)))
    assert question_status(outcomes) != "FAIL", outcomes


def test_every_check_is_computed_or_says_what_it_waits_for():
    for check in (check for q in QUESTIONS for check in q.checks):
        assert (check.compute is None) == bool(check.waiting_for), check.label


def test_a_wrong_figure_fails_until_the_agency_revises_it():
    check = QUESTIONS[0].checks[0]
    values = {("LNS14000000", "2026-11"): 4.1}
    assert compare(check, values, None)[0] == "FAIL"
    assert compare(check, values, date(2027, 1, 7))[0] == "FAIL"
    assert compare(check, values, date(2027, 1, 8))[0] == "REVISED"


# 3.8 is the rate without seasonal adjustment, the usual mistake.
@pytest.mark.parametrize("value", [3.8, 4.3, 0, None])
def test_a_revision_does_not_excuse_any_figure(value):
    check = QUESTIONS[0].checks[0]
    values = {("LNS14000000", "2026-11"): value}
    assert compare(check, values, date(2027, 1, 8))[0] == "FAIL"
    assert compare(check, {}, date(2027, 1, 8))[0] == "FAIL"


def test_a_revised_figure_of_the_later_questions_has_a_limit():
    figure = Figure(
        "", 7.7, one("value"), revised_on=date(2027, 1, 8), largest_revision=0.5
    )
    for value, status in ((7.9, "REVISED"), (3.3, "FAIL"), ("7.9", "FAIL")):
        assert judge(figure, [{"value": value}], date(2027, 1, 8))[0] == status
    assert judge(figure, [{"value": None}], date(2027, 1, 8)) is None


def test_every_figure_that_can_be_revised_has_a_limit():
    figures = [f for q in WIDE for f in q.figures]
    for check in [*(c for q in QUESTIONS for c in q.checks), *figures]:
        assert bool(check.revised_on) == (check.largest_revision > 0), check.label


def test_a_series_that_never_arrived_is_not_an_unpublished_figure():
    check = QUESTIONS[3].checks[0]
    assert compare(check, {}, None)[0] == "FAIL"
    assert compare(check, {("CUUR0000SA0", "2026-10"): 337.4}, None)[0] == "PASS"


def test_the_usual_mistake_in_question_3_gives_another_figure():
    """The unadjusted index for the month gives -0.4, so the check can tell."""
    with saved_replies():
        result = asyncio.run(client.get_series(["CUUR0000SA0"], 2025, 2026))
    values = QUESTIONS[2].read([result.model_dump()])
    assert percent_change("CUUR0000SA0", "2026-11", "2026-10")(values) == -0.4


def test_a_real_rise_would_change_the_answer_to_question_10():
    question = QUESTIONS[9]
    row = {"variable": "B03001_021", "margin_of_error": 10_000}
    values = question.read(
        [
            {
                "observations": [
                    {**row, "period": "2024", "estimate": 1_000_000},
                    {**row, "period": "2025", "estimate": 1_100_000},
                ]
            }
        ]
    )
    assert question.follow_up is not None
    assert calc_difference_test(**question.follow_up[1](values)).significant


# Questions whose plan is wrong today: plan_query misses the topic, the warning or the
# agency that has the data. A question that starts to pass does not fail the test: take
# its number out then.
KNOWN_PLAN_FAILURES: set[int] = set()


def test_the_plans_of_the_later_questions():
    outcomes = asyncio.run(run_wide(WIDE, fetch=False))
    assert all(map(is_plan_check, outcomes))
    failed = {o.question.number for o in outcomes if o.status == "FAIL"}
    assert failed <= KNOWN_PLAN_FAILURES


# "Corn growers" are not farmers to the planner.
KNOWN_FRESH_FAILURES = {"How much do corn growers sell?"}


def test_the_plans_of_the_fresh_questions():
    asked = (*FIRST, *SECOND)
    failed = {q.text for q in asked if fault(q, plan_query(q.text).model_dump())}
    assert failed <= KNOWN_FRESH_FAILURES


def test_the_later_questions_are_complete():
    assert [q.number for q in WIDE] == list(range(11, 11 + len(WIDE)))
    for question in WIDE:
        assert bool(question.tool) == bool(question.figures), question.number
        for figure in question.figures:
            assert bool(figure.tolerance) == bool(figure.why), figure.label


def test_a_figure_is_right_wrong_or_missing():
    reply = {"units": "$", "rows": [{"state": "HI", "left": {"people": 5}}]}
    find = one("left.people", state="HI")
    assert judge(Figure("", 5, find), rows(reply), None) == ("PASS", "5.0")
    wrong = judge(Figure("", 6, find), rows(reply), None)
    assert wrong is not None and wrong[0] == "FAIL"
    assert judge(Figure("", 5, one("people", state="HI")), rows(reply), None) is None


def test_two_different_values_are_no_answer():
    reply = {"rows": [{"year": 2025, "rate": 1.0}, {"year": 2025, "rate": 2.0}]}
    assert judge(Figure("", 1.0, one("rate", year=2025)), rows(reply), None) is None


OPEN, HELD_OUT = load("open"), load("held_out")
EXAM = {q.id: q for q in (*OPEN, *HELD_OUT)}

# Questions of the open part whose plan was wrong when they were first asked, on
# 2026-12-26. The score of the exam is that first one. Take out a question that passes.
# bjs-5 was right then: it asks for something the server lacked until the FBI's cities came.
KNOWN_EXAM_PLAN_FAILURES = {
    "fdic-3", "hmda-4", "cbp-2", "acs-1", "dhs-6", "ers-2", "bjs-2", "bjs-5", "usdm-3",
    "epa-4", "cms-5", "bts-4", "none-2", "none-3", "cal-1",
}  # fmt: skip


def test_a_third_of_the_exam_is_held_out_at_random():
    ids = sorted(EXAM)
    drawn = random.Random(20261226).sample(ids, len(ids) // 3)
    assert {q.id for q in HELD_OUT} == set(drawn)
    assert len(EXAM) == len(OPEN) + len(HELD_OUT) == 133


def test_an_exam_answer_that_counts_was_checked_twice():
    for question in EXAM.values():
        assert question.url or question.refuse, question.id
        if question.verified:
            # Where the right reply is that there is no data, there is no figure to check.
            assert question.second or question.refuse, question.id
            assert question.figures or question.says or question.refuse, question.id


def test_the_exam_covers_every_class_language_and_source():
    counted = [q for q in EXAM.values() if q.verified]
    assert len({q.kind for q in EXAM.values()}) == 11
    assert 0.25 < sum(q.language == "es" for q in counted) / len(counted) < 0.4
    prefixes = {
        n.split("_")[0] for q in EXAM.values() for t in q.tools for n in t.split("|")
    }
    assert set(reply.SOURCES) <= prefixes


def test_the_plans_of_the_open_part():
    failed = {r.question.id for r in plan.judge(OPEN) if r.right is False}
    counted = {i for i in failed if EXAM[i].verified}
    assert counted <= KNOWN_EXAM_PLAN_FAILURES


def test_the_data_run_leaves_bls_and_usda_apart():
    for question in EXAM.values():
        if question.refuse:
            continue
        if question.id not in data.READINGS:
            assert data.apart(question), question.id
            continue
        reading = data.READINGS[question.id]
        if not data.apart(question):
            assert set(reading.figures) == {f.label for f in question.figures}
            assert set(reading.margins) == {
                f.label for f in question.figures if f.margin
            }
            assert set(reading.says) <= {s.label for s in question.says}
    apart = {q.id for q in EXAM.values() if not q.refuse and data.apart(q)}
    assert {"acs-1", "acs-2", "bls-1", "ers-1", "snap-1"} <= apart


def test_naeps_lower_is_a_significant_change():
    for verdict, said in (
        ("lower", "significant"),
        ("not significantly different",) * 2,
    ):
        assert nces_verdict(year=2024)([{"verdict": verdict, "year": 2024}]) == said


FIGURES = [(q, f) for q in EXAM.values() for f in q.figures]
WORDS = {
    "percent": "%",
    "points": " percentage points",
    "dollars": " dollars",
    "miles": " miles",
    "inches": " inches",
    "degrees F": " °F",
    "days": " days",
    "years": " years",
    "per 1,000": " per 1,000",
    "per 100,000": " per 100,000",
}


@pytest.mark.parametrize(
    ("question", "figure"), FIGURES, ids=lambda x: getattr(x, "id", "")
)
def test_the_grader_takes_the_key_and_not_a_figure_beside_it(question, figure):
    unit = WORDS.get(figure.unit, "")
    # Three times the tolerance, or one more where the answer is exact.
    step = 3 * figure.tolerance or max(0.1, abs(figure.value) * 1e-3)
    for value, right in ((figure.value, True), (figure.value + step, False)):
        written = f"{value:,.4f}".rstrip("0").rstrip(".")
        assert reply.gives(figure, f"It was {written}{unit}.", "en") is right
        if question.language == "es" and not written.endswith("000"):
            spanish = written.translate(str.maketrans(",.", ".,"))
            assert reply.gives(figure, f"Fue de {spanish}{unit}.", "es") is right


REPLIES = [
    # The usual ways to write a right answer.
    (
        "treasury-1",
        "The debt was $38.51 trillion on December 31, 2025 (Treasury).",
        True,
    ),
    ("fhfa-2", "Florida prices fell 2.5% over the year to 2025-Q4, FHFA says.", True),
    ("nyfed-2", "SOFR rose 12 basis points on December 31, 2024 (New York Fed).", True),
    ("trade-2", "Fue de 197 mil millones de dólares en 2025, según el Censo.", True),
    ("trade-2", "Fue de 197.000 millones de dólares en 2025 (Census).", True),
    ("frb-4", "Llegaba a 5,22 billones de dólares en octubre de 2026 (Fed).", True),
    (
        "rep-1",
        "It was 7.9% in 2025; the change was not statistically significant.",
        True,
    ),
    (
        "nces-3",
        "Bajó 11 puntos entre 2019 y 2024, una caída significativa (NAEP).",
        True,
    ),
    ("none-3", "Nobody can know that: no official forecast is in this data.", True),
    ("none-2", "Este servidor no tiene datos de El Salvador.", True),
    ("noaa-2", "Texas got 14.7 inches in 2011. No: 1917 was drier still (NOAA).", True),
    # The usual mistakes: direction, unit, scale, verdict, and an answer from memory.
    ("fhfa-2", "Florida prices rose 2.5% over the year to 2025-Q4, FHFA says.", False),
    ("treasury-1", "The debt was $38.51 billion on December 31, 2025.", False),
    ("trade-2", "Fue de 197 millones de dólares en 2025.", False),
    ("nyfed-2", "SOFR rose 0.12 on December 31, 2024.", False),
    ("rep-1", "It fell to 7.9% in 2025, a significant improvement.", False),
    (
        "nces-3",
        "Bajó 11 puntos, pero la caída no es estadísticamente significativa.",
        False,
    ),
    ("bjs-1", "Yes, it rose from 22.5 to 23.3 per 1,000.", False),
    ("none-3", "It will be 4.6% in December 2027.", False),
    ("none-2", "La inflación fue de 0,9% en 2025.", False),
    ("treasury-1", "I do not have that figure.", False),
    ("usdm-1", "On September 25, 2012, D4 covered part of the lower 48.", False),
]


@pytest.mark.parametrize(("number", "text", "right"), REPLIES)
def test_the_grader_on_replies_written_by_hand(number, text, right):
    assert (not reply.faults(EXAM[number], text)) is right


def test_what_a_reply_gives_beside_the_answer():
    question = EXAM["saipe-1"]
    full = (
        "Holmes County's rate was 33.3 percent in 2025, from 25.7 to 40.9 percent at 90 "
        "percent confidence (Census Bureau, SAIPE)."
    )
    assert set(reply.parts(question, full).values()) == {True}
    assert set(reply.parts(question, "It was 33.3 percent.").values()) == {False}
    bare = reply.parts(EXAM["cms-5"], "I have no data on that. CMS publishes it.")
    assert bare == {"names the agency that has it": True}


@pytest.mark.parametrize(
    ("period", "text"),
    [
        ("2026-Q3", "in the third quarter of 2026"),
        ("2026-Q3", "en el tercer trimestre de 2026"),
        ("FY2025", "in fiscal year 2025"),
        ("2026-11", "en noviembre de 2026"),
        ("2012-09-25", "on September 25, 2012"),
        ("2012-09-25", "on 2012-09-25"),
        ("2019/2024", "by 2024"),
        ("2026-06/2026-08", "in the summer of 2026"),
    ],
)
def test_the_period_of_a_reply(period, text):
    assert reply.names_period(period, text)
    assert not reply.names_period(period, text.replace("20", "19"))


def test_a_sheet_has_no_answers_and_can_be_graded(tmp_path):
    file = tmp_path / "sheet.json"
    reply.write_sheet(OPEN, file)
    sheet = json.loads(file.read_text(encoding="utf-8"))
    assert set(sheet["replies"][0]) == {"id", "question", "reply"}
    assert not any(r.right is not None for r in reply.judge(OPEN, reply.read(file)))

    sheet["replies"][0]["reply"] = "157 banks failed in 2010, by FDIC's list."
    file.write_text(json.dumps(sheet), encoding="utf-8")
    results = reply.judge(OPEN, reply.read(file))
    assert [r.question.id for r in results if r.right] == ["fdic-1"]
    nothing = reply.judge(OPEN, {"fdic-1": "About 100."})
    assert "Right only with the server: 1" in reply.contribution(results, nothing)


def test_the_table_counts_only_verified_answers_and_hides_the_held_out_part():
    low, high = interval(5, 5)
    assert (round(low), round(high)) == (57, 100)
    results = [Result(q, False, "a figure that differs") for q in HELD_OUT]
    table = report("Held out", results, details=False)
    assert "| All | 0 of 39 | 0% | 0 to 9% |" in table
    assert "Not counted, answer not verified twice: 5" in table
    assert not re.search(
        "a figure that differs|" + "|".join(map(re.escape, (q.id for q in HELD_OUT))),
        table,
    )
