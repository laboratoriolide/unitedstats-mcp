"""Read the FEC's bulk files for real: the tools, then the scripts.

The figures must be those of tables that the FEC published on other pages, in April 2025.
Exits with an error if anything differs. It waits ten seconds between requests, as
www.fec.gov/robots.txt asks, so it takes about five minutes.
"""

import asyncio
import csv
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.core.http import get_page
from unitedstats.fec import candidates, committees, files
from unitedstats.fec.constants import CRAWL_SECONDS, NATIONAL_PARTY, PAGE
from unitedstats.reproduce.tools import reproduce_code

# Receipts, disbursements and cash of 2023 and 2024, in millions of dollars:
# https://www.fec.gov/updates/statistical-summary-of-24-month-campaign-activity-of-the-2023-2024-election-cycle/
# It gives 683.6 for the receipts of the DNC, which are 683.67 in the file.
PARTIES = {
    "RNC": (475.8, 452.0, 38.1),
    "DNC": (683.7, 692.1, 22.1),
    "DSCC": (275.5, 272.7, 11.4),
    "NRSC": (296.5, 302.0, 2.7),
    "DCCC": (339.9, 331.9, 24.2),
    "NRCC": (236.3, 219.8, 11.1),
}
# Receipts of candidates whose whole campaign was in 2023 and 2024:
# https://www.fec.gov/resources/campaign-finance-statistics/2024/tables/presidential/PresCand1_2024_24m.xlsx
CANDIDATES = {
    "RAMASWAMY": 66197196.43,
    "HALEY": 58378347.50,
    "BURGUM": 18007928.85,
    "CHRISTIE": 7628084.62,
    "PENCE": 7150753.11,
}
SAVE = {
    "python": '\ndata.write_csv("out.csv")\nlinked_pacs.write_csv("pacs.csv")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n'
    'write.csv(linked_pacs, "pacs.csv", row.names = FALSE)\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
problems: list[str] = []


def check(label: str, got: object, expected: object = True) -> None:
    print("ok  " if got == expected else "FAIL", label, got)
    if got != expected:
        problems.append(f"{label}: got {got}, expected {expected}")


def script_rows(arguments: dict, language: str) -> list[list[tuple[str, float]]]:
    """The number and the money raised of each row of `data` and of `linked_pacs`."""
    code = reproduce_code("fec_get_candidate_money", arguments, language)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code.scripts[0].code + SAVE[language], encoding="utf-8")
        time.sleep(CRAWL_SECONDS)
        subprocess.run(
            [RUNNER[language], str(path)],
            cwd=folder,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        found = []
        for name, key in (("out.csv", "number"), ("pacs.csv", "committee")):
            with open(Path(folder) / name, encoding="utf-8") as file:
                rows = csv.DictReader(file)
                found.append(sorted((r[key], float(r["raised"])) for r in rows))
        return found


async def check_figures() -> None:
    parties = await committees.get_committee_money(kind="party", year=2024, top=50)
    rows = {row.committee_id: row for row in parties.committees}
    for letters, published in PARTIES.items():
        row = rows[NATIONAL_PARTY[letters.lower()]]
        ours = (row.raised, row.spent, row.cash_left)
        check(letters, tuple(round((one or 0) / 1e6, 1) for one in ours), published)
    race = await candidates.get_candidate_money(office="president", year=2024, top=50)
    for name, dollars in CANDIDATES.items():
        found = [c.raised for c in race.candidates if c.name.startswith(name)]
        check(name, found, [dollars])
    # Campaigns whose committee became a PAC are only there.
    print([(p.candidate, p.committee, p.raised) for p in race.linked_pacs])
    check("new PACs with a campaign's money", len(race.linked_pacs) > 1)


async def check_newest() -> None:
    started = time.monotonic()
    result = await candidates.get_candidate_money(office="senate")
    print(f"first call in {time.monotonic() - started:.1f} seconds")
    started = time.monotonic()
    await candidates.get_candidate_money(office="senate")
    print(f"second call in {time.monotonic() - started:.2f} seconds")
    print(result.model_dump_json(indent=1)[:1500])
    # The page of the files lists every period there is.
    await files._take_turn()
    page = (await get_page(PAGE)).content.decode("utf-8", "replace")
    listed = {int(year) for year in re.findall(r"/(\d{4})/weball\d\d\.zip", page)}
    check("the newest period", int(result.period[-4:]) in sorted(listed)[-2:])


async def check_answers() -> None:
    result = await check_answer(
        "How much did Sherrod Brown and the RNC raise in 2023 and 2024?",
        [
            CitedFigure(source="fec", series_id=s, period="2023-2024", value=v, unit=u)
            for s, v, u in (
                ("S6OH00163/raised", "96.5", "million dollars"),
                ("C00003418/raised", "475.8", "million dollars"),
                ("C00003418/spent", "475.8", "million dollars"),
            )
        ],
    )
    check("confirmed", result.confirmed, [0, 1])
    check("caught", [p.check for p in result.problems], ["value"])


async def check_scripts() -> None:
    arguments = {"office": "house", "state": "MD", "district": 3, "year": 2024}
    ours = await candidates.get_candidate_money(**arguments)
    expected = [
        sorted((c.candidate_id, c.raised) for c in ours.candidates),
        sorted((p.committee_id, p.raised) for p in ours.linked_pacs),
    ]
    for language in SAVE:
        check(f"{language} agrees", script_rows(arguments, language) == expected)


async def main() -> None:
    await check_newest()
    await check_figures()
    await check_answers()
    await check_scripts()
    if problems:
        sys.exit("\n".join(problems))
    print("OK")


asyncio.run(main())
