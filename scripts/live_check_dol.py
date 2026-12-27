"""Read the Department of Labor's two files of weekly claims for real, and compare them.

The reports of the states must give the figures that the news release prints for the week
before the newest, except for the few that were revised or estimated since. Then the
tool, check_answer and the scripts. Exits with an error if anything differs.
"""

import asyncio
import csv
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.dol import release, reports
from unitedstats.dol.release import WEEK
from unitedstats.dol.tools import dol_get_weekly_claims
from unitedstats.reproduce.tools import reproduce_code

TOOL = "dol_get_weekly_claims"
SAVE = {
    "python": '\ndata.write_csv("out.csv")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE, na = "")\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
problems: list[str] = []


def check(label: str, got: object, expected: object = True) -> None:
    print("ok  " if got == expected else "FAIL", label, got)
    if got != expected:
        problems.append(f"{label}: got {got}, expected {expected}")


async def check_files() -> release.Release:
    read, _ = await release.load()
    filed, _ = await reports.load()
    print(f"release of {read.released}, newest week {read.newest}")
    age = (datetime.now(UTC).date() - read.released).days
    check("the release is recent", age <= 9)
    check("the table of the states was read", read.states is not None)
    same = 0
    for name, figures in (read.states or {}).items():
        weeks = filed.states[name]
        theirs = figures.initial_before, figures.insured_before
        ours = (
            weeks.get(read.newest - WEEK, reports.StateWeek()).initial,
            weeks.get(read.newest - 2 * WEEK, reports.StateWeek()).insured,
        )
        same += ours == theirs
        if ours != theirs:
            print(f"     {name}: reports {ours}, release {theirs}")
    check("reports that agree with the release, of 53", same >= 45)
    print("     agree:", same)
    return read


async def check_tool(read: release.Release) -> None:
    nation = await dol_get_weekly_claims()
    print(nation.model_dump_json(indent=1))
    check("weeks of the nation", len(nation.nation), 13)
    check("newest week", nation.nation[0].week_ending, f"{read.newest}")
    states = await dol_get_weekly_claims(["all states"])
    print(states.warnings)
    check("rows for all states", len(states.states), 159)
    ranked = await dol_get_weekly_claims(rank_by="insured_unemployment_rate", top=5)
    print([(r.state, r.insured_unemployment_rate) for r in ranked.states])
    check("a ranking", len(ranked.states), 5)
    old = await dol_get_weekly_claims(["Texas"], start="2019", end="2026")
    size = len(old.model_dump_json()) / 1024
    print(f"{len(old.states)} rows, {size:.0f} KB")
    check("eight years of a state fit in an answer", size < 95)


async def check_answers(read: release.Release) -> None:
    value = read.nation[read.newest].initial
    figures = [
        CitedFigure(
            source="dol", series_id=s, period=f"{read.newest}", value=v, unit="claims"
        )
        for s, v in (
            ("initial_claims/United States", value),
            ("initial_claims/United States", value + 3000),
        )
    ]
    result = await check_answer("What were jobless claims last week?", figures)
    check("confirmed", result.confirmed, [0])
    check("caught", [p.check for p in result.problems if p.figure == 1], ["value"])


def script_rows(arguments: dict, language: str) -> list[tuple]:
    code = reproduce_code(TOOL, arguments, language).scripts[0].code
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return [
                (r["state"], r["week_ending"], float(r["insured_unemployment_rate"]))
                for r in csv.DictReader(file)
            ]


async def check_scripts(read: release.Release) -> None:
    # A week that no longer has figures from the release.
    arguments = {
        "end": f"{read.newest - 3 * WEEK}",
        "rank_by": "insured_unemployment_rate",
    }
    ours = await dol_get_weekly_claims(**arguments)
    expected = [
        (r.state, r.week_ending, r.insured_unemployment_rate) for r in ours.states
    ]
    for language in SAVE:
        check(f"{language} agrees", script_rows(arguments, language) == expected)


async def main() -> None:
    read = await check_files()
    await check_tool(read)
    await check_answers(read)
    await check_scripts(read)


asyncio.run(main())
if problems:
    sys.exit("\n".join(problems))
print("All checks passed.")
