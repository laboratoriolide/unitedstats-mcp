"""How the data score reads a figure out of the server's replies."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from benchmark.wide import Find, Row, one
from unitedstats.calc.tools import calc_difference_test


@dataclass(frozen=True)
class Reading:
    """The calls that answer a question, and where each part of the answer is.

    Written from the tools' descriptions and from replies to other questions. The plan
    has its own score, so these are the right calls even where the plan misses them.
    """

    calls: list[tuple[str, dict[str, Any]]]
    # The label of the figure in the key: words that give its unit in the reply, and
    # where the figure is. The period is part of the search, so another one is no match.
    figures: dict[str, tuple[str, Find]] = field(default_factory=dict)
    # The label of what the answer has to say, and what the server says about it.
    says: dict[str, Find] = field(default_factory=dict)
    # The label of a figure, and half the width of its interval.
    margins: dict[str, Find] = field(default_factory=dict)


def joined(how: Callable[..., Any], *finds: Find) -> Find:
    """A figure computed from several others, as the question asks."""
    return lambda found: how(*(find(found) for find in finds))


def less(new: Find, old: Find) -> Find:
    return joined(lambda a, b: a - b, new, old)


def percent_of(part: Find, whole: Find) -> Find:
    return joined(lambda a, b: 100 * a / b, part, whole)


def percent_change(new: Find, old: Find) -> Find:
    return joined(lambda a, b: 100 * (a / b - 1), new, old)


def verdict(new: Find, new_margin: Find, old: Find, old_margin: Find) -> Find:
    """The server's own test of two estimates with margins at 90 percent."""

    def test(a: float, a_margin: float, b: float, b_margin: float) -> str:
        reply = calc_difference_test(a, a_margin, b, b_margin)
        return "significant" if reply.significant else "not significant"

    return joined(test, new, new_margin, old, old_margin)


def text(find: Find, words: Callable[[Any], str]) -> Find:
    return joined(words, find)


def lowest(name: str, by: str, **where: Any) -> Find:
    return _extreme(name, by, -1, where)


def highest(name: str, by: str, **where: Any) -> Find:
    return _extreme(name, by, 1, where)


def _extreme(name: str, by: str, sign: int, where: dict[str, Any]) -> Find:
    def find(found: list[Row]) -> Any:
        rows = [
            row
            for row in found
            if name in row
            and row.get(by) is not None
            and all(row.get(key) == value for key, value in where.items())
        ]
        if len({row[name] for row in rows}) < 2:
            raise LookupError(f"nothing to rank by {by} for {where}")
        return max(rows, key=lambda row: sign * row[by])[name]

    return find


def half_width(low: str, high: str, **where: Any) -> Find:
    return joined(lambda a, b: (b - a) / 2, one(low, **where), one(high, **where))


def scaled(factor: float, find: Find) -> Find:
    return joined(lambda value: factor * value, find)


def nces_verdict(**where: Any) -> Find:
    """NCES's own test. It writes "lower" or "higher" only for a significant change."""
    return joined(
        lambda said: "significant" if said in ("lower", "higher") else said,
        one("verdict", **where),
    )


def anywhere(found: list[Row]) -> str:
    """The whole replies, notes and warnings too, for a definition."""
    return " ".join(row["whole"] for row in found if "whole" in row)


def around(pattern: str) -> Find:
    """The text within 100 characters of a pattern, wherever the replies have it."""
    return lambda found: " ".join(
        re.findall(f".{{0,100}}{pattern}.{{0,100}}", anywhere(found))
    )
