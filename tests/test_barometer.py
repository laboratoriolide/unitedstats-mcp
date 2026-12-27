"""The Barometer page says what its saved answers say, whatever they say."""

import asyncio
import copy
import re
from datetime import date

import pytest

from scripts import barometer as b
from scripts import capture_barometer as capture

TODAY = date(2026, 12, 26)  # The day of the answers in site/barometer/.
ENGLISH = b.words("en")


@pytest.fixture
def parts():
    return copy.deepcopy(b.load())


def text(parts, name, lang="en", today=TODAY):
    page = b.page(parts, lang, today)
    whole = " ".join(page[k] for k in (f"b_{name}", f"b_{name}_notes") if k in page)
    return re.sub(r"<[^>]+>", " ", whole)


def rows(part, call, series=None):
    """The observations of one answer, to change them."""
    answer = part["calls"][call]["answer"]
    return b._series(answer, series)["observations"] if series else answer["rows"]


def put(observations, period, **new):
    next(o for o in observations if o["period"] == period).update(new)


def test_every_blank_of_the_page_is_filled(parts):
    template = (b.ANSWERS.parent / "pages" / "barometer.html").read_text("utf-8")
    blanks = set(re.findall(r"\{\{(b_\w+)\}\}", template))
    for lang in ("en", "es"):
        page = b.page(parts, lang, TODAY)
        assert page.keys() == blanks
        assert not re.search(r"\bnan\b|None|Traceback", " ".join(page.values()))


def test_the_words_follow_the_figures(parts):
    prices = rows(parts["bls"], 0, b.CPI)
    month = max(o["period"] for o in prices)
    before = b.month_before(month, 12)
    for value, said in (
        (110.0, "rose 10.0%"),
        (90.0, "fell 10.0%"),
        (100.0, "did not"),
    ):
        put(prices, before, value=100.0)
        put(prices, month, value=value)
        assert said in text(parts, "prices")
    assert "no cambiaron" in text(parts, "prices", "es")


def test_a_trade_surplus_is_not_called_a_deficit(parts):
    for row in parts["trade"]["calls"][0]["answer"]["partners"][0]["observations"]:
        row["exports"], row["imports"] = row["imports"], row["exports"]
    assert "the US sold $" in text(parts, "trade")
    assert "Trade surplus in goods" in b.page(parts, "en", TODAY)["b_tiles"]
    assert "Superávit comercial" in b.page(parts, "es", TODAY)["b_tiles"]


def test_a_month_without_a_figure_is_said_and_never_zero(parts):
    # BLS published no October 2025, because of the government shutdown.
    page = b.page(parts, "en", TODAY)
    assert "There is no figure for: October 2025" in page["b_prices_chart"]
    prices = rows(parts["bls"], 0, b.CPI)
    month = max(o["period"] for o in prices)
    put(prices, b.month_before(month, 12), value=None)
    tiles = b.page(parts, "en", TODAY)["b_tiles"]
    assert f"<b>{b.NONE}</b><strong>Consumer prices" in tiles
    assert ENGLISH.month(b.month_before(month, 1)) in text(parts, "prices") or (
        ENGLISH.month(b.month_before(month, 2)) in text(parts, "prices")
    )


def test_a_change_within_the_error_is_not_called_clear(parts):
    changes = rows(parts["retail"], 0, b.SALES_CHANGE)
    month = max(o["period"] for o in changes)
    put(changes, month, value=0.4, sampling_error=0.2)
    assert "not clearly different from zero" in text(parts, "retail")
    assert "no es claramente distinto" in text(parts, "retail", "es")
    put(changes, month, value=-0.9, sampling_error=0.2)
    assert "is clearly different from zero" in text(parts, "retail")
    put(changes, month, value=-0.9, sampling_error=None)
    assert "different from zero" not in text(parts, "retail")


def test_pay_and_prices_are_compared_in_the_same_month(parts):
    pay = rows(parts["bls"], 0, b.PAY)
    newest = pay[0]
    after = b.month_before(newest["period"], -1)
    pay.insert(0, newest | {"period": after, "value": newest["value"] * 2})
    said = text(parts, "jobs")
    assert f"in {ENGLISH.month(after)}. In the 12 months to " in said
    assert f"In the 12 months to {ENGLISH.month(newest['period'])} it changed" in said


def test_the_states_are_fifty(parts):
    ranking = parts["homes"]["calls"][1]["answer"]["rows"]
    codes = re.findall(r"[A-Z]{2}", b.STATE_MAP)
    assert sorted(codes) == sorted(row["place_id"] for row in ranking)
    for row in ranking:
        row["change_year"] = -1.0 if row["place_id"] in {"TX", "DC"} else 1.0
    assert "rose in 49 states and fell in 1 in the" in text(parts, "states")
    assert "the largest fall in Texas" in text(parts, "states")


def test_an_old_part_shows_its_date(parts):
    assert "Not refreshed" not in b.page(parts, "en", TODAY)["b_tiles"]
    parts["trade"]["captured"] = "2026-12-21T15:00:00+00:00"
    page = b.page(parts, "en", TODAY)
    assert page["b_date"] == "December 26, 2026"
    assert page["b_tiles"].count("Not refreshed since December 21, 2026") == 1
    assert "Not refreshed since December 21, 2026" in page["b_trade"]
    assert "Not refreshed" not in page["b_jobs"]


def test_releases_already_out_are_not_announced(parts):
    assert "Jobs report" in b.page(parts, "en", TODAY)["b_next"]
    assert "Jobs report" in b.page(parts, "en", date(2027, 1, 8))["b_next"]
    assert "Jobs report" not in b.page(parts, "en", date(2027, 1, 9))["b_next"]
    assert "no later dates" in b.page(parts, "en", date(2028, 1, 1))["b_next"]


def test_amounts_in_spanish():
    spanish = b.words("es")
    assert spanish.dollars(40.83e12) == "$40,83 billones"
    assert spanish.dollars(748.7e9) == "$748,7 mil millones"
    assert spanish.signed(-0.04, 1, "%") == "0,0%"
    assert ENGLISH.target(4.0, 4.25) == "4% to 4.25%"
    assert ENGLISH.target(0.0, 0.25) == "0% to 0.25%"


def test_a_run_costs_one_bls_query():
    for today in (TODAY, date(2027, 1, 4)):
        asked = [c for calls in capture.calls(today).values() for c in calls]
        ((_, arguments),) = [c for c in asked if c[0].startswith("bls_")]
        assert len(arguments["series_ids"]) <= 25
        assert arguments["end_year"] - arguments["start_year"] < 10


@pytest.fixture
def folder(tmp_path, parts):
    for name, part in parts.items():
        capture.save(tmp_path, name, part)
    return tmp_path


def refresh(monkeypatch, folder, answer, names=()):
    async def fetch(session, wanted):
        return answer(wanted)

    monkeypatch.setattr(capture, "fetch", fetch)
    asyncio.run(capture.refresh(folder, list(names), TODAY))
    return b.load(folder)


def test_an_agency_that_fails_keeps_its_last_answer(monkeypatch, folder, parts, capsys):
    def answer(wanted):
        name = next(n for n, c in capture.calls(TODAY).items() if c == wanted)
        if name == "trade":
            raise RuntimeError("census_get_trade: no answer")
        return parts[name] | {"captured": "2026-12-28T15:00:00+00:00"}

    after = refresh(monkeypatch, folder, answer)
    assert after["trade"] == parts["trade"]
    assert after["bls"]["captured"].startswith("2026-12-28")
    assert "::warning::trade keeps its last good answer" in capsys.readouterr().out


def test_an_answer_the_page_cannot_use_is_not_saved(monkeypatch, folder, parts):
    older = copy.deepcopy(parts["bls"])
    del rows(older, 0, b.CPI)[0]
    half = copy.deepcopy(parts["homes"])
    del half["calls"][1]
    unread = copy.deepcopy(parts["bls"])
    del unread["calls"][0]["answer"]["series"][0]
    for name, new in (("bls", older), ("homes", half), ("bls", unread)):
        after = refresh(monkeypatch, folder, lambda _, new=new: new, [name])
        assert after == parts


def test_a_part_with_one_failed_call_is_not_saved():
    class Reply:
        content, structured_content = "down", {"rows": []}

        def __init__(self, is_error):
            self.is_error = is_error

    class Session:
        replies = iter((Reply(False), Reply(True)))

        async def call_tool(self, *_, **__):
            return next(self.replies)

    with pytest.raises(RuntimeError, match="second: down"):
        asyncio.run(capture.fetch(Session(), [("first", {}), ("second", {})]))


def test_the_newer_of_kept_and_committed_is_used(tmp_path, folder, parts):
    kept = tmp_path / "kept"
    capture.save(
        kept, "trade", parts["trade"] | {"captured": "2027-01-04T15:00:00+00:00"}
    )
    capture.save(
        kept, "retail", parts["retail"] | {"captured": "2026-01-01T15:00:00+00:00"}
    )
    capture.take_kept(kept, folder, TODAY)
    after = b.load(folder)
    assert after["trade"]["captured"] == "2027-01-04T15:00:00+00:00"
    assert after["retail"] == parts["retail"]


def test_a_change_in_housing_starts_is_tested_with_its_error(parts):
    starts = rows(parts["building"], 0, b.STARTS)
    month = max(o["period"] for o in starts)
    put(starts, b.month_before(month, 12), value=1300.0, sampling_error=6.0)
    put(starts, month, value=1200.0, sampling_error=6.0)
    assert "the change is not clearly different from zero" in text(parts, "housing")
    put(starts, month, value=700.0, sampling_error=6.0)
    assert "the change is clearly different from zero" in text(parts, "housing")
    put(starts, month, value=700.0, sampling_error=None)
    assert "different from zero" not in text(parts, "housing")


def test_an_error_without_a_text_is_still_a_failure(monkeypatch, folder, parts):
    def answer(wanted):
        raise TimeoutError

    assert refresh(monkeypatch, folder, answer, ["bls"]) == parts
