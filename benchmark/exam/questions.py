"""The questions of the two files, and what each answer must have."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from benchmark.questions import BLS

FOLDER = Path(__file__).parent


@dataclass(frozen=True)
class Figure:
    label: str
    value: float
    unit: str
    # 2025, 2026-11, 2026-Q3, FY2025, 2012-09-25, or two of them joined by a slash.
    # Empty: the source gives a running total with no period.
    period: str
    tolerance: float
    # Half the width of the published interval.
    margin: float | None = None


@dataclass(frozen=True)
class Says:
    label: str
    pattern: str


@dataclass(frozen=True)
class Question:
    id: str
    language: str
    kind: str
    source: str
    text: str
    # Every one of these must be in the plan. "a|b" accepts either, and a name that ends
    # in "_" accepts any tool of that family.
    tools: tuple[str, ...]
    figures: tuple[Figure, ...]
    says: tuple[Says, ...]
    never: tuple[str, ...]
    url: str
    second: str
    verified: bool
    revisable: bool
    warning: str
    wrong: str
    refuse: bool
    agency: str
    bls: bool


def load(part: str) -> list[Question]:
    """The questions of `open` or `held_out`."""
    text = (FOLDER / f"{part}.toml").read_text(encoding="utf-8")
    return [_question(item) for item in tomllib.loads(text)["question"]]


def _question(item: dict[str, Any]) -> Question:
    return Question(
        id=item["id"],
        language=item["language"],
        kind=item["class"],
        source=item["source"],
        text=item["text"],
        tools=tuple(item["tools"]),
        figures=tuple(Figure(**f) for f in item.get("figures", [])),
        says=tuple(Says(**s) for s in item.get("says", [])),
        never=tuple(item.get("never", [])),
        url=item["url"],
        second=item["second"],
        verified=item["verified"],
        revisable=item["revisable"],
        warning=item.get("warning", ""),
        wrong=item["wrong"],
        refuse=item.get("refuse", False),
        agency=item.get("agency", ""),
        bls=item.get("bls", False) or item["source"] == BLS,
    )
