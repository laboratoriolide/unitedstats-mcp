"""Score (a): does plan_query name the tools that have the answer? No network."""

from typing import Any

from benchmark.exam.questions import Question
from benchmark.exam.table import Result
from unitedstats.planner.tools import plan_query


def fault(question: Question, plan: dict[str, Any]) -> str:
    """What is wrong with the plan, or nothing."""
    steps = [step for topic in plan["topics"] for step in topic["steps"]]
    named = list(dict.fromkeys(step["tool"] for step in steps))
    if question.refuse:
        # Silence is right too: with no topic the plan tells the client that nothing
        # matched. Naming tools without a gap sends the client to a nearby figure.
        if named and not plan["not_covered"]:
            return f"has no data, but names {', '.join(named)}"
        return ""
    missing = [
        wanted
        for wanted in question.tools
        if not any(_accepts(wanted, tool) for tool in named)
    ]
    if missing:
        return f"wants {' and '.join(missing)}, names {', '.join(named) or 'no tool'}"
    return ""


def _accepts(wanted: str, tool: str) -> bool:
    return any(
        tool.startswith(name) if name.endswith("_") else tool == name
        for name in wanted.split("|")
    )


def judge(questions: list[Question]) -> list[Result]:
    found = [(q, fault(q, plan_query(q.text).model_dump())) for q in questions]
    return [Result(question, not wrong, wrong) for question, wrong in found]
