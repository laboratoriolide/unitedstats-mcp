"""Call EIA's API for real with your own key, in EIA_API_KEY, and never print it.

Every measure must answer in the unit this server expects, and figures that no longer
change must be those EIA publishes on other pages, read on 2026-12-26:

- https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=table_1_01
- https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm
- https://www.eia.gov/dnav/ng/ng_stor_wkly_s1_w.htm
- https://www.eia.gov/state/seds/sep_sum/html/xls/CO2_total.xlsx

Without a key it says so and stops. Exits with an error if anything differs.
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
from unitedstats.core.errors import NotFound, UpstreamError, UpstreamUnavailable
from unitedstats.eia.constants import KEY, MEASURES
from unitedstats.eia.energy import get_energy, resolve
from unitedstats.eia.routes import search_routes
from unitedstats.reproduce.tools import reproduce_code

SAVE = {
    "python": '\ndata.select("place", "category", "period", "value")'
    '.write_csv("out.csv")\n',
    "r": '\nwrite.csv(select(data, place, category, period, value), "out.csv", '
    'row.names = FALSE, na = "")\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
# Measure, place, category, frequency, period, figure.
PUBLISHED = (
    ("electricity_generation", "US", "coal", "annual", "2025", 734928),
    ("gasoline_price", "US", None, "weekly", "2026-12-21", 3.324),
    ("diesel_price", "US", None, "weekly", "2026-12-21", 4.786),
    ("natural_gas_storage", "US", None, "weekly", "2026-12-18", 3655),
    ("natural_gas_storage", "East", None, "weekly", "2026-12-18", 872),
    ("co2_emissions", "US", "all", "annual", "2024", 4780.7),
    ("co2_emissions", "Texas", "all", "annual", "2024", 679.9),
    ("co2_emissions_per_person", "California", None, "annual", "2024", 8.0),
)
FAILURES = (NotFound, UpstreamError, UpstreamUnavailable)
problems: list[str] = []


def check(label: str, got: object, expected: object = True) -> None:
    text = keys.hide(f"{label}: got {got}, expected {expected}")
    print("ok  " if got == expected else "FAIL", text)
    if got != expected:
        problems.append(text)


async def check_measures() -> None:
    """Each measure, for the nation and for its last place."""
    for name, measure in MEASURES.items():
        places = list(dict.fromkeys(["United States", list(measure.places)[-1]]))
        for frequency in measure.frequencies:
            try:
                request = resolve(name, places, list(measure.categories), frequency)
                result = await get_energy(request)
            except FAILURES as exc:
                check(f"{name} {frequency}", str(exc), "figures")
                continue
            check(f"{name} {frequency}, unit", result.units, measure.units)
            have = {series.category for series in result.series}
            missing = set(measure.categories) - have
            check(f"{name} {frequency}, categories without figures", missing, set())


async def check_published() -> None:
    for name, place, kind, frequency, period, expected in PUBLISHED:
        kinds = [kind] if kind else None
        request = resolve(name, [place], kinds, frequency, period, period)
        try:
            result = await get_energy(request)
        except FAILURES as exc:
            check(f"{name} {place} {period}", str(exc), expected)
            continue
        value = result.series[0].observations[-1].value
        digits = len(str(expected).partition(".")[2])
        near = value is not None and round(value, digits) == expected
        check(f"{name} {place} {period}: {value} is {expected}", near)


async def check_other_tools() -> None:
    top = await search_routes("crude oil stocks", "")
    check("routes found", bool(top.routes))
    inside = await search_routes(None, "electricity/retail-sales")
    check(
        "columns of retail-sales", {"price", "sales"} <= {c.id for c in inside.columns}
    )
    found = await check_answer(
        "How much carbon dioxide did Texas emit in 2024?",
        [
            CitedFigure(
                value="679.9",
                unit="million metric tons",
                period="2024",
                source="eia",
                series_id="co2_emissions/all/Texas",
            )
        ],
    )
    check("check_answer", (found.problems, found.not_checked), ([], []))


def check_scripts() -> None:
    arguments = {
        "measure": "electricity_price",
        "places": ["US", "Texas"],
        "frequency": "annual",
        "start": "2024",
        "end": "2025",
    }
    rows = {}
    for language, runner in RUNNER.items():
        code = reproduce_code("eia_get_energy", arguments, language).scripts[0].code
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "script"
            path.write_text(code + SAVE[language], encoding="utf-8")
            done = subprocess.run(
                [runner, str(path)], check=False, cwd=folder, capture_output=True
            )
            check(f"{language} script", done.returncode, 0)
            if done.returncode:
                print(keys.hide(done.stderr.decode("utf-8", "replace")))
                continue
            with open(Path(folder) / "out.csv", encoding="utf-8") as file:
                rows[language] = [
                    (r["place"], r["period"], float(r["value"]))
                    for r in csv.DictReader(file)
                ]
            raw = (Path(folder) / "data/raw/electricity_price.json").read_text("utf-8")
            check(f"{language}: no key in the raw file", keys.get(KEY) in raw, False)
    check("the scripts agree", rows.get("python"), rows.get("r"))
    check("rows of the scripts", len(rows.get("python", [])), 4)


async def main() -> None:
    await check_measures()
    await check_published()
    await check_other_tools()


held = keys.read(os.environ)
if KEY not in held:
    print(f"::warning::Nothing was checked: {KEY} is not set. This needs your own key.")
    sys.exit(0)
keys.hold({KEY: held[KEY]})
asyncio.run(main())
check_scripts()
if problems:
    sys.exit("\n".join(problems))
