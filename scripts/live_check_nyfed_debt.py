"""Call the New York Fed for real for household debt, and run the scripts.

It compares the tools with figures of the press release, checks that the file still has
every sheet and quarter, and compares what the Python and R scripts return with the
tools. It exits with an error if anything differs.
"""

import asyncio
import csv
import math
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from unitedstats.nyfed import debt, debt_constants, debt_tools
from unitedstats.reproduce.tools import reproduce_code

SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
CASES = [
    ("nyfed_get_household_debt", {}),
    ("nyfed_get_household_debt", {"measure": "delinquent", "start": "2003"}),
    (
        "nyfed_get_household_debt",
        {"measure": "new_seriously_delinquent", "start": "2003", "end": "2005"},
    ),
    ("nyfed_get_state_debt", {"measure": "new_delinquent", "states": ["TX", "US"]}),
]
# newyorkfed.org/newsevents/news/research/2026/20261110, read 2026-12-25: trillions of
# dollars, and the percent of each balance that became 90+ days late.
PUBLISHED = {
    "balance": {
        "mortgage": 13.374,
        "home_equity_line": 0.481,
        "student_loan": 1.656,
        "auto_loan": 1.734,
        "credit_card": 1.285,
        "other": 0.575,
        "total": 19.105,
    },
    "new_seriously_delinquent": {
        "mortgage": 1.60,
        "home_equity_line": 1.17,
        "student_loan": 7.72,
        "auto_loan": 3.02,
        "credit_card": 6.87,
        "other": 5.13,
    },
}
PAUSE = 2  # seconds
problems: list[str] = []


def check(what: str, holds: bool) -> None:
    print("ok  " if holds else "FAIL", what)
    if not holds:
        problems.append(what)


async def published() -> None:
    for measure, figures in PUBLISHED.items():
        result = await debt_tools.nyfed_get_household_debt(
            measure, "2026-Q3", "2026-Q3"
        )
        for loan, figure in figures.items():
            value = getattr(result.rows[0], loan)
            digits = 3 if measure == "balance" else 2
            check(
                f"{measure} of {loan}, 2026-Q3: {value}, published {figure}",
                math.isclose(round(value, digits), figure, abs_tol=1e-9),
            )


async def whole_file() -> None:
    file, _ = await debt.load()
    now = datetime.now(UTC)
    year, quarter = int(file.quarter[:4]), int(file.quarter[-1])
    behind = (now.year - year) * 12 + now.month - 3 * quarter
    check(f"the file is for {file.quarter}", behind <= 5)
    expected = 4 * (year - debt_constants.FIRST_YEAR) + quarter
    tables = {m: debt.household_table(file, m) for m in debt_constants.HOUSEHOLD}
    tables |= {
        f"{m} by state": debt.state_table(file, m) for m in debt_constants.BY_STATE
    }
    for name, table in tables.items():
        counts = {column: len(values) for column, values in table.items()}
        check(
            f"{name}: {expected} quarters of {', '.join(table)}",
            set(counts.values()) == {expected},
        )
        empty = [
            f"{column} {q}"
            for column, values in table.items()
            for q, value in values.items()
            if value is None and not (column == "student_loan" and q < "2004")
        ]
        check(f"{name}: no empty cell but early student loans {empty[:5]}", not empty)
    balance = tables["balance"]
    apart = [
        q
        for q, total in balance["total"].items()
        if abs(sum(balance[x][q] for x in balance if x != "total") - total) > 0.002
    ]
    check(f"the kinds of loan add up to the total {apart}", not apart)


def script_rows(tool: str, arguments: dict, language: str) -> list[dict[str, str]]:
    code = reproduce_code(tool, arguments, language).scripts[0].code
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        subprocess.run(
            [RUNNER[language], str(path)],
            cwd=folder,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return list(csv.DictReader(file))


def same(text: str, value: str | float | None) -> bool:
    if value is None:
        return text == "NA"
    if isinstance(value, str):
        return text == value
    # Python and R can round a five in the fifth decimal in different ways.
    return math.isclose(float(text), value, abs_tol=1.5e-4)


async def scripts() -> None:
    for tool, arguments in CASES:
        rows = (await getattr(debt_tools, tool)(**arguments)).rows
        wanted = [row.model_dump() for row in rows]
        for language in RUNNER:
            found = script_rows(tool, arguments, language)
            check(
                f"{language} script of {tool} {arguments}: {len(found)} rows",
                len(found) == len(wanted)
                and all(
                    same(text, tool_row[name])
                    for row, tool_row in zip(found, wanted, strict=True)
                    for name, text in row.items()
                ),
            )
            await asyncio.sleep(PAUSE)


async def main() -> None:
    for step in (published, whole_file, scripts):
        await step()
    if problems:
        sys.exit("\n".join(["Problems:", *problems]))
    print("All good.")


asyncio.run(main())
