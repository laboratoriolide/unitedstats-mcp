"""Read the FBI's figures for real.

The yearly files need no key. Their figures are compared with numbers that the FBI
published in other places.

The months need your own key in DATA_GOV_API_KEY. They are compared with the FBI's yearly tables, which it makes in another way: the
two must stay as close as they were when this was written, and no closer is expected.
Then check_answer and the scripts must agree with the tool. It makes about ten
requests. Without a key it says so and checks only the files.
"""

import asyncio
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import keys
from unitedstats.fbi import crime as reports
from unitedstats.fbi import yearly
from unitedstats.fbi.constants import KEY
from unitedstats.reproduce.tools import reproduce_code

# "Reported Crimes in the Nation, 2025", at
# https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads: Table 1 for the nation,
# Table 25 for the share solved, and Table 8 for cities.
VIOLENT = {2022: 1_298_174, 2023: 1_278_056, 2024: 1_234_163, 2025: 1_119_768}
SOLVED = {"violent_crime": 47.4, "homicide": 68.8}
PROVIDENCE, PROVIDENCE_VIOLENT = "RI0040900", 561
# The place, the crime, the year, the count and the rate, as published in:
# Table 1 of 2025 for the two newest, and for the others Table 1 of 2010 and Table 5 of
# 2019, in "Crime in the U.S." at https://ucr.fbi.gov/crime-in-the-u.s
PUBLISHED = [
    (None, "homicide", 2025, 14_085, 4.1),
    (None, "violent_crime", 2024, 1_234_163, 362.9),
    (None, "violent_crime", 1998, 1_533_887, 567.6),
    (None, "homicide", 1991, 24_703, 9.8),
]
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


async def check_files() -> None:
    for state, crime, year, offenses, rate in PUBLISHED:
        result = await yearly.get_yearly_crime(crime, state, year, year)
        [row] = result.years
        given = (row.offenses, row.rate)
        check(f"{crime} in {year}", given == (offenses, rate), given)
    every = await yearly.get_yearly_crime("violent_crime", "Florida", 1979)
    years = [row.year for row in every.years]
    check("no year is missing", len(years) == max(years) - 1978, len(years))
    check("the FBI's notes", bool(every.fbi_notes), every.fbi_notes)
    city = await yearly.get_city_crime("Providence", "RI", [2025])
    violent = next(r for r in city.rows if r.crime == "violent_crime")
    check("Providence", violent.offenses == PROVIDENCE_VIOLENT, violent)
    result = await check_answer(
        "How many murders were there in the US and in Providence in 2025?",
        [
            CitedFigure(source="fbi", series_id=name, period="2025", value=value)
            for name, value in (
                ("yearly/homicide/US", 14_085),
                ("yearly_rate/homicide/US", 4.1),
                ("city/violent_crime/Providence, RI", PROVIDENCE_VIOLENT),
                ("yearly/homicide/US", 14_086),
            )
        ],
    )
    check("files confirmed", result.confirmed == [0, 1, 2], result.confirmed)
    check("files caught", len(result.problems) == 1, result.problems)
    for name, asked in (
        ("fbi_get_yearly_crime", {"crime": "violent_crime", "state": "FL"}),
        ("fbi_get_yearly_crime", {"crime": "rape", "start_year": 1979}),
        ("fbi_get_city_crime", {"city": "Providence", "state": "RI"}),
    ):
        if name == "fbi_get_city_crime":
            rows = (await yearly.get_city_crime(**asked)).rows
        else:
            rows = (await yearly.get_yearly_crime(**asked)).years
        ours = [(r.year, r.offenses) for r in rows]
        for language in SAVE:
            theirs = script_rows(language, asked, name)
            same = [(int(r["year"]), int(r["offenses"])) for r in theirs] == ours
            check(f"the {language} script of {name}", same, len(theirs))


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


def script_rows(language: str, asked: dict[str, Any], tool: str) -> list[Any]:
    result = reproduce_code(tool, asked, language)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(result.scripts[0].code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return list(csv.DictReader(file))


async def check_scripts() -> None:
    asked = {"crime": "violent_crime", "agency": PROVIDENCE}
    ours = await reports.get_reported_crime("violent_crime", None, PROVIDENCE)
    expected = [(r.month, r.offenses, r.clearances) for r in ours.months]
    for language in SAVE:
        theirs = [
            (r["month"], int(r["offenses"]), int(r["clearances"]))
            for r in script_rows(language, asked, "fbi_get_reported_crime")
        ]
        check(f"the {language} script agrees", theirs == expected, len(theirs))


async def main() -> None:
    await check_files()
    given = keys.read(os.environ).get(KEY)
    if not given:
        # GitHub shows this line on the page of the run.
        print(f"::warning::No {KEY}, so the FBI's months were not checked.")
    else:
        keys.hold({KEY: given})
        await check_tools()
        await check_answers()
        await check_scripts()
    if problems:
        sys.exit("\n".join(problems))


asyncio.run(main())
