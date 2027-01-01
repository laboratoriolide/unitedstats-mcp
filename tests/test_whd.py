"""Offline tests of the minimum wage, on the Division's own pages cut short."""

import asyncio
import csv
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from whd_pages import PAGES

from unitedstats.answer_check.schemas import CitedFigure, Reading, ReadObservation
from unitedstats.answer_check.schemas import ReadSeries as Series
from unitedstats.answer_check.tools import READERS, check_answer
from unitedstats.calc import adjust
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import USER_AGENT, Download
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code
from unitedstats.whd import checks, current, history, pages, tipped
from unitedstats.whd.constants import (
    FEDERAL_PAGE,
    HISTORY_PAGE,
    NATION,
    PLACES,
    SITE,
    STATE_PAGE,
    TABLE_PAGE,
    TIPPED_PAGE,
)


class Served(dict):
    """The pages by address, and the day on which they are read."""

    read_on = datetime(2027, 1, 1, tzinfo=UTC)


@pytest.fixture(autouse=True)
def served(monkeypatch):
    cache.clear()
    content = Served(PAGES)

    async def get(url):
        return Download(content[url].encode(), content.read_on)

    monkeypatch.setattr(pages, "get_page", get)
    yield content
    cache.clear()


def run(coroutine):
    return asyncio.run(coroutine)


def says(result, text):
    return any(text in warning for warning in result.warnings)


def change(served, url, old, new):
    assert old in served[url]
    served[url] = served[url].replace(old, new, 1)


def as_in_november(served):
    """The pages say the days they had before the rates of 2027 came in."""
    for url in (STATE_PAGE, TABLE_PAGE, TIPPED_PAGE):
        served[url] = served[url].replace("December 31, 2026", "November 5, 2026")
        served[url] = served[url].replace("January 1, 2027", "September 30, 2026")


def test_the_federal_rate_comes_first():
    result = run(current.get_current(None))
    assert [(r.place, r.rate) for r in result.rows] == [(NATION, 7.25)]
    assert result.federal_rate == 7.25
    assert result.page_updated == "2026-12-31"
    assert result.effective_date == "2027-01-01"
    assert "retrieved 2027-01-01" in result.citation
    assert says(result, "not what people earn") and says(result, "not legal advice")
    assert says(result, "Cities and counties")
    assert "not affiliated" in (result.provenance[0].notice or "")


def test_every_state_has_its_rate():
    result = run(current.get_current(["all states"]))
    assert {r.place for r in result.rows} == {NATION, *PLACES}
    highest = [r.rate_with_federal or r.rate or 0 for r in result.rows[1:]]
    assert highest == sorted(highest, reverse=True)
    assert (result.rows[1].place, result.rows[1].rate) == ("District of Columbia", 18.4)
    # As the Division's consolidated table counts them.
    kinds = {k: set() for k in ("equal", "below", "no state law")}
    for row in result.rows:
        if row.compared_with_federal in kinds:
            kinds[row.compared_with_federal].add(row.place)
    assert kinds["below"] >= {"Georgia", "Wyoming"}
    assert kinds["no state law"] == {
        "Alabama", "Louisiana", "Mississippi", "South Carolina", "Tennessee",
    }  # fmt: skip
    assert not says(result, "disagree")


def test_the_federal_rate_applies_where_the_state_has_less():
    rows = run(current.get_current(["GA", "Alabama", "American Samoa"])).rows[1:]
    assert [(r.rate, r.compared_with_federal, r.rate_with_federal) for r in rows] == [
        (5.15, "below", 7.25),
        (None, "no state law", 7.25),
        (None, "special rates", None),
    ]


def test_rates_by_region_and_size():
    result = run(current.get_current(["New York", "OR", "Montana"]))
    rates = {(r.place, r.applies_to): r.rate for r in result.rows[1:]}
    assert rates["New York", "remainder of the state"] == 16.0
    assert rates["Oregon", "Portland Metro Area"] == 16.8
    assert rates["Oregon", "Non-Urban counties"] == 14.55
    small = [r for r in result.rows if r.rate == 4.0]
    assert [r.place for r in small] == ["Montana"]
    assert small[0].rate_with_federal is None  # federal law does not cover them
    rows = run(current.get_current(["Ohio", "OK"])).rows[1:]
    assert [(r.rate, r.applies_to) for r in rows[:2]] == [
        (11.4, "Employers with annual gross receipts of $419,000 or more"),
        (7.25, "Employers with annual gross receipts under $419,000"),
    ]
    group = "All other employers not covered by the Fair Labor Standards Act"
    assert (rows[3].rate, rows[3].applies_to, rows[3].rate_with_federal) == (
        2.0, group, None,
    )  # fmt: skip


def test_a_note_marked_as_a_group_of_employers():
    """Vermont's note has the class of the lines that say whom a rate is for."""
    result = run(current.get_current(["Vermont"]))
    assert [(r.rate, r.applies_to) for r in result.rows[1:]] == [(14.91, None)]
    assert "automatically replaced" in result.notes[0].notes[0]


def test_a_group_of_employers_without_its_mark(served):
    change(
        served, STATE_PAGE, '<p class="applicable">Employers with', "<p>Employers with"
    )
    rows = run(current.get_current(["Ohio"])).rows
    assert (
        rows[1].applies_to == "Employers with annual gross receipts of $419,000 or more"
    )


@pytest.mark.parametrize(
    "read_on, warning",
    [
        ((2026, 11, 10), "Rates change on 2027-01-01"),
        ((2026, 12, 25), "Rates change on 2027-01-01 in many states"),
        ((2026, 12, 25), "in force on 2026-09-30"),
        ((2027, 1, 2), "older than 2027-01-01: these rates can be out of date"),
    ],
)
def test_a_new_year_makes_the_page_old(served, read_on, warning):
    as_in_november(served)
    served.read_on = datetime(*read_on, tzinfo=UTC)
    for result in (run(current.get_current(["Ohio"])), run(tipped.get_tipped(None))):
        assert says(result, warning) and says(result, "updated this page on 2026-11-05")


def test_a_page_updated_after_the_change_is_not_old(served):
    served.read_on = datetime(2027, 1, 20, tzinfo=UTC)
    change(served, STATE_PAGE, "Updated December 31, 2026", "Updated January 8, 2027")
    assert not says(run(current.get_current(None)), "out of date")


def test_rates_that_start_tomorrow(served):
    """On 2026-12-31 the pages had the rates of 2027, and no longer those of 2026."""
    served.read_on = datetime(2026, 12, 31, tzinfo=UTC)
    for result in (run(current.get_current(["CA"])), run(tipped.get_tipped(["CA"]))):
        assert result.effective_date == "2027-01-01"
        assert says(result, "rates for 2027-01-01, which is still to come")
        assert not says(result, "out of date") and not says(result, "Rates change on")


@pytest.mark.parametrize("read_on", [(2027, 1, 1), (2027, 1, 20)])
def test_rates_of_the_new_year_on_a_page_of_the_old_one(served, read_on):
    served.read_on = datetime(*read_on, tzinfo=UTC)
    for result in (run(current.get_current(["CA"])), run(tipped.get_tipped(["CA"]))):
        assert says(result, "in force on 2027-01-01")
        assert not says(result, "out of date") and not says(result, "Rates change on")


def test_the_day_is_not_known_if_the_table_differs(served):
    """The table can still be the one of September, with another day."""
    served.read_on = datetime(2026, 12, 31, tzinfo=UTC)
    change(served, TABLE_PAGE, "CA $17.40", "CA $16.90")
    result = run(current.get_current(["CA"]))
    assert result.effective_date is None
    assert says(result, "does not say whether these are already the rates of 2027")
    figure = CitedFigure(
        source="whd", series_id="state/California", period="2026", value=17.4
    )
    checked = run(check_answer("In California in 2026?", [figure]))
    assert checked.confirmed == []


@pytest.mark.parametrize(
    "old, new",
    [
        # A state goes missing, loses its rate or gets one that cannot be read.
        ('<div id="tx"><h2>Texas</h2>', '<div id="zz"><h2>Texas</h2>'),
        ("<h2>Texas</h2>", "<h2>Utah</h2>"),
        ("Basic Minimum Rate (per hour): $14.00", "Basic rate: $14.00"),
        ("Basic Minimum Rate (per hour): $14.00", "Basic Minimum Rate: $14.00"),
        ("(per hour): $14.00", "(per hour): $1400"),
        ("(per hour): $14.00", "(per hour): $14.00 to $15.00"),
        ("(per hour): $14.00", "(per hour): $140.00"),
        ("No state minimum wage law.", "See the state."),
        # A group of employers loses its rate, or a rate its group.
        ("<strong>Basic Minimum Rate (per hour): $4.00</strong>", "See the state."),
        (
            '<p class="applicable">Employers with annual gross receipts under',
            "<p>Under",
        ),
        ("Federal minimum wage of $7.25", "Federal minimum wage of $8.25"),
        ("Updated December 31, 2026", ""),
    ],
)
def test_a_new_layout_gives_no_wage(served, old, new):
    change(served, STATE_PAGE, old, new)
    with pytest.raises(UpstreamError, match="no longer has the layout"):
        run(current.get_current(["Ohio"]))


def test_the_two_pages_are_compared(served):
    change(served, TABLE_PAGE, "AK $14.00", "AK $14.50")
    result = run(current.get_current(None))
    assert says(result, "two pages disagree on Alaska")
    cache.clear()
    change(served, TABLE_PAGE, "AK $14.50", "XX $14.50")
    assert says(run(current.get_current(None)), "not compared")


@pytest.mark.parametrize("place", ["Seattle", "Cook County", "", "Mexico"])
def test_other_places_are_refused(place):
    with pytest.raises(InvalidInput, match="not in the Division's list"):
        run(current.get_current([place]))


def test_two_cities_have_a_rate_on_the_page():
    rows = run(current.get_current(["New York City", "Portland"])).rows
    assert {r.place for r in rows[1:]} == {"New York", "Oregon"}


def test_federal_history():
    result = run(history.get_history(None, None, None))
    changes = {c.effective_date: c.rate for c in result.federal_changes}
    assert next(iter(changes.items())) == ("1938-10-24", 0.25)
    assert list(changes.items())[-1] == ("2009-07-24", 7.25)
    assert changes["1968-02-01"] == 1.60 and changes["1997-09-01"] == 5.15
    assert says(result, "newest on the Division's chart")
    # The page's $1.00 of 1970 is a misprint.
    row = next(c for c in result.federal_changes if c.effective_date == "1970-02-01")
    assert row.rate is None and "misprint" in (row.other_groups or "")


def test_the_rate_in_force_before_the_first_year_comes_too():
    result = run(history.get_history(["US"], 2010, 2020))
    assert [c.effective_date for c in result.federal_changes] == ["2009-07-24"]
    with pytest.raises(NotFound, match="October 24, 1938"):
        run(history.get_history(None, None, 1930))


def test_history_of_a_state():
    result = run(history.get_history(["California", "Texas"], None, None))
    rates = {(r.place, r.year): (r.lowest, r.highest) for r in result.rows}
    assert rates["California", 2024] == (16.0, 16.0)
    assert rates["California", 1968] == (1.65, 1.65)
    assert rates["Texas", 1968] == (None, None)
    assert result.page_updated == "2025-01"
    assert says(result, "ends in 2024") and says(result, "from 2025 on")
    assert says(result, "'...' means that the state had no minimum wage")
    assert set(result.codes) == {"b"}


def test_likely_misprints_are_left_out():
    result = run(history.get_history(["Florida", "GA"], 1981, 1981))
    assert [(r.printed, r.highest) for r in result.rows] == [
        ("$12.00", None),
        ("$5.15", None),
    ]
    assert says(result, "prints $12.00 for Florida 1981")


def test_history_refuses_what_it_lacks():
    with pytest.raises(NotFound, match="whd_get_minimum_wages"):
        run(history.get_history(["Ohio"], 2025, None))
    with pytest.raises(InvalidInput, match="leaves out Northern Mariana"):
        run(history.get_history(["CNMI"], None, None))
    with pytest.raises(InvalidInput, match="is after"):
        run(history.get_history(["Ohio"], 2024, 2021))
    everywhere = run(history.get_history(["all states"], None, None))
    assert {r.year for r in everywhere.rows} == {2024} and len(everywhere.rows) == 54


@pytest.mark.parametrize(
    "url, old, new",
    [
        (HISTORY_PAGE, "<td>Ohio</td>", "<td>Ohia</td>"),
        (HISTORY_PAGE, "<strong>10.45</strong>", "see note"),
        (HISTORY_PAGE, "<th>2024</th>", "<th>2021</th>"),
        (HISTORY_PAGE, "<th>2024</th>", "<th>Now</th>"),
        (FEDERAL_PAGE, "Jul 24, 2009", "Jul 24, 2006"),
        (FEDERAL_PAGE, "Jul 24, 2009", "Summer 2009"),
        (FEDERAL_PAGE, "$7.25 for all", "about $7.25 for all"),
    ],
)
def test_a_changed_history_gives_no_wage(served, url, old, new):
    change(served, url, old, new)
    places = None if url == FEDERAL_PAGE else ["Texas"]
    with pytest.raises(UpstreamError, match="no longer has the layout"):
        run(history.get_history(places, None, None))


def test_tipped_workers():
    result = run(tipped.get_tipped(["Texas", "California", "New York", "Montana"]))
    rows = {(r.place, r.applies_to): r for r in result.rows}
    federal = rows[NATION, None]
    assert (federal.cash_wage, federal.max_tip_credit, federal.combined_rate) == (
        2.13, 5.12, 7.25,
    )  # fmt: skip
    assert rows["Texas", None].rule == "same as federal"
    california = rows["California", None]
    assert (california.cash_wage, california.max_tip_credit) == (17.4, None)
    assert california.rule == "full minimum before tips"
    assert {r.cash_wage for r in result.rows if r.place == "Montana"} == {11.2, 4.0}
    assert says(result, "must pay the difference")


def test_a_cash_wage_with_a_floor():
    result = run(tipped.get_tipped(["DC"]))
    row = result.rows[1]
    assert (row.cash_wage, row.combined_rate, row.applies_to) == (10.3, 18.4, None)
    assert "not less than 56%" in result.notes[0].notes[0]
    assert not says(result, "do not add up")


def test_every_place_has_a_tipped_rule(served):
    result = run(tipped.get_tipped(["all states"]))
    assert {r.place for r in result.rows} == {NATION, *PLACES}
    cache.clear()
    change(served, TIPPED_PAGE, "<strong>Texas<", "<strong>Texes<")
    with pytest.raises(UpstreamError, match="no longer has the layout"):
        run(tipped.get_tipped(None))


def test_check_answer():
    figures = [
        ("state/Texas", "2027-01", "7.25", None),
        ("state/New York/remainder", "2027-01", "16.00", None),
        ("state/New York/New York City", "2027-01", "16.00", "value"),
        ("history/California", "2024", "16.00", None),
        ("history/California", "2024", "16.90", "value"),
        ("tipped/Texas", "2027-01", "2.13", None),
        ("federal", "2009-07-24", "7.25", None),
        ("federal", "2009-07-23", "7.25", "value"),
        ("federal", "1968", "1.60", None),
    ]
    result = run(
        check_answer(
            "Minimum wages in 1968, 2009, 2024 and January 2027?",
            [
                CitedFigure(source="whd", series_id=s, period=p, value=v)
                for s, p, v, _ in figures
            ],
        )
    )
    wrong = {p.figure: p.check for p in result.problems}
    assert wrong == {i: f[3] for i, f in enumerate(figures) if f[3]}
    assert result.confirmed == [i for i, f in enumerate(figures) if not f[3]]


@pytest.mark.parametrize(
    "series_id, note",
    [
        ("state/Alabama", "Alabama has no minimum wage law"),
        ("state/Georgia", "below the federal $7.25"),
    ],
)
def test_check_answer_tells_whose_rate_it_is(series_id, note):
    value = 7.25 if series_id == "state/Alabama" else 5.15
    figure = CitedFigure(
        source="whd", series_id=series_id, period="2027-01", value=value
    )
    result = run(check_answer("Minimum wage in January 2027?", [figure]))
    assert any(note in n.note for n in result.notes)


@pytest.mark.parametrize(
    "series_id, period",
    [
        ("state/New York", "2027-01"),  # two rates
        ("state/American Samoa", "2027-01"),
        ("wage/Texas", "2026"),
        ("state/Seattle", "2026-12"),
        ("history/Florida", "1981"),  # withheld
        ("history/US", "2024"),
    ],
)
def test_check_answer_confirms_only_what_it_can_read(series_id, period):
    figure = CitedFigure(source="whd", series_id=series_id, period=period, value=12)
    assert run(check_answer("Minimum wage?", [figure])).confirmed == []


def test_check_answer_keeps_the_years_apart(served):
    """The rate of 2027 confirms nothing about 2026, whatever day the page is read."""
    figures = [
        CitedFigure(source="whd", series_id=s, period=p, value=v)
        for s, v in (("state/California", 17.4), ("tipped/California", 17.4))
        for p in ("2027", "2027-01", "2026", "2026-12")
    ]
    for read_on in ((2026, 12, 31), (2027, 1, 20)):
        cache.clear()
        served.read_on = datetime(*read_on, tzinfo=UTC)
        result = run(check_answer("California in 2026 and January 2027?", figures))
        assert result.confirmed == [0, 1, 4, 5]


def test_a_page_of_last_year_says_nothing_of_this_one(served):
    as_in_november(served)
    served.read_on = datetime(2027, 1, 2, tzinfo=UTC)
    figure = CitedFigure(
        source="whd", series_id="state/Texas", period="2027-01", value=7.25
    )
    assert run(check_answer("Now?", [figure])).confirmed == []


def test_real_values_use_the_last_full_month(monkeypatch):
    async def prices(wanted):
        # The CPI-U averaged 34.8 in 1968. The later figures are made up.
        months = {f"1968-{m:02d}": ReadObservation(34.8) for m in range(1, 13)}
        months |= {f"2026-{m:02d}": ReadObservation(330.0) for m in range(1, 12)}
        index = Series(months, units="Index", place=NATION)
        return Reading(dict.fromkeys(wanted, index), [], {}, {})

    monkeypatch.setattr(adjust, "READERS", {"whd": READERS["whd"], "bls": prices})
    result = run(adjust.calc_real_values("whd", "federal", ["1968", "latest"]))
    assert [(f.period, f.published) for f in result.figures] == [
        ("1968", 1.6),
        ("2026-11", 7.25),
    ]
    assert round(result.figures[0].real, 2) == 15.17


NOW, PAST, TIPS = (
    "whd_get_minimum_wages", "whd_get_minimum_wage_history", "whd_get_tipped_wages",
)  # fmt: skip


@pytest.mark.parametrize(
    "question, steps",
    [
        ("What is the federal minimum wage?", {NOW: {}}),
        ("Which state has the highest minimum wage?", {NOW: {"places": ["all states"]}}),
        ("What is the minimum wage in New York City?", {NOW: {"places": ["New York City"]}}),
        ("When will Michigan's minimum wage go up?", {NOW: {"places": ["Michigan"]}}),
        ("When was the federal minimum wage last raised?", {PAST: {}}),
        (
            "How has California's minimum wage changed since 2010?",
            {
                PAST: {"places": ["California"], "start_year": 2010},
                NOW: {"places": ["California"]},
            },
        ),
        (
            "minimum wage by state in 2015",
            {PAST: {"places": ["all states"], "start_year": 2015, "end_year": 2015}},
        ),
        ("minimum wage for waiters in Texas", {TIPS: {"places": ["Texas"]}}),
        ("What do tipped workers make in Georgia?", {TIPS: {"places": ["Georgia"]}}),
        (
            "What would the 1968 minimum wage be worth today?",
            {
                PAST: {"start_year": 1968, "end_year": 1968},
                "calc_real_values": {
                    "source": "whd",
                    "series_id": "federal",
                    "periods": ["1968", "latest"],
                },
            },
        ),
    ],
)  # fmt: skip
def test_plans(question, steps):
    topics = plan_query(question).topics
    assert {s.tool: s.arguments for t in topics for s in t.steps} == steps


def test_inflation_since_the_last_raise():
    plan = plan_query("Has the minimum wage kept up with inflation?")
    assert plan.topics[0].steps[0].arguments == {
        "source": "whd",
        "series_id": "federal",
        "periods": ["2009-07", "latest"],
    }


def test_what_it_does_not_cover():
    for question, gap in (
        ("What is the minimum wage in Seattle?", "Minimum wages of cities"),
        ("How many workers earn the minimum wage?", "How many workers earn"),
    ):
        assert plan_query(question).not_covered[0].label.startswith(gap)
    # Wages of an occupation stay with BLS.
    steps = [s for t in plan_query("What do nurses earn?").topics for s in t.steps]
    assert {s.tool for s in steps} == {"bls_get_series"}


@pytest.fixture
def fake_server():
    asked = []
    content = {url.removeprefix(SITE): text.encode() for url, text in PAGES.items()}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers["User-Agent"])
            self.send_response(200)
            self.send_header("Content-Length", str(len(content[self.path])))
            self.end_headers()
            self.wfile.write(content[self.path])

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", asked
    server.shutdown()


@pytest.mark.parametrize("language", ["python", "r"])
@pytest.mark.parametrize(
    "tool, arguments, columns, length, expected",
    [
        (NOW, {"places": ["OR", "AL"]}, ("place", "rate", "applies_to"), 4,
         ("Oregon", 16.8, "Portland Metro Area")),
        (NOW, {}, ("effective_date", "rate"), 29, ("2009-07-24", 7.25)),
        (PAST, {"places": ["Florida", "VI"]}, ("place", "year", "lowest", "highest"), 9,
         ("Florida", 2024, 12, 12)),
        (PAST, {"start_year": 1997, "end_year": 2009}, ("effective_date", "rate"), 4,
         ("1997-09-01", 5.15)),
        (TIPS, {"places": ["MT"]}, ("place", "cash_wage"), 4, ("Montana", "$11.20")),
    ],
)  # fmt: skip
def test_script_runs(
    fake_server, tmp_path, language, tool, arguments, columns, length, expected
):
    runner = sys.executable if language == "python" else shutil.which("Rscript")
    if not runner:
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    address, asked = fake_server
    code = reproduce_code(tool, arguments, language).scripts[0].code
    save = {
        "python": '\ndata.write_csv("out.csv")\n',
        "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
    }
    path = tmp_path / "script"
    path.write_text(code.replace(SITE, address) + save[language], encoding="utf-8")
    done = subprocess.run(
        [runner, str(path)],
        check=False,
        cwd=tmp_path,
        env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    # dol.gov refuses other names.
    assert asked == [USER_AGENT]

    def plain(value):
        return float(value) if re.fullmatch(r"\d+(\.\d+)?", value) else value

    with open(tmp_path / "out.csv", encoding="utf-8") as file:
        rows = [tuple(plain(row[c]) for c in columns) for row in csv.DictReader(file)]
    assert len(rows) == length
    assert expected in rows


def test_scripts_refuse_what_the_tools_refuse():
    for tool in (NOW, PAST, TIPS):
        with pytest.raises(InvalidInput, match="not in the Division's list"):
            reproduce_code(tool, {"places": ['x"\nimport os']})


def test_a_page_dated_by_month_only():
    page = pages.Page("", [], [], "2027-01", datetime(2027, 1, 20, tzinfo=UTC))
    assert checks._in_force(page, "") == {"2027-01-20", "2027-01", "2027"}
    assert "can be out of date" not in current.timing(page, "")
