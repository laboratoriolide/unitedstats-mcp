"""Figures from saved answers of BLS, Census and the FDIC, unless a test says not."""

import asyncio

import pytest
from fastmcp import Client

from unitedstats.calc.change import calc_change
from unitedstats.calc.schemas import ChangeInput
from unitedstats.core.errors import InvalidInput
from unitedstats.planner.tools import plan_query
from unitedstats.server import mcp


def one(first, last, unit, first_period, last_period, margins=(None, None), **more):
    given = ChangeInput(
        name="figure",
        first=first,
        last=last,
        first_margin_of_error=margins[0],
        last_margin_of_error=margins[1],
    )
    result = calc_change([given], unit, last_period, first_period, **more)
    return result, result.figures[0]


def many(rows, unit="thousand jobs", periods=("2024", "2025"), **more):
    figures = [ChangeInput(name=n, first=a, last=b) for n, a, b in rows]
    return calc_change(figures, unit, periods[1], periods[0], **more)


def warned(result, *words):
    return any(all(w in text for w in words) for text in result.warnings)


def test_payroll_jobs_over_a_year():
    result, jobs = one(
        158449, 159209, "thousand jobs", "2025-11", "2026-11", seasonally_adjusted=True
    )
    assert jobs.change == 760 and result.change_unit == "thousand jobs"
    assert round(jobs.percent_change, 3) == 0.480 and result.years == 1
    assert jobs.annual_growth_percent == pytest.approx(jobs.percent_change)
    assert "100 × (last - first) / first" in result.formula and not result.warnings


def test_a_rate_changes_in_percentage_points():
    result, rate = one(4.5, 4.0, "percent", "2025-11", "2026-11")
    assert rate.change == -0.5 and result.change_unit == "percentage points"
    assert rate.percent_change is None and rate.annual_growth_percent is None
    assert any("percentage point" in note for note in result.notes)
    with pytest.raises(InvalidInput, match="rank_by='change'"):
        one(4.5, 4.0, "percent", "2025-11", "2026-11", rank_by="percent_change")


def test_shares_and_basis_points():
    result, share = one(0.12, 0.15, "share of people", "2019", "2025", (0.01, 0.01))
    assert share.change == 3 and result.change_unit == "percentage points"
    assert round(share.change_margin_of_error, 3) == 1.414 and share.significant
    assert share.last == 0.15
    result, _ = one(400, 425, "basis points", "2025", "2026")
    assert result.change_unit == "basis points"
    with pytest.raises(InvalidInput, match="unit='percent'"):
        one(12, 15, "share", "2019", "2025")
    with pytest.raises(InvalidInput, match="per 100,000"):
        one(12, 15, "rate", "2019", "2025")


def test_one_month_as_an_annual_rate():
    result, prices = one(
        337.476, 337.196, "index", "2026-10", "2026-11", seasonally_adjusted=True
    )
    assert round(prices.percent_change, 1) == -0.1 and prices.change == -0.28
    assert round(prices.annual_growth_percent, 2) == -0.99
    assert warned(result, "1 month apart", "annual rate")
    assert result.change_unit == "index points"


def test_months_of_different_seasons():
    result, prices = one(
        337.511, 336.040, "index", "2026-10", "2026-11", seasonally_adjusted=False
    )
    assert warned(result, "not seasonally adjusted", "season with the trend")
    assert prices.annual_growth_percent is None and prices.percent_change
    # The same month of another year has the same season.
    result, _ = one(
        324.122, 336.040, "index", "2025-11", "2026-11", seasonally_adjusted=False
    )
    assert not result.warnings
    result, _ = one(337.511, 336.040, "index", "2026-10", "2026-11")
    assert warned(result, "Say in seasonally_adjusted")
    unit = "Millions of U.S. dollars, nominal, not seasonally adjusted"
    result, _ = one(700, 800, unit, "2026-10", "2026-11")
    assert warned(result, "not seasonally adjusted")


def test_length_between_periods():
    def years(first, last):
        return one(100, 121, "index", first, last)[0].years

    assert years("2020", "2022") == 2 and years("FY2020", "FY2022") == 2
    assert years("2020-Q1", "2021-Q3") == 1.5 and years("2020-H2", "2021-H1") == 0.5
    assert years("2020-02-29", "2021-02-28") == pytest.approx(1, abs=0.01)
    assert years("2020-11-30", "2022-11-30") == 2
    assert years("2022-2023", "2023-2024") == 1
    result, figure = one(100, 121, "people", "2020", "2022")
    assert figure.annual_growth_percent == pytest.approx(10)
    result, figure = one(100, 121, "index", "2020-Q1", "2021-Q3")
    assert warned(result, "1.50 years apart", "not a whole number")
    # Days under a year apart would give a wild rate.
    _, figure = one(100, 121, "index", "2020-01-01", "2020-01-02")
    assert figure.annual_growth_percent is None and figure.percent_change == 21


def test_periods_that_cannot_be_compared():
    result, figure = one(100, 121, "people", "2019", "2026-11")
    assert warned(result, "different kinds") and result.years is None
    assert figure.percent_change == 21 and figure.annual_growth_percent is None
    for first, last in [("2026", "2025"), ("2026", "2026"), ("2026", "2025-11")]:
        with pytest.raises(InvalidInput, match="must be the earlier one"):
            one(1, 2, "people", first, last)
    with pytest.raises(InvalidInput, match="not a period"):
        one(1, 2, "people", "last year", "2026")
    with pytest.raises(InvalidInput, match="Give first_period"):
        one(1, 2, "people", None, "2026")
    with pytest.raises(InvalidInput, match="Give first_period, the period"):
        one(1, 2, "people", None, "2026", rank_by="level")


def test_base_of_zero_or_below():
    _, zero = one(0, 5, "banks", "2024", "2025")
    assert zero.change == 5 and zero.percent_change is None and "zero" in zero.note
    # The trade balance with Ecuador, in millions.
    result, trade = one(-1013.95857, -543.29158, "million dollars", "2024", "2025")
    assert trade.change == 470.66699 and trade.percent_change is None
    assert "negative" in trade.note and any("deficit" in n for n in result.notes)
    _, turned = one(5, -5, "million dollars", "2024", "2025")
    assert turned.percent_change is None and "positive to negative" in turned.note
    _, gone = one(5, 0, "banks", "2023", "2025")
    assert gone.percent_change == -100 and gone.annual_growth_percent is None


def test_survey_change_within_its_margin():
    """Ecuadorian origin, ACS 1-year."""
    result, people = one(
        1044023, 1068919, "people", "2024", "2025", margins=(36540, 39874)
    )
    assert people.change == 24896 and round(people.change_margin_of_error) == 54084
    assert people.significant is False and "Do not report" in people.conclusion
    assert warned(result, "Not statistically significant: figure") and result.method
    # By hand: 100 * sqrt(39874² + 1.023846² * 36540²) / 1044023.
    assert round(people.percent_change_margin_of_error, 2) == 5.24


def test_confidence_level_of_both_margins():
    at_90 = one(100, 110, "people", "2024", "2025", (5, 5))[1]
    at_95 = one(100, 110, "people", "2024", "2025", (5, 5), confidence_level=95)[1]
    for field in ("change_margin_of_error", "percent_change_margin_of_error"):
        ratio = getattr(at_95, field) / getattr(at_90, field)
        assert ratio == pytest.approx(1.96 / 1.645)


def test_margins_that_allow_no_test():
    result, people = one(100, 200, "people", "2019-2023", "2020-2024", (5, 5))
    assert people.significant is None and warned(result, "share years")
    assert one(100, 200, "people", "2015-2019", "2020-2024", (5, 5))[1].significant
    result, people = one(100, 200, "people", "2020-2024", "2025", (5, 5))
    assert people.significant and warned(result, "different kinds")
    _, people = one(100, 200, "people", "2024", "2025", (5, None))
    assert people.significant is None and "not tested" in people.note
    assert one(100, 200, "people", "2024", "2025", (0, 0))[1].significant is None


def test_dollars_of_each_period():
    for unit in ("dollars", "$ billion", "dollars per hour", "Dollars of exports"):
        assert warned(one(5, 6, unit, "2024", "2025")[0], "calc_real_values"), unit
    for unit in ("2025 dollars", "chained 2017 dollars", "real dollars", "people"):
        assert not one(5, 6, unit, "2024", "2025")[0].warnings, unit
    result, _ = one(5, 6, "dollars, not adjusted for inflation", "2024", "2025")
    assert warned(result, "calc_real_values")


def test_ranking_marks_ties():
    # 5.1 - 4.9 and 0.2 - 0 are the same change, though not as binary numbers.
    rows = [("a", 4.9, 5.1), ("b", 0, 0.2), ("c", 1, 4), ("d", 3, 1)]
    result = many(rows, rank_by="change")
    assert [(f.name, f.rank, f.tied) for f in result.figures] == [
        ("c", 1, False), ("a", 2, True), ("b", 2, True), ("d", 4, False),
    ]  # fmt: skip
    # A tie at the cut is kept whole.
    result = many(rows, rank_by="change", top=2)
    assert [f.name for f in result.figures] == ["c", "a", "b"] and result.total == 4
    assert warned(result, "3 of the 4")
    lowest = many(rows, rank_by="change", lowest=True, top=1)
    assert [f.name for f in lowest.figures] == ["d"] and "lowest" in lowest.formula


def test_ranking_leaves_out_what_is_missing():
    rows = [("a", None, 5), ("b", 0, 5), ("c", 2, 3)]
    result = many(rows, rank_by="percent_change")
    assert [f.name for f in result.figures] == ["c"] and warned(result, "a, b")
    assert "Missing is not zero" in many(rows).figures[0].note
    assert many(rows).figures[0].change is None


def test_levels_of_one_period():
    figures = [
        ChangeInput(name="Texas", last=12.5, last_margin_of_error=0.3),
        ChangeInput(name="Ohio", last=13.0, last_margin_of_error=0.4),
    ]
    result = calc_change(figures, "percent", "2025", rank_by="level")
    assert [f.name for f in result.figures] == ["Ohio", "Texas"]
    assert result.years is None and "change" not in result.formula
    assert any("calc_difference_test" in note for note in result.notes)


def test_what_it_refuses():
    row = ("a", 1, 2)
    for rows, more, text in [
        ([], {}, "1 to 60"),
        ([(str(i), 1, 2) for i in range(61)], {}, "1 to 60"),
        ([row, ("A ", 1, 2)], {}, "twice"),
        ([("a", -666666666, 2)], {}, "code of the Census"),
        ([("a", float("nan"), 2)], {}, "usable"),
        ([("a", 1, float("inf"))], {}, "usable"),
        ([row], {"top": 3}, "rank_by"),
    ]:
        with pytest.raises(InvalidInput, match=text):
            many(rows, **more)
    with pytest.raises(InvalidInput, match="cannot be negative"):
        one(1, 2, "people", "2024", "2025", (-1, 1))


def test_sixty_places_fit_in_an_answer():
    async def run():
        async with Client(mcp) as session:
            figures = [
                {
                    "name": f"Place number {i}, Massachusetts",
                    "first": 1000 + i,
                    "last": 1010 + i,
                    "first_margin_of_error": 50,
                    "last_margin_of_error": 50,
                }
                for i in range(60)
            ]
            arguments = {
                "figures": figures,
                "unit": "people",
                "first_period": "2024",
                "last_period": "2025",
                "rank_by": "percent_change",
                "top": 60,
            }
            return await session.call_tool(
                "call_tool", {"name": "calc_change", "arguments": arguments}
            )

    result = asyncio.run(run())
    assert len(result.structured_content["figures"]) == 60
    assert len(result.content[0].text) < 60_000


@pytest.mark.parametrize(
    "question, told",
    [
        ("How much did the unemployment rate change since 2024?", True),
        ("¿Cuánto creció la población de Texas desde 2020?", True),
        ("What is the unemployment rate?", False),
    ],
)
def test_the_plan_names_it_for_changes(question, told):
    guidance = plan_query(question).guidance
    assert any("calc_change" in text for text in guidance) is told
