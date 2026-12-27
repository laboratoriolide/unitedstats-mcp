"""Results by class and by source, with the count and an interval beside each share."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from benchmark.exam.questions import Question


@dataclass(frozen=True)
class Result:
    question: Question
    # None: not asked, so it is counted apart.
    right: bool | None
    detail: str = ""
    # The tool did not answer, or the figure was not where the run looks for it.
    unread: bool = False
    # What a reply gives beside the answer: its period, its source.
    parts: dict[str, bool] = field(default_factory=dict)


def interval(right: int, asked: int) -> tuple[float, float]:
    """Wilson's 95 percent interval, in percent. It holds for small groups too."""
    z = 1.96
    share = right / asked
    middle = share + z**2 / (2 * asked)
    half = z * math.sqrt(share * (1 - share) / asked + z**2 / (4 * asked**2))
    scale = 100 / (1 + z**2 / asked)
    return max(0, (middle - half) * scale), min(100, (middle + half) * scale)


def share(right: int, asked: int) -> str:
    if not asked:
        return "0 of 0 | | "
    low, high = interval(right, asked)
    return f"{right} of {asked} | {100 * right / asked:.0f}% | {low:.0f} to {high:.0f}%"


def score(results: list[Result]) -> str:
    asked = [r for r in results if r.right is not None]
    return share(sum(bool(r.right) for r in asked), len(asked))


def report(title: str, results: list[Result], details: bool = True) -> str:
    """Markdown. Only questions with a verified answer count. The rest are counted."""
    counted = [r for r in results if r.question.verified]
    lines = [
        f"## {title}",
        "",
        "| Group | Right | Share | 95% interval |",
        "|---|---|---|---|",
        f"| All | {score(counted)} |",
    ]
    groups: list[Callable[[Question], str]] = [
        lambda q: q.kind.replace("_", " "),
        lambda q: q.source,
        lambda q: {"en": "English", "es": "Spanish"}[q.language],
    ]
    # The held-out part shows its total only: a small group would name the question.
    for group in groups if details else []:
        for name in sorted({group(r.question) for r in counted}):
            mine = [r for r in counted if group(r.question) == name]
            lines.append(f"| {name} | {score(mine)} |")
    for part in sorted({part for r in counted for part in r.parts}):
        given = [r.parts[part] for r in counted if part in r.parts]
        lines.append(f"| Gives: {part} | {share(sum(given), len(given))} |")
    waiting = sum(not r.question.verified for r in results)
    lines += ["", f"- Not counted, answer not verified twice: {waiting}"]
    for reason in sorted({r.detail for r in counted if r.right is None}):
        number = sum(r.right is None and r.detail == reason for r in counted)
        lines.append(f"- Not asked, {reason}: {number}")
    unread = sum(r.unread for r in counted)
    if unread:
        lines.append(f"- Wrong because the tool gave no figure to compare: {unread}")
    if details:
        wrong = [r for r in counted if r.right is False]
        lines += [
            f"- {r.question.id}: {r.detail}"
            + (" (the agency can revise this answer)" if r.question.revisable else "")
            for r in wrong
        ]
    return "\n".join(lines)
