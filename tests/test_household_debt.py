"""Offline tests of the New York Fed's household debt report."""

import asyncio
import csv
import os
import shutil
import subprocess
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import household_debt_files
import pytest
from household_debt_files import FOLDER, PAGE_HTML, workbook

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.calc.adjust import NOT_A_TOTAL, price_months, scale
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import Download
from unitedstats.nyfed import debt
from unitedstats.nyfed.debt_constants import (
    BY_STATE,
    HOUSEHOLD,
    LINKS_PAGE,
    SITE,
    STATES,
)
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

FILE = f"{SITE}{FOLDER}/xls/HHD_C_Report_2026Q3"


@pytest.fixture(autouse=True)
def served(monkeypatch):
    cache.clear()
    content = {LINKS_PAGE: PAGE_HTML.encode(), FILE: workbook()}

    async def get(url):
        return Download(content[url], datetime(2026, 12, 25, tzinfo=UTC))

    monkeypatch.setattr(debt, "get_file", get)
    monkeypatch.setattr(debt, "get_page", get)
    yield content
    cache.clear()


def national(*arguments):
    return asyncio.run(debt.get_household_debt(*arguments))


def by_state(*arguments):
    return asyncio.run(debt.get_state_debt(*arguments))


def says(result, text):
    return any(text in warning for warning in result.warnings)


def test_newest_balances():
    result = national()
    assert result.units == "Trillions of U.S. dollars"
    assert [row.period for row in result.rows] == [
        "2026-Q3",
        "2026-Q2",
        "2026-Q1",
        "2025-Q4",
        "2025-Q3",
    ]
    assert result.rows[0].model_dump() == {
        "period": "2026-Q3",
        "total": 19.1047,
        "mortgage": 13.374,
        "home_equity_line": 0.481,
        "auto_loan": 1.734,
        "credit_card": 1.285,
        "student_loan": 1.6557,
        "other": 0.575,
    }
    assert says(result, "not adjusted for inflation")
    assert says(result, "G.19")
    assert says(result, "sample of credit reports")
    assert says(result, "Mortgages in 2026-Q2 are too low")


def test_the_source_the_terms_ask_for():
    result = national()
    assert result.citation.startswith("New York Fed Consumer Credit Panel / Equifax.")
    assert "2026-Q3" in result.citation and "© 2026" in result.citation
    assert "Consumer Credit Panel / Equifax" in result.provenance.notice
    assert "registered trademark" in result.provenance.notice
    assert result.provenance.url == FILE


def test_columns_are_found_by_name():
    # The sheets of delinquency have other names, in another order.
    row = national("new_seriously_delinquent").rows[0]
    assert (row.mortgage, row.auto_loan, row.credit_card) == (1.6, 3.02, 6.87)
    assert (row.student_loan, row.other, row.total) == (7.7156, 5.13, 2.64)
    assert national("new_delinquent").rows[0].total == 4.98


def test_any_stage_of_delinquency_is_added_up():
    result = national("delinquent")
    # The report says 5.0 percent.
    assert result.rows[0].total == 4.9643
    assert result.rows[0].mortgage is None
    assert "Added up by UnitedStats" in result.definition


def test_a_missing_figure_is_not_zero():
    result = national("new_seriously_delinquent", "2003", "2003")
    assert result.rows[0].student_loan is None
    assert says(result, "start in 2004")


def test_two_sheets_that_disagree():
    result = national("seriously_delinquent", "2026-Q2", "2026-Q3")
    assert result.rows[0].total == 3.433
    assert says(result, "2026-Q3 (3.43 here, 3.26 there)")
    assert not says(result, "2026-Q2 (")
    assert not says(national("seriously_delinquent", "2025-Q3", "2025-Q4"), "disagree")


@pytest.mark.parametrize(
    "measure, start, end, paused, flows",
    [
        ("seriously_delinquent", "2024", "2024", True, False),
        ("seriously_delinquent", "2025-Q1", "2025-Q3", True, False),
        ("seriously_delinquent", "2025-Q3", None, False, False),
        ("seriously_delinquent", "2003", "2020-Q1", False, False),
        ("new_seriously_delinquent", "2025-Q4", None, True, True),
        ("new_seriously_delinquent", "2024-Q4", "2024-Q4", True, False),
        ("new_delinquent", "2026-Q1", None, False, False),
        ("balance", "2024", None, False, False),
    ],
)
def test_student_loans_that_were_not_reported(measure, start, end, paused, flows):
    result = national(measure, start, end)
    assert says(result, "2020-Q2 to 2024-Q4") == paused
    assert says(result, "adds up four quarters") == flows


def test_states():
    result = by_state()
    assert len(result.rows) == 12
    assert {row.state for row in result.rows} == {*STATES.values(), "United States"}
    assert (result.rows[0].state, result.rows[0].value) == ("California", 88.0)
    assert "with a credit report" in result.units
    assert says(result, "eleven states only")

    few = by_state("mortgage_seriously_delinquent", ["TX", "florida"], "2026-Q2")
    assert [(row.period, row.state, row.value) for row in few.rows] == [
        ("2026-Q3", "Florida", 1.86),
        ("2026-Q3", "Texas", 1.52),
        ("2026-Q2", "Florida", 1.62),
        ("2026-Q2", "Texas", 1.43),
    ]
    # Two sheets call the nation US and the others ALL.
    assert by_state("new_delinquent", ["US"]).rows[0].state == "United States"


@pytest.mark.parametrize(
    "call, message",
    [
        (lambda: by_state("debt_per_person", ["Ohio", "Alabama"]), "no Alabama"),
        (lambda: national("balances"), "There is no measure"),
        (lambda: by_state("balance"), "There is no measure"),
        (lambda: national("balance", "2026-09"), "a quarter such as"),
        (lambda: national("balance", "2026", "2025"), "start is after end"),
    ],
)
def test_bad_requests(call, message):
    with pytest.raises(InvalidInput, match=message):
        call()


def test_a_quarter_that_is_not_out():
    with pytest.raises(NotFound, match="2003-Q1 to 2026-Q3"):
        national("balance", "2026-Q4")


def test_the_newest_link_wins():
    older = PAGE_HTML.replace("2026Q3", "2026Q2")
    url, quarter = debt.find_file(PAGE_HTML + older)
    assert (url, quarter) == (FILE, "2026-Q3")
    assert debt.find_file(PAGE_HTML.replace("Q3", "Q3.xlsx"))[0] == FILE + ".xlsx"


def test_a_page_or_a_file_that_changed(served, monkeypatch):
    served[LINKS_PAGE] = b"<p>Moved</p>"
    with pytest.raises(UpstreamError, match="no longer links"):
        national()
    served[LINKS_PAGE] = PAGE_HTML.encode()
    served[FILE] = b"not a workbook"
    with pytest.raises(UpstreamError, match="could not be read"):
        national()
    sheets = household_debt_files.SHEETS
    renamed = {name: rows for name, rows in sheets.items() if name != "Page 3 Data"}
    monkeypatch.setattr(household_debt_files, "SHEETS", renamed)
    served[FILE] = workbook()
    with pytest.raises(UpstreamError, match="no longer has the sheet"):
        national()


def check(series_id, value, period, **more):
    figure = CitedFigure(
        source="nyfed", series_id=series_id, value=value, period=period, **more
    )
    return asyncio.run(check_answer("How much do households owe?", [figure]))


@pytest.mark.parametrize(
    "series_id, value, period, more",
    [
        ("hhdc/balance/total", "19.1", "2026-Q3", {"unit": "trillions of dollars"}),
        ("hhdc/balance/auto_loan", "1734", "2026-Q3", {"unit": "billion dollars"}),
        ("HHDC/delinquent/total", "5.0", "2026-Q3", {"unit": "percent"}),
        ("hhdc/balance/credit_card", "1.277", "2025", {"unit": "trillion dollars"}),
        ("hhdc/balance/mortgage", "1.96", "2026-Q3", {"measure": "percent_change"}),
        ("hhdc-state/debt_per_person/Texas", "61380", "2026-Q3", {"unit": "dollars"}),
    ],
)
def test_check_confirms(series_id, value, period, more):
    result = check(series_id, value, period, **more)
    assert len(result.confirmed) == 1, result


def test_check_finds_a_wrong_figure():
    unit = {"unit": "trillion dollars"}
    result = check("hhdc/balance/credit_card", "1.4", "2026-Q3", **unit)
    assert "1,285,000,000,000" in str(result.problems)
    unknown = check("hhdc/balance/boats", "1.4", "2026-Q3")
    assert "credit_card" in str(unknown)


def test_a_balance_is_in_the_prices_of_the_end_of_the_quarter():
    assert price_months("nyfed", "hhdc/balance/total", "2026-Q3") == ["2026-09"]


def test_calculations_read_the_units():
    assert scale(HOUSEHOLD["balance"].units) == (1e12, "U.S. dollars")
    # A share, or debt per person, cannot be divided by the population.
    for measure in (BY_STATE["debt_per_person"], HOUSEHOLD["delinquent"]):
        assert NOT_A_TOTAL.search(measure.units)


def calls(question):
    plan = plan_query(question)
    return [
        (step.tool, step.arguments.get("measure"))
        for topic in plan.topics
        for step in topic.steps
        if step.tool.startswith("nyfed_")
    ]


@pytest.mark.parametrize(
    "question, tool, measure",
    [
        ("How much mortgage debt is there?", "nyfed_get_household_debt", "balance"),
        ("How much do families owe?", "nyfed_get_household_debt", "balance"),
        (
            "Are people falling behind on their car payments?",
            "nyfed_get_household_debt",
            "seriously_delinquent",
        ),
        (
            "What share of student loans is delinquent?",
            "nyfed_get_household_debt",
            "seriously_delinquent",
        ),
        ("Household debt in Texas", "nyfed_get_state_debt", "debt_per_person"),
        (
            "Are mortgage delinquencies rising in Florida?",
            "nyfed_get_state_debt",
            "mortgage_seriously_delinquent",
        ),
    ],
)
def test_plan(question, tool, measure):
    assert calls(question)[0] == (tool, measure)
    assert not plan_query(question).not_covered


def test_plan_of_other_debts_and_rates():
    assert not calls("How big is the national debt?")
    assert not calls("What is the mortgage rate?")
    assert plan_query("What is the mortgage rate?").not_covered
    national_only = plan_query("Household debt in Alabama")
    assert "Alabama" in " ".join(national_only.guidance)


def test_every_measure_has_scripts():
    for measure in HOUSEHOLD:
        reproduce_code("nyfed_get_household_debt", {"measure": measure})
    for measure in BY_STATE:
        reproduce_code("nyfed_get_state_debt", {"measure": measure})
    with pytest.raises(InvalidInput):
        reproduce_code("nyfed_get_state_debt", {"states": ['x"\nimport os']})
    with pytest.raises(InvalidInput):
        reproduce_code("nyfed_get_household_debt", {"start": '2026"\nimport os'})


@pytest.fixture
def fake_server(served):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = served.get(SITE + self.path)
            self.send_response(200 if body else 404)
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "tool, arguments",
    [
        ("nyfed_get_household_debt", {}),
        ("nyfed_get_household_debt", {"measure": "delinquent", "end": "2025"}),
        (
            "nyfed_get_household_debt",
            {"measure": "new_seriously_delinquent", "start": "2003"},
        ),
        ("nyfed_get_state_debt", {}),
        (
            "nyfed_get_state_debt",
            {"measure": "new_delinquent", "states": ["TX", "US"], "start": "2026"},
        ),
    ],
)
def test_script_gives_what_the_tool_gives(
    fake_server, tmp_path, language, tool, arguments
):
    runner = sys.executable if language == "python" else shutil.which("Rscript")
    if not runner:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    code = reproduce_code(tool, arguments, language).scripts[0].code
    save = {
        "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
        "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
    }
    path = tmp_path / "script"
    path.write_text(code.replace(SITE, fake_server) + save[language], encoding="utf-8")
    done = subprocess.run(
        [runner, str(path)],
        check=False,
        cwd=tmp_path,
        env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    result = (
        asyncio.run(debt.get_state_debt(**arguments))
        if "state" in tool
        else asyncio.run(debt.get_household_debt(**arguments))
    )
    with open(tmp_path / "out.csv", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len(result.rows)
    for row, expected in zip(rows, result.rows, strict=True):
        for name, text in row.items():
            value = getattr(expected, name)
            if isinstance(value, float):
                assert float(text) == pytest.approx(value, abs=1.5e-4)
            else:
                assert text == ("NA" if value is None else value)
