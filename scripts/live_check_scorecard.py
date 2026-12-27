"""Read the College Scorecard's open file for real, and compare it with other pages.

It needs no key. The admission rates come from the reports of the National Center for
Education Statistics on each college, as admitted students over applicants, and the
tuition from the universities themselves. A figure of a newer year is not compared.
"""

import asyncio
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from unitedstats.reproduce.tools import reproduce_code
from unitedstats.scorecard import colleges, files, known

NCES = "https://nces.ed.gov/ipeds/dfr/2025/ReportHTML.aspx?unitId="
OHIO_STATE = (
    "https://irp.osu.edu/sites/default/files/documents/2026/01/"
    "2025-26-Statistical-Summary.pdf"
)
HARVARD = "https://oira.harvard.edu/factbook/fact-book-ug-tuition"
# College, measure, period, the figure published elsewhere, and where.
PUBLISHED = (
    (204796, "admission_rate", "2024", 100 * 44116 / 72829, f"{NCES}204796"),
    (166027, "admission_rate", "2024", 100 * 1970 / 54008, f"{NCES}166027"),
    (110635, "admission_rate", "2024", 100 * 13639 / 124242, f"{NCES}110635"),
    (204796, "tuition_in_state", "2025-2026", 13641, OHIO_STATE),
    (204796, "tuition_out_of_state", "2025-2026", 42423, OHIO_STATE),
    (204671, "tuition_in_state", "2025-2026", 9772, OHIO_STATE),
    # Tuition, and the fees for health and for student services.
    (166027, "tuition_in_state", "2025-2026", 59320 + 1800 + 3676, HARVARD),
)
SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
failures = 0


def expect(name: str, found: object, expected: object) -> None:
    global failures
    good = found == expected
    failures += not good
    print(f"ok   {name}: {found}" if good else f"FAIL {name}: {found}, not {expected}")


def run(code: str, language: str) -> list[tuple[int, float | None]]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        done = subprocess.run(
            [sys.executable if language == "python" else "Rscript", str(path)],
            check=False,
            cwd=folder,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            encoding="utf-8",
        )
        if done.returncode:
            print(done.stderr)
            return []
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return [
                (int(row["id"]), None if row["value"] == "NA" else float(row["value"]))
                for row in csv.DictReader(file)
            ]


async def main() -> None:
    ids = sorted({line[0] for line in PUBLISHED})
    result = await colleges.get_colleges(ids, None)
    print(result.citation)
    found = {(c.id, f.measure): f for c in result.colleges for f in c.figures}
    for college, measure, period, value, url in PUBLISHED:
        figure = found[college, measure]
        if figure.period == period:
            expect(f"{college} {measure}, {url}", figure.value, round(value, 2))
        else:
            print(f"skip {college} {measure}: it is now for {figure.period}")
    names = await colleges.search_colleges("University of Texas at Austin", None)
    expect("the search finds Austin", [c.id for c in names.colleges], [228778])
    edition = await files.load()
    refused = bool(edition.warnings)
    if not refused:
        now = (known.URL, known.COHORTS)
        expect("known.py has the newest edition", now, (edition.url, edition.cohorts))
    # The largest state, in both languages.
    state = await colleges.compare_state(
        "California", "average_net_price", "bachelor", None, "lowest", 100
    )
    expect("California has over 100 colleges to compare", state.compared > 100, True)
    ours = [(row.id, row.value) for row in state.colleges]
    asked = {
        "state": "California",
        "measure": "average_net_price",
        "order": "lowest",
    }
    # The scripts read the page too, on the computer of whoever runs them.
    scripts = (
        [] if refused else reproduce_code("scorecard_compare_state", asked).scripts
    )
    if refused:
        print("skip the scripts: the department's page refuses this machine")
    for script in scripts:
        theirs = run(script.code, script.language)
        same = len(theirs) == state.compared and theirs[:100] == ours
        expect(f"the {script.language} script gives the same", same, True)


asyncio.run(main())
sys.exit(f"{failures} differences" if failures else 0)
