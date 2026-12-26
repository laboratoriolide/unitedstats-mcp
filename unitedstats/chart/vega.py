"""Draws the points as a Vega-Lite chart that no one needs to correct.

The colors are the blue, vermilion and green of Okabe and Ito, which people with any
common color blindness can tell apart. Only three pass for lines that cross, so more
series get a panel each.
"""

import textwrap
from collections import Counter
from datetime import date, timedelta
from itertools import pairwise
from typing import Any, Literal

from unitedstats.answer_check.periods import parts
from unitedstats.chart.points import INCOMPLETE, NOT_ALL_ADDED, Drawing, Point, start
from unitedstats.core.errors import InvalidInput

Spec = dict[str, Any]
Form = Literal["line", "one panel for each series", "ranked bars"]

SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"
COLORS = ("#0072B2", "#D55E00", "#009E73")
INK, SOFT, GRID, AXIS = "#1a1a1a", "#555555", "#e6e6e6", "#8c8c8c"
MAX_PANELS = 12
MAX_BARS = 60
MAX_POINTS = 1_000
WIDTH, HEIGHT = 640, 320
PANEL_HEIGHT = 130
# Columns of panels, by the letters of the longest name, and the width of each.
PANELS = ((26, 3, 190), (99, 2, 295))
BAR_STEP = 20
# With more points than this in a line, a mark on each one hides the line.
FEW_POINTS = 40
# Two names at the ends of lines need this many pixels between them.
LABEL_GAP = 18
MONTHS_APART = {"A": 12, "F": 12, "R": 12, "H": 6, "Q": 3, "FQ": 3, "M": 1}
AXIS_TITLES = {"F": "Fiscal year", "FQ": "Fiscal quarter", "R": "Last year of the span"}
MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
)  # fmt: skip


def say_period(period: str) -> str:
    """'2026-11' -> 'November 2026'."""
    if " " in period:
        return period
    year, kind, number = parts(period)
    if kind == "M":
        return f"{MONTH_NAMES[number - 1]} {year}"
    if kind == "D":
        return f"{MONTH_NAMES[number // 100 - 1]} {number % 100}, {year}"
    if kind == "F":
        return f"fiscal year {year}"
    if kind == "Q":
        return f"quarter {number} of {year}"
    return period


def _shortened(drawing: Drawing) -> bool:
    """Whether to write 40.9T for a figure in single dollars or people."""
    units = drawing.units.lower()
    scaled = any(word in units for word in ("thousand", "million", "billion"))
    values = [abs(p.value) for p in drawing.points if p.value is not None]
    return not scaled and max(values) >= 1e6


def _writer(drawing: Drawing, short: bool) -> Any:
    """How to write a value next to its mark. The tooltip has all its digits."""
    values = [p.value for p in drawing.points if p.value is not None]
    largest = max(map(abs, values))
    # As many decimals as the agency gives, up to two.
    given = next(
        n for n in (0, 1, 2) if n == 2 or all(round(v, n) == v for v in values)
    )
    digits = 0 if largest >= 1_000 else given

    def write(value: float) -> str:
        if short:
            for size, letter in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
                if abs(value) >= size:
                    return f"{value / size:,.1f}{letter}"
        return f"{value:,.{digits}f}"

    return write


def _axis_numbers(short: bool) -> Spec:
    if short:
        return {"labelExpr": "replace(format(datum.value, '~s'), 'G', 'B')"}
    return {"format": ",~f"}


def _wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(text, width, break_on_hyphens=False, break_long_words=False)


def _title(drawing: Drawing, periods: str, columns: int) -> Spec:
    pieces = [text.rstrip(".") for text in [*drawing.about, periods] if text]
    about = ". ".join(text[:1].upper() + text[1:] for text in pieces)
    return {
        "text": _wrap(drawing.title, columns * 2 // 3),
        "subtitle": _wrap(about, columns * 6 // 7),
    }


def _caption(drawing: Drawing, sources: list[str], width: int) -> Spec:
    lines = []
    columns = width * 10 // 57
    for text in [*drawing.notes, *sources]:
        lines += _wrap(text, columns)
    return {
        "data": {"values": [{}]},
        "width": width,
        "height": len(lines) * 14,
        "view": {"stroke": None},
        "mark": {
            "type": "text",
            "align": "left",
            "baseline": "top",
            "fontSize": 11,
            "lineHeight": 14,
            "color": SOFT,
            "text": lines,
        },
        "encoding": {"x": {"value": 0}, "y": {"value": 0}},
    }


def _record(point: Point, several: bool, dated: bool) -> Spec:
    """One row of the chart's data. It leaves out what the point does not have."""
    record: Spec = {"period": point.period} if point.period else {}
    if dated:
        record["start"] = start(point.period).isoformat()
    if several:
        record["series"] = point.series
    record["value"] = point.value
    if point.low is not None:
        record |= {"low": round(point.low, 6), "high": round(point.high or 0, 6)}
    if point.status:
        record["status"] = point.status
    return record


def _tooltip(drawing: Drawing, several: bool) -> list[Spec]:
    shown = [{"field": "series", "type": "nominal", "title": "Series"}] * several
    if drawing.kind:
        shown.append({"field": "period", "type": "nominal", "title": "Period"})
    number = {"type": "quantitative", "format": ",~f"}
    shown.append({"field": "value", "title": drawing.units, **number})
    if drawing.interval:
        shown.append({"field": "low", "title": "Interval from", **number})
        shown.append({"field": "high", "title": "Interval to", **number})
    if any(point.status for point in drawing.points):
        shown.append({"field": "status", "type": "nominal", "title": "Note"})
    return shown


def _marked(points: list[Point], shape: str) -> list[str]:
    kinds = sorted({p.status for p in points if p.status and p.value is not None})
    return [f"{shape}: {'; '.join(kinds)}."] if kinds else []


# Lines


def _is_gap(first: date, second: date, kind: str, usual: int) -> bool:
    if kind == "D":
        # Weekends and holidays are not gaps.
        return (second - first).days > max(6, usual * 3 // 2)
    return _months(first, second) > usual


def _months(first: date, second: date) -> int:
    return (second.year - first.year) * 12 + second.month - first.month


def _usual_step(dates: list[date], kind: str) -> int | None:
    """Days or months between most periods, or None if they follow no rhythm."""
    pairs = list(pairwise(dates))
    if kind == "D":
        apart = sorted((b - a).days for a, b in pairs)
        return apart[len(apart) // 2]
    step, times = Counter(_months(a, b) for a, b in pairs).most_common(1)[0]
    return step if times >= 0.75 * len(pairs) else None


def _line_records(points: list[Point], drawing: Drawing, several: bool) -> list[Spec]:
    """The rows of one series, with an empty one wherever the line must stop."""
    points = sorted(points, key=lambda p: start(p.period))
    dates = [start(p.period) for p in points]
    usual = _usual_step(dates, drawing.kind) if len(points) > 2 else None
    apart = _stops(points)
    records: list[Spec] = []
    for i, point in enumerate(points):
        if i and (
            (usual and _is_gap(dates[i - 1], dates[i], drawing.kind, usual)) or apart[i]
        ):
            day = (dates[i] - timedelta(days=1)).isoformat()
            stop: Spec = {"start": day, "value": None}
            records.append(stop | {"series": point.series} if several else stop)
        records.append(_record(point, several, dated=True))
    shown = [record["value"] is not None for record in records]
    for i, record in enumerate(records):
        around = shown[i - 1 : i] + shown[i + 1 : i + 2]
        # A figure between two gaps has no line, so it needs a mark to be seen.
        if shown[i] and (len(points) <= FEW_POINTS or not any(around)):
            record["dot"] = True
    return records


def _stops(points: list[Point]) -> list[bool]:
    """Where the line must not join a point to the one before it, because one of them
    holds less than the other."""
    partial = [point.status in (INCOMPLETE, NOT_ALL_ADDED) for point in points]
    return [i > 0 and (partial[i] or partial[i - 1]) for i in range(len(points))]


def _time_axis(drawing: Drawing, width: int) -> Spec:
    first, last = start(drawing.periods[0]), start(drawing.periods[-1])
    years = _months(first, last) / 12
    most = max(2, width // 70)
    axis: Spec = {
        "title": AXIS_TITLES.get(drawing.kind),
        "grid": False,
        "labelFlush": False,
    }
    if MONTHS_APART.get(drawing.kind) == 12 or years > most / 4:
        step = next((s for s in (1, 2, 5, 10, 20, 50) if years / s <= most), 100)
        axis |= {"format": "%Y", "tickCount": {"interval": "year", "step": step}}
    elif years * 12 > 2:
        step = next(s for s in (1, 3, 6, 12) if years * 12 / s <= most or s == 12)
        axis["tickCount"] = {"interval": "month", "step": step}
        axis["labelExpr"] = (
            "utcmonth(datum.value) == 0 ? utcFormat(datum.value, '%b %Y') : "
            "utcFormat(datum.value, '%b')"
        )
        if first.year == last.year or _months(first, last) < 12:
            axis["labelExpr"] = "utcFormat(datum.value, '%b %Y')"
    else:
        axis |= {"format": "%b %-d", "tickCount": most // 2}
    return axis


def _value_scale(drawing: Drawing) -> tuple[Spec, list[float]]:
    """The scale, with zero unless the figures are far from it, and its ends."""
    values = [
        value
        for point in drawing.points
        for value in (point.value, point.low, point.high)
        if value is not None
    ]
    low, high = min(values), max(values)
    zero = low <= 0 <= high or low > 0 and low <= high / 2 or high < 0 <= high - low / 2
    ends = [min(low, 0), max(high, 0)] if zero else [low, high]
    return {"zero": zero, "nice": True}, ends


def _ends_apart(drawing: Drawing, ends: list[float]) -> bool:
    """Whether the lines end far enough from each other to write their names there."""
    newest = drawing.periods[-1]
    last = sorted(
        p.value for p in drawing.points if p.period == newest and p.value is not None
    )
    pixel = (ends[1] - ends[0] or 1) / HEIGHT
    gaps = [b - a for a, b in pairwise(last)]
    names = max(map(len, drawing.series))
    return (
        len(last) == len(drawing.series)
        and names <= 30
        and all(gap >= LABEL_GAP * pixel for gap in gaps)
    )


def _few(drawing: Drawing) -> bool:
    longest = max(Counter(p.series for p in drawing.points).values())
    return longest <= FEW_POINTS


def _line_layers(
    drawing: Drawing, several: bool, color: Spec, y_axis: Spec
) -> list[Spec]:
    has_value = {"filter": "isValid(datum.value)"}
    layers: list[Spec] = []
    low = {"field": "low", "type": "quantitative", **y_axis}
    ends_on_y = {"y": low, "y2": {"field": "high"}}
    # The bands go under all the lines, so the first layer brings the axis.
    if drawing.interval:
        few = _few(drawing)
        mark = {"type": "rule", "opacity": 0.55, "strokeWidth": 2}
        band = {"type": "area", "opacity": 0.18}
        layers.append(
            {
                "transform": [{"filter": "isValid(datum.low)"}] if few else [],
                "mark": mark if few else band,
                "encoding": ends_on_y | color,
            }
        )
    value = {"field": "value", "type": "quantitative", **y_axis}
    line = {"type": "line", "strokeWidth": 2, "strokeJoin": "round"}
    layers.append({"mark": line, "encoding": {"y": value, **color}})
    # The last layer takes the pointer: a point one can hit without aiming.
    final = {"type": "point", "filled": True, "size": 45, "opacity": 1}
    hollow = {"type": "point", "filled": False, "fill": "white", "size": 55}
    hollow |= {"strokeWidth": 2, "opacity": 1}
    hover = {"type": "point", "filled": True, "size": 200, "opacity": 0}
    marks: list[tuple[str, Spec, Spec]] = [("datum.dot && !datum.status", final, color)]
    if any(point.status for point in drawing.points):
        marks.append(("isValid(datum.status)", hollow, color))
    marks.append(("true", hover, {"tooltip": _tooltip(drawing, several)}))
    for test, mark, more in marks:
        layers.append(
            {
                "transform": [has_value, {"filter": test}],
                "mark": mark,
                "encoding": {"y": {"field": "value", "type": "quantitative"}} | more,
            }
        )
    return layers


def _end_labels(drawing: Drawing, several: bool, short: bool) -> Spec:
    """The name of each line at its end, or the last value of a single one."""
    write = _writer(drawing, short)
    last = {
        p.series: p
        for p in sorted(drawing.points, key=lambda p: start(p.period))
        if p.value is not None
    }
    values = [
        {
            "start": start(p.period).isoformat(),
            "value": p.value,
            "label": p.series if several else write(p.value or 0),
        }
        for p in last.values()
    ]
    return {
        "data": {"values": values},
        "mark": {
            "type": "text",
            "align": "left",
            "dx": 9,
            "fontSize": 12,
            "color": INK,
        },
        "encoding": {
            "y": {"field": "value", "type": "quantitative"},
            "text": {"field": "label", "type": "nominal"},
        },
    }


def draw_lines(drawing: Drawing) -> tuple[Form, Spec, int]:
    """The form, the chart without its title, and its width."""
    names = drawing.series
    several, panels = len(names) > 1, len(names) > len(COLORS)
    if len(names) > MAX_PANELS:
        raise InvalidInput(
            f"A line chart holds up to {MAX_PANELS} series, and the answer has "
            f"{len(names)}. Ask for fewer, or use chart 'bar' to rank them in the "
            "newest period."
        )
    longest = max(map(len, names))
    columns, width = 1, WIDTH
    if panels:
        columns, width = next(p[1:] for p in PANELS if longest <= p[0] or p[0] == 99)
    short = _shortened(drawing)
    scale, ends = _value_scale(drawing)
    if not scale["zero"]:
        drawing.notes.append("The vertical axis does not start at zero.")
    drawing.notes += _marked(drawing.points, "Hollow points")
    if drawing.interval:
        mark = "Bars" if _few(drawing) else "Bands"
        drawing.notes.append(f"{mark} around the line: {drawing.interval}.")
        without = [
            name
            for name in names
            if all(p.low is None for p in drawing.points if p.series == name)
        ]
        if without:
            drawing.notes.append(f"No margin of error for: {'; '.join(without)}.")
    records = [
        record
        for name in names
        for record in _line_records(
            [p for p in drawing.points if p.series == name], drawing, several
        )
    ]
    if any(record["value"] is None for record in records):
        drawing.notes.append(
            "The line stops where a figure is missing or does not compare."
        )

    color: Spec = {}
    labels: list[Spec] = []
    if not several or panels:
        # One color, for the marks that take it from the encoding.
        color = {"color": {"value": COLORS[0]}}
        labels = [] if panels else [_end_labels(drawing, several, short)]
    else:
        apart = _ends_apart(drawing, ends)
        labels = [_end_labels(drawing, several, short)] if apart else []
        legend: Spec = {"orient": "top", "title": None, "symbolType": "stroke"}
        legend |= {
            "symbolStrokeWidth": 3,
            "symbolOpacity": 1,
            "labelLimit": 300,
            "labelFontSize": 12,
        }
        color = {
            "color": {
                "field": "series",
                "type": "nominal",
                "scale": {"domain": names, "range": list(COLORS[: len(names)])},
                "legend": None if apart else legend,
            }
        }
    y_axis = {
        "scale": scale,
        "axis": {
            "title": _wrap(drawing.units, 24 if panels else 48),
            "gridColor": {
                "condition": {"test": "datum.value === 0", "value": AXIS},
                "value": GRID,
            },
            **_axis_numbers(short),
            **({"tickCount": 4} if panels else {}),
        },
    }
    x = {
        "field": "start",
        "type": "temporal",
        "scale": {"type": "utc"},
        "axis": _time_axis(drawing, width),
    }
    view: Spec = {
        "width": width,
        "height": PANEL_HEIGHT if panels else HEIGHT,
        "encoding": {"x": x},
        "layer": _line_layers(drawing, several, color, y_axis) + labels,
    }
    if not panels:
        return "line", {"data": {"values": records}, **view}, WIDTH
    facet: Spec = {"field": "series", "type": "nominal", "sort": names}
    facet["header"] = {"title": None, "labelFontSize": 12, "labelFontWeight": "bold"}
    facet["header"] |= {"labelLimit": width}
    chart = {
        "data": {"values": records},
        "facet": facet,
        "columns": columns,
        "spec": view,
        # Otherwise only the last row says which years these are.
        "resolve": {"axis": {"x": "independent"}},
    }
    return "one panel for each series", chart, WIDTH


# Bars


def newest_full(drawing: Drawing) -> str:
    """The newest period with figures, before one that is not over."""
    usable = [p for p in drawing.points if p.value is not None]
    full = [p for p in usable if p.status != INCOMPLETE] or usable
    return max((p.period for p in full), key=start)


def draw_bars(drawing: Drawing) -> tuple[Form, Spec, int]:
    names = drawing.series
    if len(names) < 2:
        raise InvalidInput(
            "Bars compare places or groups, and the answer has one. Ask for more of "
            "them, or use chart 'line' for more periods."
        )
    if len(names) > MAX_BARS:
        raise InvalidInput(
            f"The answer has {len(names)} places or groups, and a chart holds "
            f"{MAX_BARS} bars. Ask the tool for the first ones only."
        )
    points = {point.series: point for point in drawing.points}
    values = [p.value for p in points.values() if p.value is not None]
    # A tool asked for the lowest first gives them so.
    rising = len(values) > 1 and values == sorted(values) and values[0] != values[-1]
    ranked = sorted(
        points.values(),
        key=lambda p: (p.value is None, (p.value or 0) * (1 if rising else -1)),
    )
    short = _shortened(drawing)
    write = _writer(drawing, short)
    records = []
    for point in ranked:
        record = _record(point, several=True, dated=False)
        missing = point.value is None
        record["label"] = "no figure" if missing else write(point.value or 0)
        # The number goes past the end of the bar, and past its margin of error.
        value = point.value or 0
        edges = [0.0, value, point.low or 0, point.high or 0]
        record["edge"] = round(min(edges) if value < 0 else max(edges), 6)
        records.append(record)
    drawing.notes += _marked(ranked, "Pale bars")
    if drawing.interval:
        drawing.notes.append(f"Lines at the end of the bars: {drawing.interval}.")
    if drawing.of and drawing.of > len(ranked):
        drawing.notes.append(f"Shows {len(ranked)} of {drawing.of:,}.")

    negative = any(record["edge"] < 0 for record in records)
    y = {
        "field": "series",
        "type": "nominal",
        "sort": [point.series for point in ranked],
        "axis": {"title": None, "labelLimit": 280, "ticks": False, "domain": False},
    }
    value_axis = {
        "field": "value",
        "type": "quantitative",
        # Room for the numbers to the left of negative bars.
        "scale": {"zero": True, **({"padding": 60} if negative else {})},
        "axis": {
            "labelFlush": False,
            "title": _wrap(drawing.units, 80),
            "gridColor": {
                "condition": {"test": "datum.value === 0", "value": AXIS},
                "value": GRID,
            },
            **_axis_numbers(short),
        },
    }
    bar: Spec = {"type": "bar", "color": COLORS[0], "height": 14}
    if not negative:
        # Vega rounds the wrong end of a bar that goes left.
        bar["cornerRadiusEnd"] = 3
    pale = {"condition": {"test": "isValid(datum.status)", "value": 0.45}, "value": 1}
    layers: list[Spec] = [
        {
            "mark": bar,
            "encoding": {
                "x": value_axis,
                "opacity": pale,
                "tooltip": _tooltip(drawing, several=True),
            },
        }
    ]
    if drawing.interval:
        layers.append(
            {
                "transform": [{"filter": "isValid(datum.low)"}],
                "mark": {"type": "rule", "strokeWidth": 1.5, "color": INK},
                "encoding": {
                    "x": {"field": "low", "type": "quantitative"},
                    "x2": {"field": "high"},
                },
            }
        )
    for test, align, dx in (("< 0", "right", -5), (">= 0", "left", 5)):
        if negative or test == ">= 0":
            text = {"type": "text", "align": align, "dx": dx, "fontSize": 11}
            layers.append(
                {
                    "transform": [{"filter": f"datum.edge {test}"}],
                    "mark": text | {"color": SOFT},
                    "encoding": {
                        "x": {"field": "edge", "type": "quantitative"},
                        "text": {"field": "label", "type": "nominal"},
                    },
                }
            )
    width = WIDTH - 140
    chart = {
        "data": {"values": records},
        "width": width,
        "height": len(ranked) * BAR_STEP,
        "encoding": {"y": y},
        "layer": layers,
    }
    return "ranked bars", chart, width


# The whole chart


def _sources(citations: list[str], notices: list[str]) -> list[str]:
    shown = [c if c.startswith("Source") else f"Source: {c}" for c in citations[:3]]
    if len(citations) > 3:
        shown.append(
            f"And {len(citations) - 3} more sources, which came with the chart."
        )
    # Some citations already hold the notice.
    return [*shown, *(n for n in notices if not any(n in text for text in shown))]


def build(
    drawing: Drawing, chart: str, citations: list[str], notices: list[str], made: Spec
) -> tuple[Form, Spec]:
    periods = drawing.periods
    if chart == "bar":
        newest = newest_full(drawing)
        if len(periods) > 1:
            drawing.notes.append(
                f"Shows {say_period(newest)}, of {len(periods)} periods in the answer."
            )
        kept = {p.series: p for p in drawing.points if p.period == newest}
        drawing = drawing.keep(
            [kept.get(s) or Point(s, newest, None) for s in drawing.series]
        )
        form, body, width = draw_bars(drawing)
        span = say_period(newest) if newest else ""
    else:
        form, body, width = draw_lines(drawing)
        span = f"{say_period(periods[0])} to {say_period(periods[-1])}"
    title = _title(drawing, span, WIDTH // 6)
    names = drawing.series
    alt = f"Chart ({form}) of {drawing.title}, {span}, in {drawing.units}."
    if len(names) > 1:
        alt += f" Series: {'; '.join(names[:MAX_PANELS])}"
        alt += (
            f" and {len(names) - MAX_PANELS} more." if len(names) > MAX_PANELS else "."
        )
    spec = {
        "$schema": SCHEMA,
        "description": alt,
        "title": title,
        "background": "white",
        "padding": 16,
        "vconcat": [body, _caption(drawing, _sources(citations, notices), width)],
        "spacing": 14,
        "config": CONFIG,
        "usermeta": made | {"citations": citations},
    }
    return form, spec


CONFIG: Spec = {
    "font": "system-ui, 'Segoe UI', Helvetica, Arial, sans-serif",
    "view": {"stroke": None},
    "title": {
        "anchor": "start",
        "fontSize": 17,
        "fontWeight": 600,
        "color": INK,
        "subtitleFontSize": 13,
        "subtitleColor": SOFT,
        "subtitlePadding": 6,
        "offset": 14,
    },
    "axis": {
        "labelColor": SOFT,
        "labelFontSize": 11,
        "titleColor": SOFT,
        "titleFontSize": 12,
        "titleFontWeight": "normal",
        "titlePadding": 10,
        "gridColor": GRID,
        "domainColor": AXIS,
        "tickColor": AXIS,
    },
}
