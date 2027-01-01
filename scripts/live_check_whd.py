"""Call the Department of Labor's minimum wage pages for real: tools, then scripts.

The rates in force must agree with the Division's table of tipped workers, and the
history of 2024 with its table of tipped workers for that year. Exits with an error if
anything differs.
"""

import asyncio
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.reproduce.tools import reproduce_code
from unitedstats.whd import current, history, tipped
from unitedstats.whd.constants import NATION, PLACES, STATE_PAGE, TIPPED_PAGE
from unitedstats.whd.pages import DOLLARS, load

SAVE = {
    "python": '\ndata.write_csv("out.csv")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE, na = "")\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
# Combined rates of the table for 2024, dated July 1, in states that changed theirs in
# January, so that the history has them too.
SAME_IN_2024 = ("Alaska", "California", "Washington", "Connecticut", "Colorado", "Ohio")
SEVERAL = {"Montana", "New York", "Ohio", "Oklahoma", "Oregon"}
problems: list[str] = []


def check(label: str, got: object, expected: object = True) -> None:
    print("ok  " if got == expected else "FAIL", label, got)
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


async def check_current() -> None:
    result = await current.get_current(["all states"])
    print(result.page_updated, *result.warnings, sep="\n    ")
    check("places", {r.place for r in result.rows} == {NATION, *PLACES})
    check("federal rate", result.federal_rate, 7.25)
    check("the day the rates are for", bool(result.effective_date))
    page = await load(STATE_PAGE)
    print("Lines marked as groups of employers:")
    print(*[f"    {b.section}: {b.text}" for b in page.blocks if b.kind], sep="\n")
    groups: dict[str, list[str | None]] = {}
    for row in result.rows:
        groups.setdefault(row.place, []).append(row.applies_to)
    several = {place for place, names in groups.items() if len(names) > 1}
    check("places with several rates", several == SEVERAL)
    check("each of them says whom it is for", all(all(groups[p]) for p in several))
    unread = ("disagree", "not compared", "could not be read")
    check(
        "the two pages of rates agree",
        [w for w in result.warnings if any(words in w for words in unread)],
        [],
    )
    rates: dict[str, set] = {}
    for row in result.rows:
        rates.setdefault(row.place, set()).update({row.rate, row.rate_with_federal})
    table = await tipped.read()
    differs = {
        row.place: (row.combined_rate, rates[row.place])
        for row in table.rows
        if row.combined_rate and row.combined_rate not in rates[row.place]
    }
    check("the table of tipped workers has the same rates", differs, {})
    size = len(result.model_dump_json()) / 1024
    check("all states fit in an answer", size < 100 / 2)
    check("the table is for the same day", table.page.effective, result.effective_date)
    tips = await tipped.get_tipped(None)
    check("federal cash wage", tips.rows[0].cash_wage, 2.13)
    check("it adds up", [w for w in tips.warnings if "add up" in w], [])


async def check_history() -> None:
    federal = await history.get_history(None, None, None)
    changes = federal.federal_changes
    check(
        "the last change",
        (changes[-1].effective_date, changes[-1].rate),
        ("2009-07-24", 7.25),
    )
    states = await history.read_states()
    years = states.wages[NATION]
    check("newest year of the history by state", max(years), 2024)
    chart = await history.read_federal()
    differs = []
    for year, wage in years.items():
        # The rate on January 1, or in February for these two.
        day = f"{year}-02-01" if year in (1968, 1972) else f"{year}-01-01"
        change = history.in_force(chart, day)
        if change is None or change.rate != wage.highest:
            differs.append(year)
    check("years in which the chart has another federal rate", differs, [])
    old = (await load(f"{TIPPED_PAGE}/2024")).tables[0].rows
    for place in SAME_IN_2024:
        line = next(line for line in old if line[0].text.startswith(place))
        there = {float(d) for cell in line for d in DOLLARS.findall(cell.text)}
        check(f"{place} in 2024", states.wages[place][2024].highest in there)


async def check_answers() -> None:
    now = await current.get_current(None)
    year = (now.effective_date or now.page_updated)[:4]
    result = await check_answer(
        f"In {year}, 2024 and 1968?",
        [
            CitedFigure(source="whd", series_id=s, period=p, value=v)
            for s, p, v in (
                ("state/Texas", year, "7.25"),
                ("history/California", "2024", "16.00"),
                ("history/California", "2024", "15.50"),
                ("federal", "1968", "1.60"),
            )
        ],
    )
    check("confirmed", result.confirmed, [0, 1, 3])
    check("caught", [p.check for p in result.problems], ["value"])


async def check_scripts() -> None:
    places = {"places": ["all states"]}
    now = await current.get_current(["all states"])
    past = await history.get_history(["CA", "PR"], 1968, None)
    tips = await tipped.get_tipped(["all states"])
    for language in SAVE:
        rows = script_rows("whd_get_minimum_wages", places, language)
        check(
            f"{language} rates in force agree",
            sorted((r["place"], float(r["rate"] or 0)) for r in rows)
            == sorted((r.place, r.rate or 0) for r in now.rows if r.place != NATION),
        )
        arguments = {"places": ["CA", "PR"], "start_year": 1968}
        rows = script_rows("whd_get_minimum_wage_history", arguments, language)
        check(
            f"{language} history agrees",
            {(r["place"], int(r["year"]), float(r["highest"] or 0)) for r in rows}
            == {(r.place, r.year, r.highest or 0) for r in past.rows},
        )
        rows = script_rows("whd_get_minimum_wage_history", {}, language)
        check(f"{language} newest federal rate", float(rows[-1]["rate"]), 7.25)
        rows = script_rows("whd_get_tipped_wages", places, language)
        cash = {r["cash_wage"].split(" ")[0] for r in rows if r["place"] == "Wyoming"}
        ours = {f"${r.cash_wage:.2f}" for r in tips.rows if r.place == "Wyoming"}
        check(f"{language} tipped wage of Wyoming", cash, ours)


async def main() -> None:
    await check_current()
    await check_history()
    await check_answers()
    await check_scripts()
    if problems:
        sys.exit("\n".join(problems))


asyncio.run(main())
