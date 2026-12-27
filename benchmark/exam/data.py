"""Score (b): do the server's tools return the figure, unit, period and warning?"""

import json
import re
from typing import Any

from fastmcp import Client

from benchmark.exam.data_held_out import READINGS as HELD_OUT
from benchmark.exam.data_open import READINGS as OPEN
from benchmark.exam.questions import Figure, Question
from benchmark.exam.reading import Reading
from benchmark.exam.table import Result
from benchmark.wide import Find, Row, rows
from unitedstats.server import mcp

READINGS = {**OPEN, **HELD_OUT}

# BLS allows few queries a day. The USDA sites refuse programs from some networks. Both
# are asked only on request, and counted apart.
APART = {
    "BLS": ("bls_", "calc_real_values"),
    "USDA": ("ers_", "fna_"),
}


def apart(question: Question) -> str:
    """The agency for which this question is kept out of the run, or nothing."""
    if question.bls:
        return "BLS"
    if question.source.startswith("USDA"):
        return "USDA"
    tools = [tool for tool, _ in READINGS[question.id].calls]
    for agency, starts in APART.items():
        if any(tool.startswith(starts) for tool in tools):
            return agency
    return ""


async def judge(questions: list[Question], ask: frozenset[str]) -> list[Result]:
    """`ask` names the agencies kept apart that may be asked this time."""
    results = []
    async with Client(mcp) as session:
        for question in questions:
            if question.refuse:
                continue
            agency = apart(question)
            if agency and (agency not in ask or question.id not in READINGS):
                results.append(Result(question, None, f"needs {agency}"))
                continue
            wrong, broken = await _faults(question, READINGS[question.id], session)
            detail = "; ".join(broken or wrong)
            results.append(
                Result(question, not (wrong or broken), detail, bool(broken))
            )
    return results


async def _faults(
    question: Question, reading: Reading, session: Client[Any]
) -> tuple[list[str], list[str]]:
    """What is wrong with the figures, and what could not be read at all."""
    found: list[Row] = []
    whole = ""
    broken: list[str] = []
    for number, (tool, arguments) in enumerate(reading.calls):
        reply = await session.call_tool(
            "call_tool", {"name": tool, "arguments": arguments}, raise_on_error=False
        )
        if reply.is_error or reply.structured_content is None:
            broken.append(f"{tool}: {reply.content[0].text[:200]}")
            continue
        found += [{**row, "call": number} for row in rows(reply.structured_content)]
        whole += json.dumps(reply.structured_content, ensure_ascii=False)
    found.append({"whole": whole})
    if broken:
        return [], broken

    wrong: list[str] = []

    def read(label: str, find: Find) -> Any:
        try:
            return find(found)
        except LookupError as error:
            broken.append(f"{label}: {error}")
            return None

    for figure in question.figures:
        unit, find = reading.figures[figure.label]
        value = read(figure.label, find)
        if value is not None and not near(figure, value):
            wrong.append(f"{figure.label}: {value:,.6g}, not {figure.value:,.6g}")
        if not re.search(unit, whole, re.IGNORECASE):
            wrong.append(f"{figure.label}: no unit like {unit}")
        if figure.margin is not None:
            margin = read(f"{figure.label}, margin", reading.margins[figure.label])
            if margin is not None and abs(margin - figure.margin) > 0.1 * figure.margin:
                wrong.append(f"{figure.label}: margin {margin}, not {figure.margin}")
    # A reason in the reader's own words is for score (c), so it has no reading here.
    for says in (s for s in question.says if s.label in reading.says):
        said = read(says.label, reading.says[says.label])
        if said is not None and not re.search(says.pattern, str(said), re.IGNORECASE):
            wrong.append(f"{says.label}: says {str(said)[:80]!r}")
    if question.warning and not re.search(question.warning, whole, re.IGNORECASE):
        wrong.append(f"no warning like {question.warning}")
    return wrong, broken


def near(figure: Figure, value: float) -> bool:
    # The last bits of a float are not a difference.
    return abs(value - figure.value) <= figure.tolerance + 1e-9 * abs(figure.value)
