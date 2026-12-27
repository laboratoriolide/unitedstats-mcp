"""Reads the answer of a data tool into the points of a chart."""

import re
from calendar import monthrange
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, NamedTuple

from unitedstats.answer_check.periods import PER_YEAR, is_real, parts, period_end
from unitedstats.chart.shapes import FROM_ERROR, Z_95, Figure, Figures, Row, Shape
from unitedstats.core.errors import InvalidInput

INCOMPLETE = "incomplete period"
# CMS adds people to a month's count for a while, so the newest one is always lower.
NOT_ALL_ADDED = "preliminary, without the people added later"
# ACS names the newest year here, though each year's figures are in its own dollars.
ONE_YEARS_DOLLARS = re.compile(
    r" \(in \d{4} inflation-adjusted dollars\)", re.IGNORECASE
)
FISCAL_QUARTER = re.compile(r"FY(\d{4}) Q([1-4])")


@dataclass(frozen=True)
class Point:
    series: str
    period: str
    value: float | None
    low: float | None = None
    high: float | None = None
    status: str | None = None


@dataclass
class Drawing:
    """What a chart shows, before its form is chosen."""

    figure: str
    others: list[str]
    title: str
    about: list[str]
    units: str
    interval: str
    points: list[Point]
    kind: str  # of the periods, as in `parts`; empty if there are none
    of: int | None
    notes: list[str] = field(default_factory=list)

    @property
    def series(self) -> list[str]:
        return list(dict.fromkeys(point.series for point in self.points))

    @property
    def periods(self) -> list[str]:
        return sorted({point.period for point in self.points}, key=start)

    def keep(self, points: list[Point]) -> "Drawing":
        return replace(self, points=points)


class When(NamedTuple):
    first_day: date
    kind: str


def when(period: str) -> When:
    """Where a period goes on the time axis: the first day of it, or of the last year
    of a span. Fiscal years go by their number."""
    if quarter := FISCAL_QUARTER.fullmatch(period):
        year, number = int(quarter[1]), int(quarter[2])
        first = date(year, 3 * number - 5, 1) if number > 1 else date(year - 1, 10, 1)
        return When(first, "FQ")
    if not is_real(period):
        raise InvalidInput(
            f"The answer has a period, {period!r}, with no fixed length."
        )
    year, kind, number = parts(period)
    if kind == "D":
        return When(date.fromisoformat(period), kind)
    if kind == "R":
        return When(date(year, 1, 1), kind)
    return When(date(year, (number - 1) * 12 // PER_YEAR[kind] + 1, 1), kind)


def start(period: str) -> date:
    return when(period).first_day if period else date.min


def get(row: Row, path: str) -> Any:
    """'counts.removals' -> row['counts']['removals'], or None."""
    value: Any = row
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return value


def _number(row: Row, path: str) -> float | None:
    value = get(row, path) if path else None
    return value if isinstance(value, int | float) else None


def rows(data: Row, shape: Shape) -> Iterator[Row]:
    """One for each figure, with what the answer says about all of them."""
    whole = {k: v for k, v in data.items() if not isinstance(v, list | dict)}
    lines = {line["variable"]: line for line in data.get("variables", [])}
    outer, _, inner = shape.rows.partition(".")
    several_years = lines and len({entry["period"] for entry in data[outer]}) > 1
    for entry in data[outer]:
        for inside in entry[inner] if inner else [{}]:
            row = whole | entry | inside
            if lines:
                # ACS prints no unit, but its labels say when a line is in dollars.
                line = lines[row["variable"]]
                dollars = "dollar" in (line["label"] + line["title"]).lower()
                unit = "Dollars" if dollars else f"Estimate ({line['universe']})"
                label = line["label"]
                if several_years and ONE_YEARS_DOLLARS.search(label):
                    label = ONE_YEARS_DOLLARS.sub("", label)
                    unit = "Dollars of each year, not adjusted for inflation"
                row |= {"line": label, "line_unit": unit}
            if not shape.melt:
                yield row
                continue
            for kind, amount in entry[shape.melt].items():
                yield row | {"kind": kind, "amount": amount}


def status(row: Row, period: str) -> str | None:
    """Why a figure needs a mark. The tools use the same names for these columns."""
    months = row.get("months")
    short = months and (isinstance(months, str) or period[:2] == "FY" and months < 12)
    if short or row.get("complete") is False:
        return INCOMPLETE
    if through := row.get("through"):
        year, month, _ = period_end(period)
        if through < f"{year}-{month:02d}-{monthrange(year, month)[1]}":
            return INCOMPLETE
    if "days_with_aqi" in row and period == row["data_as_of"][:4]:
        return INCOMPLETE
    if row.get("forecast"):
        return "forecast"
    if row.get("use_with_caution"):
        return "few cases, use with caution"
    if row.get("report") == "preliminary":
        return NOT_ALL_ADDED
    return "preliminary" if row.get("preliminary") else None


def _census_error(row: Row) -> tuple[float | None, str]:
    """The margin of a Census indicator, and what it is. Each series names its own."""
    error, name = row.get("sampling_error"), row.get("sampling_error_is") or ""
    if error is None or row["value"] is None:
        return None, ""
    if re.search(r"\bCV\b|variation|relative", name, re.IGNORECASE):
        # A percent of the value.
        return Z_95 * error / 100 * abs(row["value"]), FROM_ERROR
    if re.search("standard error", name, re.IGNORECASE):
        return Z_95 * error, FROM_ERROR
    if re.search("confidence", name, re.IGNORECASE):
        return error, "confidence interval, as the Census Bureau gives it"
    return None, ""


def fill(template: str, source: Row) -> str:
    """The first of the templates whose words are all known, or nothing."""
    known = {
        key: value.replace("_", " ") if isinstance(value, str) else value
        for key, value in source.items()
        if value is not None
    }
    for one in template.split(" | "):
        try:
            return one.format_map(known)
        except (KeyError, TypeError):
            continue
    return ""


def tell_apart(labels: list[list[str]]) -> tuple[list[str], list[str]]:
    """What all the labels share, and what is left of each one."""
    shared = [part for part in labels[0] if all(part in label for label in labels)]
    if all(label == labels[0] for label in labels):
        return shared, [""] * len(labels)
    left = [
        ", ".join(part for part in label if part not in shared) or ", ".join(label)
        for label in labels
    ]
    return shared, left


def _same_start(titles: list[list[str]]) -> int:
    """How many words all the titles start with. A comma after one does not count."""
    bare = [[word.rstrip(",") for word in title] for title in titles]
    same = 0
    for words in zip(*bare, strict=False):
        if len(set(words)) > 1:
            break
        same += 1
    return same


def title_of(titles: list[str]) -> tuple[str, list[str]]:
    """One title for several series, and what tells each one apart.

    'Unemployment rate, Texas' and 'Unemployment rate, Ohio' give 'Unemployment rate',
    'Texas' and 'Ohio'.
    """
    unique = list(dict.fromkeys(titles))
    if len(unique) == 1:
        return unique[0], [""] * len(titles)
    words = [title.split() for title in unique]
    first = _same_start(words)
    ends_a_part = first and any(w[first - 1].endswith(",") for w in words)
    # One or two words in common, such as 'Average weekly', do not name a figure.
    if not (ends_a_part or first >= 4):
        return "; ".join(unique), titles
    rests = [title[first:] for title in words]
    last = _same_start([rest[::-1] for rest in rests])
    title = " ".join(words[0][:first]).rstrip(",")
    if last:
        title += f" \N{HORIZONTAL ELLIPSIS} {' '.join(rests[0][-last:])}"
    names = {
        whole: " ".join(rest[: len(rest) - last]).rstrip(",:") or whole
        for whole, rest in zip(unique, rests, strict=True)
    }
    return title, [names[whole] for whole in titles]


def choose(figures: Figures, asked: str | None, data: Row, arguments: Row) -> str:
    """The figure asked for, or the one the tool ranked by, or its main one."""
    if asked is not None:
        if asked in figures:
            return asked
        raise InvalidInput(
            f"This answer has no figure {asked[:80]!r}. It has: {', '.join(figures)}."
        )
    ranked = (arguments.get("rank_by"), arguments.get("measure"), data.get("ranked_by"))
    return next((name for name in ranked if name in figures), next(iter(figures)))


def _adjustment(kinds: set[Any]) -> str:
    if kinds == {True}:
        return "Seasonally adjusted"
    return "Not seasonally adjusted" if kinds == {False} else ""


def _point(row: Row, name: str, period: str, about: Figure) -> Point:
    value = _number(row, about.field)
    low, high = _number(row, about.low), _number(row, about.high)
    margin = _number(row, about.margin)
    if margin is None and "sampling_error" in row:
        margin, _ = _census_error(row)
    if value is not None and margin is not None:
        margin *= about.margin_times
        low, high = value - margin, value + margin
    if value is None:
        low = high = None
    mark = status(row, period)
    if mark == NOT_ALL_ADDED and about.field == "preliminary_total":
        # Every month of this column is the first report.
        mark = None
    return Point(name, period, value, low, high, mark)


def read(data: Row, shape: Shape, asked: str | None, arguments: Row) -> Drawing:
    figures = shape.figures if isinstance(shape.figures, dict) else shape.figures(data)
    chosen = choose(figures, asked, data, arguments)
    about = figures[chosen]
    found = [
        row
        for row in rows(data, shape)
        if not shape.split or row[shape.split] == chosen
    ]
    if not found:
        raise InvalidInput("The answer has no figures to draw.")

    named = "title" in shape.names
    others = [name for name in shape.names if name != "title"]
    shared, left = tell_apart(
        [[str(row[n]) for n in others if row.get(n) is not None] for row in found]
    )
    source = data | {"title": data.get("title") or data.get("series_id")}
    if named:
        # These answers name the figure in the title of each series.
        whole = [row.get("title") or row["series_id"] for row in found]
        source["title"], own = title_of(whole)
        left = [", ".join(filter(None, both)) for both in zip(own, left, strict=True)]
    adjusted = {row.get("seasonally_adjusted") for row in found}
    if {True, False} <= adjusted:
        words = {True: "seasonally adjusted", False: "not seasonally adjusted"}
        left = [
            ", ".join(filter(None, (name, words.get(row["seasonally_adjusted"]))))
            for name, row in zip(left, found, strict=True)
        ]
    title = fill(about.title, source)
    if len({row.get(shape.period) for row in found}) > 1:
        title = ONE_YEARS_DOLLARS.sub("", title)
    units = {fill(about.units, data | row) for row in found}
    if len(units) > 1:
        raise InvalidInput(
            f"The series have different units: {'; '.join(sorted(units)[:5])}. A chart "
            "has one scale. Ask for series with the same unit, or make one chart for "
            "each unit."
        )
    unit = units.pop()

    points = [
        _point(row, name, str(row.get(shape.period) or ""), about)
        for row, name in zip(found, left, strict=True)
    ]
    points = _without_old_tests(points, found)
    _check(points, chosen, figures)
    kinds = {when(point.period).kind for point in points if point.period}
    if len(kinds) > 1:
        raise InvalidInput(
            "The answer mixes periods of different lengths, such as months and years. "
            "Ask for one kind."
        )
    interval = about.interval or "; ".join(
        sorted({text for row in found if (text := _census_error(row)[1])})
    )
    # An ACS answer gives the name of its only line twice.
    shared = [part for part in shared if part != title]
    flat = [*shared, fill(shape.about, data), _adjustment(adjusted)]
    if data.get("provisional"):
        flat.append("Provisional: the agency may revise all of it")
    elif data.get("preliminary"):
        flat.append("Preliminary")
    has_range = any(point.low is not None for point in points)
    return Drawing(
        figure=chosen,
        others=[name for name in figures if name != chosen],
        title=title[:1].upper() + title[1:],
        about=[text[:1].upper() + text[1:] for text in flat if text],
        units=unit[:1].upper() + unit[1:],
        interval=interval if has_range else "",
        points=points,
        kind=kinds.pop() if kinds else "",
        of=data.get(shape.of) if shape.of else None,
    )


def _without_old_tests(points: list[Point], found: list[Row]) -> list[Point]:
    """Some years of NAEP have two scores. The one with accommodations goes on."""
    both = Counter((point.series, point.period) for point in points)
    return [
        point
        for point, row in zip(points, found, strict=True)
        if row.get("accommodations") is not False
        or both[point.series, point.period] == 1
    ]


def _check(points: list[Point], chosen: str, figures: Figures) -> None:
    (series, period), times = Counter((p.series, p.period) for p in points).most_common(
        1
    )[0]
    if times > 1:
        raise InvalidInput(
            f"The answer has {times} figures for {series or 'the series'}"
            f"{f' in {period}' if period else ''}, and a chart shows one. Ask the tool "
            "for one version or group."
        )
    if all(point.value is None for point in points):
        others = ", ".join(name for name in figures if name != chosen)
        raise InvalidInput(
            f"The agency publishes no {chosen} for what was asked."
            f"{f' The answer also has: {others}.' if others else ''}"
        )
