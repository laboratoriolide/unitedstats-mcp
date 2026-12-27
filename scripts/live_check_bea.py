"""Read figures with the BEA tools and a real key, in BEA_API_KEY.

It has never run: nobody had a key when it was written. It compares figures with what
BEA published on its own pages, then runs the scripts reproduce_code writes and
check_answer. It makes about 20 requests and never prints the key. BEA revises its
figures, so a difference after a later release is not a fault.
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
from unitedstats.bea import api, regional, tables, tools
from unitedstats.core import keys
from unitedstats.core.errors import NotFound, UpstreamError
from unitedstats.reproduce.tools import reproduce_code

SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}

# Read on 2026-12-26, all of 2026-Q3 or 2025.
GDP_PAGE = "https://www.bea.gov/data/gdp/gross-domestic-product"
STATE_GDP_PAGE = "https://www.bea.gov/data/gdp/gdp-state"
STATE_INCOME_PAGE = "https://www.bea.gov/data/income-saving/personal-income-by-state"
PRICES_PAGE = "https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area"
REAL_INCOME_PAGE = "https://www.bea.gov/sites/default/files/2026-12/rpp1226.pdf"
NATIONAL = [
    ("T10101", 1, 4.3, GDP_PAGE),
    ("T20307", 1, 2.2, GDP_PAGE),
    ("T20307", 25, 2.6, GDP_PAGE),
]
PRICES = {"California": 111.3, "New Jersey": 109.9, "Arkansas": 86.1}
STATE_GROWTH = {"North Dakota": 8.8, "Kansas": 1.3}
REAL_INCOME = {"Iowa": -0.6, "West Virginia": 5.7, "United States": 2.5}

# The API guide does not name these tables, so the API may not have them.
NOT_IN_THE_GUIDE = ("SARPI", "SAIRPD")
# The lines plan_query asks for, with a word that their label must have.
PLANNED = {
    "T10101": {1: "gross domestic product", 2: "personal consumption"},
    "T10105": {1: "gross domestic product", 2: "personal consumption"},
    "T20307": {1: "personal consumption", 25: "excluding food and energy"},
    "T20804": {1: "personal consumption", 25: "excluding food and energy"},
    "T20100": {1: "personal income", 27: "disposable", 35: "percentage of disposable"},
    "SAGDP2": {1: "all industry"},
    "SAGDP11": {1: "all industry"},
    "SQGDP11": {1: "all industry"},
    "SARPP": {1: "all items"},
    "SARPI": {1: "real personal income"},
    "SAINC1": {1: "personal income", 3: "per capita"},
    "SAPCE1": {1: "personal consumption"},
    "SAPCE2": {1: "personal consumption"},
}

problems: list[str] = []


def compare(what: str, got: object, want: object, page: str) -> None:
    print("ok  " if got == want else "FAIL", what, got, want, page)
    if got != want:
        problems.append(f"{what}: {got}, not {want} ({page})")


async def published() -> None:
    for table, line, want, page in NATIONAL:
        result = await tools.bea_get_table(table, [line], start_year=2026)
        found = {o.period: o.value for o in result.series[0].observations}
        compare(f"{table} line {line}", found.get("2026-Q3"), want, page)
    prices = await tools.bea_get_state_data("SARPP", 1, start_year=2025, end_year=2025)
    compare("Areas ranked", len(prices.areas), 52, PRICES_PAGE)
    for area in prices.areas:
        if area.area in PRICES:
            value = round(area.observations[0].value or 0, 1)
            compare(f"Prices, {area.area}", value, PRICES[area.area], PRICES_PAGE)
    growth = await tools.bea_get_state_data(
        "SQGDP11", 1, list(STATE_GROWTH), start_year=2026
    )
    for area in growth.areas:
        found = {o.period: o.value for o in area.observations}
        want = STATE_GROWTH[area.area]
        compare(f"Growth, {area.area}", found.get("2026-Q3"), want, STATE_GDP_PAGE)
    income = await tools.bea_get_state_data(
        "SARPI", 1, list(REAL_INCOME), 1, 2025, 2025, True
    )
    for area in income.areas:
        change = area.observations[0].percent_change
        want = REAL_INCOME[area.area]
        compare(f"Real income, {area.area}", change, want, REAL_INCOME_PAGE)
    # For a person to read: units, notes and dates as BEA writes them.
    for result in (prices, growth, income):
        few = result.model_copy(update={"areas": result.areas[:1]})
        print(few.model_dump_json(indent=1))


async def planned_lines() -> None:
    for table, lines in PLANNED.items():
        found = await tools.bea_search_tables(table=table)
        labels = {x.line: x.label.lower() for x in found.lines}
        for line, words in lines.items():
            print(table, line, labels.get(line))
            if words not in labels.get(line, ""):
                problems.append(f"{table} line {line} is {labels.get(line)!r}")
    for table in NOT_IN_THE_GUIDE:
        try:
            print(table, (await regional.load_lines(table))[0].labels)
        except (NotFound, UpstreamError) as exc:
            problems.append(f"{table}: {exc}")
    # One table of the underlying detail, which is another dataset.
    detail = await tools.bea_get_table("U20405", [1], "A", last_n=1)
    print(detail.model_dump_json(indent=1))


def script_values(tool: str, arguments: dict, language: str) -> list:
    code = reproduce_code(tool, arguments, language).scripts[0].code
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        for raw in Path(folder).glob("data/raw/**/*.json"):
            if keys.get(api.KEY).lower() in raw.read_text(encoding="utf-8").lower():
                problems.append(f"the {language} script of {tool} saved the key")
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return sorted(
                (r.get("area") or r["line"], r["period"], float(r["value"]))
                for r in csv.DictReader(file)
            )


async def scripts() -> None:
    gdp = {"table": "T10101", "lines": [1], "last_n": 4}
    prices = {"table": "SARPP", "line": 1}
    table = await tools.bea_get_table(**gdp)
    states = await tools.bea_get_state_data(**prices)
    expected = {
        "bea_get_table": (
            gdp,
            [("1", o.period, o.value) for o in table.series[0].observations],
        ),
        "bea_get_state_data": (
            prices,
            [(a.area, o.period, o.value) for a in states.areas for o in a.observations],
        ),
    }
    for tool, (arguments, values) in expected.items():
        for language in RUNNER:
            if script_values(tool, arguments, language) != sorted(values):
                problems.append(f"the {language} script disagrees with {tool}")


async def answers() -> None:
    cited = [
        CitedFigure(source="bea", series_id=name, period=period, value=value)
        for name, period, value in (
            ("national/T10101/1", "2026-Q3", "4.3"),
            ("state/SARPP/1/California", "2025", "111.3"),
            ("state/SARPP/1/California", "2025", "112.3"),
        )
    ]
    result = await check_answer("What were they?", cited)
    if result.confirmed != [0, 1] or [p.figure for p in result.problems] != [2]:
        problems.append(f"check_answer gave {result.model_dump()}")


async def main() -> None:
    key = os.environ.get(api.KEY, "").strip()
    if not key:
        sys.exit(f"Set {api.KEY} to your own free key: {keys.KEYS[api.KEY].signup}")
    keys.hold({api.KEY: key})
    # A small run of its own may use more of the allowance than the server does.
    api.MAX_CALLS = 60
    assert set(PLANNED) - set(tables.NATIONAL_TABLES) <= set(tables.STATE_TABLES)
    await published()
    await planned_lines()
    await scripts()
    await answers()
    if problems:
        sys.exit("FAILED:\n" + "\n".join(problems))
    print("OK")


asyncio.run(main())
