"""How much figures changed between two periods, and which changed or are highest."""

import re
from datetime import date
from decimal import Decimal
from typing import Literal, NamedTuple

from fastmcp.tools import tool

from unitedstats.answer_check.periods import PER_YEAR, is_real, parts, period_end
from unitedstats.answer_check.units import DOLLARS, INDEX, PERCENT, POINTS, kind_of
from unitedstats.calc.schemas import (
    ChangedFigure,
    ChangeInput,
    ChangeResult,
    SurveyEstimate,
)
from unitedstats.calc.survey import divide
from unitedstats.calc.tools import CRITICAL, METHOD, Confidence, calc_difference_test
from unitedstats.census.acs import CODES, CONTROLLED, OPEN_ENDED
from unitedstats.core.arguments import rows_to_keep
from unitedstats.core.errors import InvalidInput

RankBy = Literal["level", "change", "percent_change"]
MAX_FIGURES = 60
SHARE = re.compile(r"\s*(share|proportion|fraction)s?\b", re.IGNORECASE)
BASIS_POINTS = re.compile(r"\bbasis points?\b|\bbps?\b", re.IGNORECASE)
# Dollars that already have the prices of one period.
CONSTANT = re.compile(
    r"\breal\b(?! estate)|\bconstant\b|\bchained\b|dollars of [a-z ]{0,15}(19|20)\d\d"
    r"|(?<!not )\badjusted for inflation|(?<!not )\binflation-adjusted"
    r"|\b(19|20)\d\d(-\d\d)? (U\.?S\.? )?(dollars|cents)",
    re.IGNORECASE,
)
ADJUSTED = re.compile(r"\b(not )?seasonally adjusted", re.IGNORECASE)
MISSING_CODES = {*CODES, CONTROLLED, OPEN_ENDED}

CHANGE = "change = last - first"
AS_PERCENT = "percent change = 100 × (last - first) / first"
GROWTH = "average annual growth = 100 × ((last / first)^(1 / years) - 1)"
PERCENT_MARGIN = (
    "margin of the percent change = 100 × sqrt(MOE_last² + (last / first)² × "
    "MOE_first²) / first"
)


class Unit(NamedTuple):
    change: str  # the unit of a change
    times: int  # 100 for a share written from 0 to 1
    is_rate: bool


class Span(NamedTuple):
    years: float | None  # None if the periods are not of the same length
    annual: bool  # whether growth may be given per year
    overlap: bool
    warnings: list[str]


def _read_unit(unit: str) -> Unit:
    kind = kind_of(unit)
    if BASIS_POINTS.search(unit):
        return Unit("basis points", 1, True)
    if kind in (PERCENT, POINTS):
        return Unit(POINTS, 1, True)
    if kind is None and SHARE.match(unit):
        return Unit(POINTS, 100, True)
    if re.fullmatch(r"(rates?)?", unit.strip(), re.IGNORECASE):
        raise InvalidInput(
            "Say the unit as the source writes it: 'percent', 'deaths per 100,000 "
            "people', 'thousand jobs', 'dollars'. The change of a percent is in "
            "percentage points, and of the others in percent."
        )
    return Unit("index points" if kind == INDEX else unit, 1, False)


def _check_period(period: str) -> str:
    if not is_real(period.strip()):
        raise InvalidInput(
            f"{period!r} is not a period. Write '2026-11', '2026-Q3', '2026', "
            "'FY2026', '2020-2024' or a day such as '2026-11-30'."
        )
    return period.strip()


def _share_years(first: str, last: str) -> bool:
    """Whether they hold the same years, as 5-year estimates in a row do."""
    start, end = parts(first), parts(last)
    # IRS writes 2023-2024 for the move from one year to the next.
    if not any(p.kind == "R" and p.number > 1 for p in (start, end)):
        return False
    return end.year - (end.number if end.kind == "R" else 0) <= start.year


def _day(year: int, number: int) -> date:
    return date(year, number // 100, number % 100)


def _length(years: float) -> str:
    months = years * 12
    if abs(months - round(months)) > 1e-6:
        return f"{years:.2f} years"
    if years < 1:
        return f"{round(months)} month{'s' if round(months) > 1 else ''}"
    return f"{round(years)} years" if years == round(years) else f"{years:.2f} years"


def _span(first: str, last: str, adjusted: bool | None) -> Span:
    """How far apart the periods are, and what that does to a change between them."""
    start, end = parts(first), parts(last)
    warnings = []
    overlap = _share_years(first, last)
    if overlap:
        warnings.append(
            f"{first} and {last} share years, so both figures come in part from the "
            "same answers. The change was not tested. Compare periods that share none."
        )
    same_length = start.kind != "R" or start.number == end.number
    if start.kind != end.kind or not same_length:
        if period_end(first) > period_end(last):
            raise InvalidInput("The first period must be the earlier one.")
        warnings.append(
            f"{first} and {last} are periods of different kinds or lengths, so part of "
            "the change may come from that. Compare two alike if the source has them."
        )
        return Span(None, False, overlap, warnings)

    if start.kind == "D":
        one, other = _day(*start[::2]), _day(*end[::2])
        years = (other - one).days / 365.25
        if one.replace(year=2000) == other.replace(year=2000):
            years = float(end.year - start.year)
    elif start.kind == "R":
        years = float(end.year - start.year)
    else:
        a_year = PER_YEAR[start.kind]
        years = ((end.year - start.year) * a_year + end.number - start.number) / a_year
    if years <= 0:
        raise InvalidInput(
            "The first period must be the earlier one. To compare two places in one "
            "period, use calc_difference_test, or rank_by='level' to put them in order."
        )

    month = 100 if start.kind == "D" else 1
    other_season = start.kind in "MQHD" and start.number // month != end.number // month
    if other_season and adjusted is False:
        warnings.append(
            f"The figures are not seasonally adjusted, and {first} and {last} are "
            "different times of the year, so the change mixes the season with the "
            "trend. Use the adjusted series, or the same time of an earlier year."
        )
    elif other_season and adjusted is None and start.kind != "D":
        warnings.append(
            "Say in seasonally_adjusted whether the figures are. If they are not, the "
            f"change from {first} to {last} mixes the season with the trend."
        )
    annual = years >= 1 or (start.kind in "MQH" and adjusted is not False)
    if annual and years < 1:
        warnings.append(
            f"The periods are {_length(years)} apart, so annual_growth_percent is an "
            "annual rate: the growth of a whole year at the same pace. Write 'at an "
            "annual rate', not that it grew so much in a year. So short a stretch "
            "can be far from the trend."
        )
    elif annual and years != round(years):
        warnings.append(
            f"The periods are {_length(years)} apart, not a whole number of years. The "
            "average annual growth uses that length."
        )
    return Span(years, annual, overlap, warnings)


def _check_figures(figures: list[ChangeInput], unit: Unit, has_first: bool) -> None:
    if not 1 <= len(figures) <= MAX_FIGURES:
        raise InvalidInput(f"Give 1 to {MAX_FIGURES} figures, not {len(figures)}.")
    seen = set()
    for given in figures:
        name = given.name.strip().casefold()
        if name in seen:
            raise InvalidInput(f"{given.name!r} is there twice. Give each name once.")
        seen.add(name)
        margins = (given.first_margin_of_error, given.last_margin_of_error)
        for number in (given.first, given.last, *margins):
            if number is None:
                continue
            if number and not 1e-12 < abs(number) < 1e18:  # also refuses NaN
                raise InvalidInput(f"{given.name}: {number} is not a usable number.")
            if number in MISSING_CODES:
                raise InvalidInput(
                    f"{given.name}: {number:.0f} is a code of the Census Bureau, not a "
                    "number. Read its meaning, and leave a missing figure null."
                )
        if any(margin is not None and margin < 0 for margin in margins):
            raise InvalidInput(f"{given.name}: a margin of error cannot be negative.")
        if not has_first and (given.first is not None or margins[0] is not None):
            raise InvalidInput("Give first_period, the period of the first figures.")
        values = [v for v in (given.first, given.last) if v is not None]
        if unit.times == 100 and any(not 0 <= value <= 1 for value in values):
            raise InvalidInput(
                f"{given.name}: a share goes from 0 to 1. If the figure is a percent, "
                "write unit='percent'."
            )


def _exact(value: float) -> Decimal:
    """5.1 - 4.9 is 0.2 this way, not 0.1999..., so that ties are seen."""
    return Decimal(repr(float(value)))


def _measure(
    given: ChangeInput,
    unit: Unit,
    first_period: str | None,
    last_period: str,
    span: Span | None,
    levels: tuple[Confidence, Confidence],
) -> ChangedFigure:
    result = ChangedFigure(**given.model_dump())
    missing = [
        period
        for period, value in ((first_period, given.first), (last_period, given.last))
        if period and value is None
    ]
    if missing:
        result.note = f"No figure for {' or '.join(missing)}. Missing is not zero."
    if given.first is None or given.last is None or span is None:
        return result

    first, last = _exact(given.first) * unit.times, _exact(given.last) * unit.times
    result.change = float(last - first)
    before, now = given.first_margin_of_error, given.last_margin_of_error
    tested = before is not None and now is not None and (before or now)
    if tested and not span.overlap:
        assert before is not None and now is not None
        test = calc_difference_test(
            float(first), before * unit.times, float(last), now * unit.times, *levels
        )
        result.change_margin_of_error = test.margin_of_error
        result.significant, result.conclusion = test.significant, test.conclusion
    elif (before is None) != (now is None):
        result.note = "Only one margin of error, so the change was not tested."
    if unit.is_rate:
        return result

    if first <= 0 or last < 0:
        base = "zero" if first == 0 else "negative"
        result.note = " ".join(
            [
                *([result.note] if result.note else []),
                (
                    f"No percent change: the first figure is {base}."
                    if first <= 0
                    else "No percent change: the figure went from positive to negative."
                ),
                "Give the two figures and the change in units.",
            ]
        )
        return result
    result.percent_change = float(100 * (last - first) / first)
    if result.change_margin_of_error is not None:
        ratio, _ = divide(
            SurveyEstimate(estimate=given.last, margin_of_error=now),
            SurveyEstimate(estimate=given.first, margin_of_error=before),
            part=False,
        )
        assert ratio.margin_of_error is not None
        chosen, given_at = levels
        result.percent_change_margin_of_error = (
            100 * ratio.margin_of_error * CRITICAL[chosen] / CRITICAL[given_at]
        )
    if span.annual and span.years and last > 0:
        try:
            growth = 100 * (float(last / first) ** (1 / span.years) - 1)
        except OverflowError:
            return result
        result.annual_growth_percent = growth
    return result


def _rank(
    figures: list[ChangedFigure], rank_by: RankBy, lowest: bool, keep: int
) -> tuple[list[ChangedFigure], list[str]]:
    """The first ones, with those tied with the last of them, and who has no rank."""
    field = "last" if rank_by == "level" else rank_by
    valued = [(getattr(figure, field), figure) for figure in figures]
    left_out = [figure.name for value, figure in valued if value is None]
    ordered = sorted(
        ((value, figure) for value, figure in valued if value is not None),
        key=lambda pair: pair[0],
        reverse=not lowest,
    )
    values = [value for value, _ in ordered]
    for value, figure in ordered:
        figure.rank = values.index(value) + 1
        figure.tied = values.count(value) > 1
    return [f for _, f in ordered if f.rank and f.rank <= keep], left_out


def _notes(
    figures: list[ChangedFigure], unit: str, rate: Unit, ranked: bool, has_first: bool
) -> list[str]:
    notes = [
        (
            "This calculation is UnitedStats' own, with the numbers given to it. It did "
            "not read them from the agency: cite the source and period of each."
        )
    ]
    if has_first:
        notes.append(
            "It assumes that both figures are of one series with one definition. If "
            "one is preliminary, so is the change. If the agency publishes the change, "
            "use the agency's: it is worked out before rounding."
        )
    if has_first and rate.is_rate:
        notes.append(
            f"The figures are in {unit}, so the change is in {rate.change}. Do not "
            "write it as a percent: from 4 to 5 percent is a rise of 1 percentage "
            "point, not of 1 percent."
        )
    if has_first and kind_of(unit) == INDEX:
        notes.append(
            "Report an index's change in percent. Its points depend on the base year."
        )
    if has_first and any(
        value is not None and value < 0
        for figure in figures
        for value in (figure.first, figure.last)
        if not rate.is_rate
    ):
        notes.append(
            "Some figures are negative. Say in words whether the deficit or loss grew "
            "or shrank: a positive change makes a negative figure smaller."
        )
    margins = [f.last_margin_of_error for f in figures if f.last is not None]
    if ranked and any(margins):
        notes.append(
            "The order is that of the estimates. Two places next to each other may not "
            "really differ: test them with calc_difference_test before saying so."
        )
    if not any(margin is not None for margin in margins):
        notes.append(
            "If the figures come from a survey, give their margins of error too, to "
            "test the change."
            if has_first
            else "If the figures come from a survey, say their margins of error."
        )
    return notes


@tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def calc_change(
    figures: list[ChangeInput],
    unit: str,
    last_period: str,
    first_period: str | None = None,
    seasonally_adjusted: bool | None = None,
    rank_by: RankBy | None = None,
    top: int | None = None,
    lowest: bool = False,
    confidence_level: Confidence = 90,
    margins_confidence_level: Confidence = 90,
) -> ChangeResult:
    """Work out how much figures changed between two periods, and rank up to 60 of them.

    Give it figures you already have, for one place or item or for many, all in the same
    `unit` and periods. It returns the change in units, in percent and as compound
    average growth per year. For a percent or a share it gives percentage points
    instead. With margins of error it tests whether each change is significant. It
    says when a base of zero, the season or inflation spoils the comparison.

    Write `unit` as the source does ('percent', 'thousand jobs', 'dollars', 'index',
    'share' for 0 to 1), and periods as '2026-11', '2026-Q3', '2026', 'FY2026',
    '2026-11-30' or '2020-2024'. `rank_by` puts them in order, the highest first, or the
    lowest with `lowest`, and marks ties: it gives the first 10, or `top`. To rank by
    'level' only `last` and `last_period` are needed.
    Keywords: percent change, percentage points, growth rate, average annual growth,
    CAGR, annualized, how much did it rise or fall, difference between two years, rank,
    ranking, order from highest to lowest.
    """
    read_as = _read_unit(unit)
    last_period = _check_period(last_period)
    if first_period is not None:
        first_period = _check_period(first_period)
    elif rank_by != "level":
        raise InvalidInput(
            "Give first_period and the `first` figures, or rank_by='level' to put the "
            "figures of one period in order."
        )
    _check_figures(figures, read_as, first_period is not None)
    if seasonally_adjusted is None and (said := ADJUSTED.search(unit)):
        seasonally_adjusted = not said[1]
    keep = rows_to_keep(rank_by, top, lowest, RankBy)
    if rank_by == "percent_change" and read_as.is_rate:
        raise InvalidInput(
            f"The figures are in {unit}, so their change is in {read_as.change}. Use "
            "rank_by='change'."
        )

    span = (
        _span(first_period, last_period, seasonally_adjusted) if first_period else None
    )
    warnings = list(span.warnings) if span else []
    levels = (confidence_level, margins_confidence_level)
    rows = [
        _measure(given, read_as, first_period, last_period, span, levels)
        for given in figures
    ]
    if span and kind_of(unit) == DOLLARS and not CONSTANT.search(unit):
        warnings.append(
            "The figures are in dollars of each period, so the change includes "
            "inflation. Say so, or get the real change with calc_real_values."
        )
    formulas = [CHANGE] if span else []
    if any(row.percent_change is not None for row in rows):
        formulas.append(AS_PERCENT)
    if span and any(row.annual_growth_percent is not None for row in rows):
        formulas.append(f"{GROWTH}, with years = {span.years:.6g}")
    if any(row.percent_change_margin_of_error is not None for row in rows):
        formulas.append(PERCENT_MARGIN)
    shown = rows
    if rank_by:
        shown, left_out = _rank(rows, rank_by, lowest, keep)
        order = "lowest" if lowest else "highest"
        formulas.append(f"rank 1 is the {order} {rank_by.replace('_', ' ')}")
        if left_out:
            warnings.append(
                f"No rank, because there is nothing to rank by: {', '.join(left_out)}. "
                "Say they are left out."
            )
        if len(shown) + len(left_out) < len(rows):
            warnings.append(
                f"These are {len(shown)} of the {len(rows)} figures. Raise `top` for "
                "more."
            )
    unsure = [row.name for row in shown if row.significant is False]
    if unsure:
        warnings.append(
            f"Not statistically significant: {', '.join(unsure)}. Do not report these "
            "as a rise or a fall."
        )
    return ChangeResult(
        unit=unit,
        change_unit=read_as.change,
        first_period=first_period,
        last_period=last_period,
        years=span.years if span else None,
        confidence_level=confidence_level,
        ranked_by=rank_by,
        total=len(rows),
        figures=shown,
        formula="; ".join(formulas),
        notes=_notes(rows, unit, read_as, rank_by is not None, span is not None),
        warnings=warnings,
        method=METHOD if any(row.significant is not None for row in rows) else None,
    )
