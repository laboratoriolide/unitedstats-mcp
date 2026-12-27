"""Read the FBI's figures for real, with your own key in DATA_GOV_API_KEY.

The months are compared with the FBI's yearly tables, which it makes in another way: the
two must stay as close as they were when this was written, and no closer is expected.
Then check_answer and the scripts must agree with the tool. It makes about ten
requests. Without a key it says so and checks nothing.
"""

import asyncio
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import keys
from unitedstats.fbi import crime as reports
from unitedstats.fbi.constants import KEY
from unitedstats.reproduce.tools import reproduce_code

# "Reported Crimes in the Nation, 2025", at
# https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads: Table 1 for the nation,
# Table 25 for the share solved, and Table 8 for cities.
VIOLENT = {2022: 1_298_174, 2023: 1_278_056, 2024: 1_234_163, 2025: 1_119_768}
SOLVED = {"violent_crime": 47.4, "homicide": 68.8}
PROVIDENCE, PROVIDENCE_VIOLENT = "RI0040900", 561
SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
problems: list[str] = []


def check(label: str, passed: bool, shown: object) -> None:
    print("ok  " if passed else "FAIL", label, shown)
    if not passed:
        problems.append(f"{label}: {shown}")


async def check_tools() -> None:
    nation = await reports.get_reported_crime("violent_crime", None, None, "2021-01")
    for year, published in VIOLENT.items():
        rows = [r for r in nation.months if r.month.startswith(str(year))]
        gap = 100 * sum(r.offenses or 0 for r in rows) / published - 100
        check(f"{year}: months against the yearly table", -4 < gap < 0, f"{gap:.1f}%")
    for row in nation.months:
        if row.offenses and row.covered_population and row.rate:
            ours = 100_000 * row.offenses / row.covered_population
            check(f"rate of {row.month}", abs(ours - row.rate) < 0.006, row.rate)
    low = [r.month for r in nation.months if r.low_coverage]
    check("2021 has low coverage", "2021-06" in low and "2023-06" not in low, low)
    for crime, published in SOLVED.items():
        year = await reports.get_reported_crime(crime, None, None, "2025-01", "2025-12")
        share = year.share_solved or 0
        check(f"{crime}: share solved", abs(share - published) < 1.5, share)

    found = await reports.search_agencies("Rhode Island", "Providence")
    check("agency", found.agencies[0].ori == PROVIDENCE, found.agencies[0])
    city = await reports.get_reported_crime(
        "violent_crime", None, PROVIDENCE, "2025-01", "2025-12"
    )
    total = sum(r.offenses or 0 for r in city.months)
    check("Providence, 2025", abs(total - PROVIDENCE_VIOLENT) <= 15, total)
    state = await reports.get_reported_crime("burglary", "Texas")
    check("a state", state.place == "Texas" and len(state.months) == 24, state.place)
    florida = await reports.get_reported_crime("violent_crime", "FL", None, "2022-01")
    marked = {r.month[:4] for r in florida.months if r.uneven_year}
    check("years reported in December", "2022" in marked, sorted(marked))
    print(state.model_dump_json(indent=1)[:3000])


async def check_answers() -> None:
    city = await reports.get_reported_crime("violent_crime", None, PROVIDENCE)
    row = city.months[0]
    result = await check_answer(
        "How many violent crimes were reported in Providence?",
        [
            CitedFigure(
                source="fbi",
                series_id=f"offenses/violent_crime/{PROVIDENCE}",
                period=row.month,
                value=value,
            )
            for value in (row.offenses, (row.offenses or 0) + 1)
        ],
    )
    check("confirmed", result.confirmed == [0], result.confirmed)
    check("caught", len(result.problems) == 1, result.problems)


def script_rows(language: str, asked: dict[str, str]) -> list[tuple[str, int, int]]:
    result = reproduce_code("fbi_get_reported_crime", asked, language)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(result.scripts[0].code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return [
                (r["month"], int(r["offenses"]), int(r["clearances"]))
                for r in csv.DictReader(file)
            ]


async def check_scripts() -> None:
    asked = {"crime": "violent_crime", "agency": PROVIDENCE}
    ours = await reports.get_reported_crime("violent_crime", None, PROVIDENCE)
    expected = [(r.month, r.offenses, r.clearances) for r in ours.months]
    for language in SAVE:
        theirs = script_rows(language, asked)
        check(f"the {language} script agrees", theirs == expected, len(theirs))


async def main() -> None:
    given = keys.read(os.environ).get(KEY)
    if not given:
        # GitHub shows this line on the page of the run.
        print(f"::warning::No {KEY}, so the FBI's figures were not checked.")
        return
    keys.hold({KEY: given})
    await check_tools()
    await check_answers()
    await check_scripts()
    if problems:
        sys.exit("\n".join(problems))


asyncio.run(main())
