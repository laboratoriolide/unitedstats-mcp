"""Call the College Scorecard for real, with your own key in DATA_GOV_API_KEY.

The API's figures are compared with those of the department's open file, which it
publishes apart, at another address and with no key: the link is on
https://collegescorecard.ed.gov/data/. Then the scripts must give what the tools give.
It makes 6 requests with the key, which it never prints. Without a key it only warns.
"""

import asyncio
import csv
import io
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core import keys
from unitedstats.core.http import get_file
from unitedstats.reproduce.tools import reproduce_code
from unitedstats.scorecard import colleges
from unitedstats.scorecard.constants import ABOUT, FEW_STUDENTS, KEY, Measure

DATA = "https://collegescorecard.ed.gov/data/"
FILE = re.compile(r"https://[\w./-]+/Most-Recent-Cohorts-Institution_\d+\.zip")
# Ohio State's main campus and Lima, Harvard, Berkeley, a community college, a college
# that charges by program, and three with withheld figures.
IDS = [204796, 204671, 166027, 110635, 202222, 130873, 102580, 145497, 113582]
WANTED: Measure = "graduation_rate"
SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
failures = 0


def expect(name: str, found: object, expected: object) -> None:
    global failures
    good = found == expected
    failures += not good
    text = "ok  " if good else "FAIL"
    print(keys.hide(f"{text} {name}: {found}" + ("" if good else f", not {expected}")))


async def open_file() -> tuple[str, dict[int, dict[str, str]]]:
    page = await get_file(DATA, page=True)
    link = FILE.search(page.content.decode())
    assert link, f"{DATA} has no link to the file"
    archive = zipfile.ZipFile(io.BytesIO((await get_file(link[0])).content))
    with archive.open(archive.namelist()[0]) as file:
        text = io.TextIOWrapper(file, encoding="utf-8-sig", newline="")
        keep = [s.variable for about in ABOUT.values() for s in about.sources]
        keep += ["STABBR", "PREDDEG", "CURROPER", "D150_4"]
        rows = {
            int(row["UNITID"]): {name: row[name] for name in keep}
            for row in csv.DictReader(text)
        }
    return link[0], rows


def in_file(row: dict[str, str], measure: Measure) -> float | None:
    """The figure of the file. NA is not available, and PS withheld for privacy."""
    for source in ABOUT[measure].sources:
        if (text := row[source.variable]) not in ("NA", "PS"):
            return round(
                float(text) * (100 if ABOUT[measure].unit == "Percent" else 1), 2
            )
    return None


def run(code: str, language: str) -> list[dict[str, str]]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        program = sys.executable if language == "python" else "Rscript"
        done = subprocess.run(
            [program, str(path)],
            check=False,
            cwd=folder,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            encoding="utf-8",
        )
        expect(f"the {language} script ends well", done.returncode, 0)
        if done.returncode:
            print(keys.hide(done.stderr))
            return []
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return list(csv.DictReader(file))


async def main() -> None:
    link, rows = await open_file()
    print(f"Compared with {link}")

    found = await colleges.search_colleges("University of Texas at Austin", None)
    names = [c.name for c in found.colleges]
    expect(
        "the search finds Austin", "The University of Texas at Austin" in names, True
    )

    result = await colleges.get_colleges(IDS, None)
    for college in result.colleges:
        for f in college.figures:
            theirs = in_file(rows[college.id], f.measure)
            expect(f"{college.name}, {f.measure} {f.period}", f.value, theirs)

    # 2 pages. The same colleges, in the same order, as the file gives.
    state = await colleges.compare_state(
        "California", WANTED, "bachelor", None, "highest", 100
    )
    same_kind = {"STABBR": "CA", "PREDDEG": "3", "CURROPER": "1"}
    theirs = {
        number: value
        for number, row in rows.items()
        if all(row[name] == value for name, value in same_kind.items())
        and (value := in_file(row, WANTED)) is not None
        and float(row["D150_4"]) >= FEW_STUDENTS
    }
    expect("colleges compared in California", state.compared, len(theirs))
    expect(
        "their first 100 rates",
        [r.value for r in state.colleges],
        sorted(theirs.values(), reverse=True)[:100],
    )

    cited = [
        CitedFigure(
            source="scorecard",
            series_id=f"{f.measure}/{college.id}",
            value=f.value,
            unit=ABOUT[f.measure].unit,
            period=f.period,
        )
        for college in result.colleges
        for f in college.figures
        if f.value is not None and f.period is not None
    ][:20]
    # The same colleges as above, so it reads them from memory.
    checked = await check_answer("How are these colleges?", cited)
    expect("check_answer confirms", len({c.series_id for c in cited}), 20)
    expect("figures with a problem", [p.series_id for p in checked.problems], [])

    ours = [
        (college.id, f.measure, f.value, f.group)
        for college in result.colleges
        for f in college.figures
    ]
    for script in reproduce_code("scorecard_get_colleges", {"ids": IDS}).scripts:
        table = [
            (
                int(row["id"]),
                row["measure"],
                None if row["value"] == "NA" else float(row["value"]),
                None if row["group"] == "NA" else row["group"],
            )
            for row in run(script.code, script.language)
        ]
        expect(f"the {script.language} script gives the same", table == ours, True)


key = os.environ.get(KEY, "").strip()
if not key:
    print(f"::warning::The College Scorecard was not checked: there is no {KEY}.")
    sys.exit(0)
keys.hold({KEY: key})
asyncio.run(main())
sys.exit(f"{failures} differences" if failures else 0)
