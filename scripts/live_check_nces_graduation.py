"""Read the table of high school graduation rates for real: the tools, then the scripts.

The figures are compared with an earlier table of NCES, made for another page, and with
the text of two of its pages. Exits with an error if anything differs.
"""

import asyncio
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.nces.graduation import compare_states, get_rates
from unitedstats.reproduce.tools import reproduce_code

# nces.ed.gov/ccd/tables/ACGR_RE_and_characteristics_2019-20.asp, read 2026-12-25.
EARLIER_TABLE = {
    "United States": 86.5,
    "Alabama": 90.6,
    "Alaska": 79.1,
    "Arizona": 77.3,
    "California": 84.3,
    "Colorado": 81.9,
    "Connecticut": 88.3,
    "Delaware": 89.0,
    "District of Columbia": 73.0,
    "Florida": 90.2,
    "Iowa": 91.8,
    "Vermont": 83.1,
}
# Not available for Texas, and below the reporting standards for Illinois.
EARLIER_MISSING = {"Illinois", "Texas"}
# nces.ed.gov/fastfacts/display.asp?id=805 and
# nces.ed.gov/programs/coe/indicator/coi/high-school-graduation-rates, read the same day.
PRINTED = [
    ("United States", "all_students", "2011-12", 80),
    ("United States", "all_students", "2021-22", 87),
    ("United States", "american_indian_alaska_native", "2021-22", 74),
    ("United States", "black", "2021-22", 81),
    ("United States", "hispanic", "2021-22", 83),
    ("United States", "white", "2021-22", 90),
    ("United States", "asian_pacific_islander", "2021-22", 94),
    ("District of Columbia", "all_students", "2021-22", 76),
    ("West Virginia", "all_students", "2021-22", 91),
    ("Puerto Rico", "all_students", "2021-22", 74),
]
# A later edition can leave out the groups of 2021-22, so they are compared only in this.
READ_EDITION = "2021-22"
SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE, fileEncoding = "UTF-8")\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
problems: list[str] = []


def check(label: str, got: object, expected: object = True) -> None:
    print("ok  " if got == expected else "FAIL", label, got, flush=True)
    if got != expected:
        problems.append(f"{label}: got {got}, expected {expected}")


def script_rows(tool: str, arguments: dict, language: str) -> list[dict[str, str]]:
    result = reproduce_code(tool, arguments, language)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(result.scripts[0].code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return list(csv.DictReader(file))


async def check_figures() -> None:
    result = await compare_states(school_year="2019-20")
    ours = {row.place: row.value for row in [result.nation, *result.rows]}
    check("2019-20", {place: ours.get(place) for place in EARLIER_TABLE}, EARLIER_TABLE)
    missing = {row.place for row in result.without_figure}
    check("missing in 2019-20", missing, EARLIER_MISSING)
    places = sorted({place for place, *_ in PRINTED})
    table = await get_rates(places, by_group=True)
    if table.newest_school_year != READ_EDITION:
        print(f"    a later edition: {table.newest_school_year}. Update the README.")
    found = {(r.place, r.group, r.school_year): r.published_as for r in table.rows}
    for place, group, year, printed in PRINTED:
        if group == "all_students" or table.newest_school_year == READ_EDITION:
            check(f"{place} {group} {year}", found[place, group, year], printed)
    largest = await get_rates(
        ["United States", "Alabama", "Puerto Rico", "Hawaii", "Texas"], by_group=True
    )
    size = len(largest.model_dump_json()) / 1024
    check(f"five places fit in an answer ({size:.0f} KB)", size < 60)


async def check_answers() -> None:
    result = await check_answer(
        "What were the graduation rates in 2019-20?",
        [
            CitedFigure(
                source="nces",
                series_id=f"graduation/all_students/{place}",
                period="2019-2020",
                value=value,
                unit="percent",
            )
            for place, value in (("Iowa", "91.8"), ("Iowa", "90"), ("Texas", "90"))
        ],
    )
    check("confirmed", result.confirmed, [0])
    caught = [p.check for p in result.problems]
    check("caught", caught, ["value", "not_published"])


async def check_scripts() -> None:
    result = await get_rates(["Alabama", "United States"], by_group=True)
    ours = {(r.place, r.group, r.school_year): r.value for r in result.rows}
    arguments = {"places": ["Alabama", "United States"], "by_group": True}
    for language in SAVE:
        rows = script_rows("nces_get_graduation_rates", arguments, language)
        theirs = {
            (r["place"], r["group"], r["school_year"]): None
            if r["value"] == "NA"
            else float(r["value"])
            for r in rows
        }
        check(f"{language} script agrees", theirs == ours)


async def main() -> None:
    await check_figures()
    await check_answers()
    await check_scripts()
    if problems:
        sys.exit("\n".join(problems))


asyncio.run(main())
