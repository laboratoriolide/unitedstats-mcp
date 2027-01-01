"""Read the real Census files: the tools, then the scripts reproduce_code writes.

The unit tests use small copies of the files. This checks the published ones against
figures read on census.gov, and that the Python and R scripts agree with the tools.
"""

import asyncio
import csv
import io
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from statistics import median

import httpx
from openpyxl import load_workbook

from unitedstats.calc.tools import calc_difference_test
from unitedstats.census import (
    acs,
    county_business,
    population,
    product_trade,
    questions,
    report,
    small_area,
    trade,
    variables,
)
from unitedstats.core import cache
from unitedstats.core.http import USER_AGENT, get_file
from unitedstats.profile.country import PEOPLE_OF, us_get_country_profile
from unitedstats.reproduce.tools import reproduce_code

SAVE = {
    "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
}
RUNNER = {"python": sys.executable, "r": "Rscript"}
problems = []
CHANGE = "Year-to-year change (2025 less 2024)"


def check(what: str, found: object, expected: object) -> None:
    good = found == expected
    print("ok  " if good else "FAIL", what, found)
    if not good:
        problems.append(f"{what}: found {found}, expected {expected}")


def script_rows(tool: str, arguments: dict, language: str) -> list[dict[str, str]]:
    code = reproduce_code(tool, arguments, language).scripts[0].code
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "script"
        path.write_text(code + SAVE[language], encoding="utf-8")
        subprocess.run([RUNNER[language], str(path)], cwd=folder, check=True)
        with open(Path(folder) / "out.csv", encoding="utf-8") as file:
            return list(csv.DictReader(file))


def number(text: str) -> float | None:
    return None if text == "NA" else float(text)


async def check_trade() -> None:
    arguments = {"partners": ["Ecuador"], "start_year": 2025, "end_year": 2025}
    result = await trade.get_trade(["Ecuador"], 2025, 2025, "annual")
    year = result.partners[0].observations[0]
    found = [round(v, 1) for v in (year.exports, year.imports, year.balance)]
    # Census can revise 2025 in its yearly revision each June.
    check("trade with Ecuador, 2025", found, [8505.6, 9048.9, -543.3])
    for language in RUNNER:
        row = script_rows("census_get_trade", arguments, language)[0]
        same = [round(float(row[c]), 1) for c in ("exports", "imports", "balance")]
        check(f"trade, {language} script", same, found)
    everyone = await trade.get_trade(["all countries"], 2025, 2025, "annual")
    names = {p.name for p in everyone.partners}
    data = (await trade.files.load(trade.constants.TRADE_FILE, trade.parse)).value
    lost = []
    for partner in questions.PARTNERS:
        try:
            trade.find_code(partner, data, [])
        except ValueError as exc:
            lost.append(str(exc))
    check("plan_query's partners missing from the file", lost, [])
    print("     partners in 2025:", len(names))


async def check_acs() -> None:
    nation = ["United States"]
    income = await acs.get_acs(["B19013_001"], nation, [2025], "1-year")
    figure = income.observations[0]
    check(
        "ACS median income, 2025",
        (figure.estimate, figure.margin_of_error),
        (84780, 215),
    )
    origin = await acs.get_acs(["B03001_021"], nation, [2024, 2025], "1-year")
    new, old = origin.observations
    check(
        "Ecuadorian origin, 2024 and 2025",
        (old.estimate, old.margin_of_error, new.estimate, new.margin_of_error),
        (1044023, 36540, 1068919, 39874),
    )
    test = calc_difference_test(
        old.estimate, old.margin_of_error, new.estimate, new.margin_of_error
    )
    check("significant change", test.significant, False)

    table = await acs.get_acs(["B03001"], nation, [2025], "1-year")
    labels = {line.variable: line.label for line in table.variables}
    wrong = {
        name: labels.get(variable)
        for name, variable in questions.ORIGINS.items()
        if f"> {name}" not in (labels.get(variable) or "").lower()
    }
    check("plan_query's origins with another label", wrong, {})
    check("Hispanic line", labels[questions.HISPANIC], "Total > Hispanic or Latino")
    for query, variable in [
        ("median household income", "B19013_001"),
        ("Ecuadorian", "B03001_021"),
        ("total population", "B01003_001"),
    ]:
        matches = (await acs.search(query, "1-year", None)).matches
        check(f"search {query!r}", matches[0].variable, variable)

    for dataset, year in [("1-year", 2025), ("5-year", 2024)]:
        arguments = {
            "variables": ["B19013_001"],
            "geographies": ["United States", "all states", "all counties in Texas"],
            "years": [year],
            "dataset": dataset,
        }
        result = await acs.get_acs(*arguments.values())
        expected = {
            o.geo_id: (o.estimate, o.margin_of_error) for o in result.observations
        }
        states = sum(g.startswith("040") for g in expected)
        counties = sum(g.startswith("050") for g in expected)
        missing = [o.geography for o in result.observations if o.estimate is None]
        print(f"     {dataset} {year}: {states} states, {counties} counties")
        print("     without a value:", missing)
        check(f"{dataset}: states", states, 52)
        if dataset == "5-year":
            check(f"{dataset}: Texas counties", counties, 254)
        for language in RUNNER:
            rows = script_rows("census_get_acs", arguments, language)
            found = {
                r["geo_id"]: (number(r["estimate"]), number(r["margin_of_error"]))
                for r in rows
            }
            differ = {k for k in expected if found.get(k) != expected[k]}
            check(f"{dataset}, {language} script: places that differ", differ, set())


async def check_report() -> None:
    result = await report.get_report_table(1, "All households")
    row = result.rows[0]
    figures = dict(zip(result.columns, row.values, strict=True))
    check(
        "income report median, 2025",
        figures["2025 | Median income (dollars) | Estimate"],
        87460,
    )
    check("marked as significant", len(row.significant), 1)
    for table in range(1, 13):
        parsed = await report.get_report_table(table, None)
        print(f"     table {table}: {parsed.total_rows} rows; {parsed.title}")
        print("       columns:", parsed.columns[:3], "...", len(parsed.columns))
        empty = [r.label for r in parsed.rows if not any(r.values)]
        print("       rows without a figure:", empty)
        names = [(r.section, r.label) for r in parsed.rows if not r.label.isdigit()]
        print("       sections:", list(dict.fromkeys(r.section for r in parsed.rows)))
        check(f"table {table}: rows with one name", len(names), len(set(names)))
        check(f"table {table} has notes", bool(parsed.notes), True)
    history = await report.get_report_table(2, "ALL RACES")
    print("     table 2, ALL RACES:", history.rows[0].label, history.rows[-1].label)


async def check_poverty_and_insurance() -> None:
    async def figure(kind, table, row, column, section=None):
        result = await report.get_report_table(table, row, kind)
        rows = [r for r in result.rows if section is None or r.section == section]
        return dict(zip(result.columns, rows[0].values, strict=True)).get(column)

    # The reports P60-290 and P60-291 and their press release of September 2026.
    for what, expected, *place in [
        (
            "official rate",
            10.2,
            "poverty",
            1,
            "Total",
            "2025 | Below poverty | Percent",
        ),
        (
            "in poverty, thousands",
            34510,
            "poverty",
            1,
            "Total",
            "2025 | Below poverty | Number",
        ),
        ("SPM rate", 13.1, "poverty", 4, "All people", "SPM 2025 | Percent"),
        (
            "official rate in table 3",
            10.2,
            "poverty",
            3,
            "ALL RACES",
            "All people | Below poverty | Percent",
        ),
        ("uninsured", 26670, "health_insurance", 1, "Uninsured", "2025 | Number"),
        ("change", -268, "health_insurance", 1, "Uninsured", CHANGE),
    ]:
        check(what, await figure(*place), expected)
    for kind in ("poverty", "health_insurance"):
        for table in range(1, len(report.published(kind).files) + 1):
            whole = (await report.read_table(kind, table)).value
            print(f"     {kind} {table}: {len(whole.rows)} rows; {whole.title}")
            print("       basis:", whole.basis)
            print("       columns:", whole.columns[:6], "...", len(whole.columns))
            sections = list(dict.fromkeys(r.section for r in whole.rows))
            print("       sections:", sections[:12], "...", len(sections))
            print("       first:", whole.rows[0])
            print("       last:", whole.rows[-1].label)
            empty = [r.label for r in whole.rows if not any(r.values)]
            print("       rows without a figure:", empty[:10], len(empty))
            seen = [(r.section, r.label) for r in whole.rows]
            twice = [r for r in whole.rows if seen.count((r.section, r.label)) > 1]
            print("       twice:", len(twice))
            for row in twice[:4]:
                print("        ", row.label, row.footnotes, row.values[:4])
            if any(len(r.label) > 4 for r in twice):
                problems.append(f"{kind} {table}: rows with the same name")
            if len(whole.rows) < 25:
                print("       rows:", [(r.section, r.label) for r in whole.rows])
            print("       notes:", [n[:90] for n in whole.notes][:9])
            check(f"{kind} {table} has notes", bool(whole.notes), True)
            check(f"{kind} {table}: title", f"Table {table}." in whole.title, True)
            short = await report.get_report_table(table, None, kind)
            check(f"{kind} {table}: rows", short.total_rows, len(whole.rows))
    children = await figure(
        "poverty", 7, "All people", "Official+ | Percent", section=None
    )
    check("Official+ keeps its name", children, 10.2)
    states = (await report.read_table("poverty", 17)).value.rows
    check("states in table 17", len(states), 52)

    lines = {
        line.variable: line.label
        for table in ("B17001", "B27010")
        for line in (
            await acs.get_acs([table], ["United States"], [2025], "1-year")
        ).variables
    }
    labels = [
        lines[v].split(" > ")[1:]
        for v in ("B27010_017", "B27010_033", "B27010_050", "B27010_066")
    ]
    none = "No health insurance coverage"
    ages = ("Under 19 years", "19 to 34 years", "35 to 64 years", "65 years and over")
    check("ACS uninsured lines", labels, [[age, none] for age in ages])
    print("     ACS poverty lines:", lines["B17001_001"], "/", lines["B17001_002"])


async def check_population() -> None:
    async def get(places, years=None, **options):
        settings = {
            "rank_by": None,
            "top": None,
            "lowest": False,
            "min_population": 0,
            "vintage": None,
        }
        return await population.get_population(places, years, **settings | options)

    # census.gov press release of 2026-12-17, Vintage 2026.
    nation = await get(["United States", "Texas", "California"], [2026], vintage=2026)
    us, texas, california = (p.observations[0] for p in nation.places)
    check(
        "U.S. in 2026",
        (us.change, us.natural_change, us.net_migration, us.percent_change),
        (507881, 536225, -28344, 0.1486),
    )
    check("Texas", (texas.population, texas.change), (31931417, 188429))
    check("California", (california.population, california.change), (39190157, -128853))
    # Press release of March 2026, Vintage 2025. Percents leave out small counties.
    ranking = {"vintage": 2025, "top": 3}
    for by, options, expected in [
        ("population", {}, [9694934, 5194625, 5045026]),
        ("change", {}, [48695, 42966, 35411]),
        ("percent_change", {"min_population": 20000}, [6.0, 5.7, 5.7]),
    ]:
        found = await get(["all counties"], [2025], rank_by=by, **options, **ranking)
        values = [getattr(p.observations[0], by) for p in found.places]
        values = [round(v, 1) for v in values] if by == "percent_change" else values
        check(f"top counties by {by}", values, expected)
        print("    ", [p.geography for p in found.places], found.total_places)

    latest = await get(["Harris County, Texas", "Texas"])
    print("     newest with counties:", latest.vintage, latest.warnings)
    broken = []
    for vintage in range(population.FIRST_VINTAGE, 2027):
        for places in (["all states", "United States"], ["all counties"]):
            url = population.url(vintage, places == ["all counties"])
            try:
                loaded = await population.files.load(url, population.parse)
            except population.NotFound:
                print("     not published:", url)
                continue
            for place in loaded.value:
                for year, row in place.years.items():
                    parts = (row["natural_change"], row["net_migration"])
                    if None in (*parts, row["residual"], row["change"]):
                        broken.append((vintage, place.name, year, "empty"))
                    elif sum(parts) + row["residual"] != row["change"]:
                        broken.append((vintage, place.name, year, "sum"))
            print(f"     {vintage}: {len(loaded.value)} places")
        if vintage <= 2025:
            towns = await get(["all counties in Connecticut"], vintage=vintage)
            print("     Connecticut:", [p.geography for p in towns.places])
    check("places whose parts do not add up", broken[:20], [])

    for arguments in [
        {"geographies": ["usa", "northeast", "all states"], "years": [2020, 2026]},
        {
            "geographies": ["all counties"],
            "years": [2025],
            "rank_by": "percent_change",
            "min_population": 20000,
        },
        {"geographies": ["Doña Ana County, New Mexico", "Texas"], "years": [2025]},
        {"geographies": ["all states", "Texas"], "years": [2021]},
    ]:
        arguments["vintage"] = max(arguments["years"])
        options = {k: v for k, v in arguments.items() if k != "geographies"}
        result = await get(arguments["geographies"], **options)
        expected = [
            (p.geo_id, p.geography, o.year, o.population, o.change, o.net_migration)
            for p in result.places
            for o in p.observations
        ]
        for language in RUNNER:
            rows = script_rows("census_get_population", arguments, language)
            found = [
                (
                    r["geo_id"],
                    r["geography"],
                    int(r["year"]),
                    *(number(r[c]) for c in ("population", "change", "net_migration")),
                )
                for r in rows
            ]
            if "rank_by" not in arguments:
                found, expected = sorted(found), sorted(expected)
            check(f"population, {language} script: same rows", found == expected, True)


async def check_small_areas() -> None:
    async def get(places, years=None, measures=None, **options):
        return await small_area.get_small_areas(places, years, measures, **options)

    # census.gov tip sheet of 2026-12-10, on the 2025 estimates of 3,143 counties.
    newest = await small_area.latest_year()
    print("     newest year:", newest)
    for measure, low, middle, high in [
        ("poverty_rate", 3.3, 12.7, 55.2),
        ("school_age_poverty_rate", 2.2, 15.7, 64.9),
        ("median_household_income", 34899, 69132, 191457),
    ]:
        ranked = await get(["all counties"], [2025], rank_by=measure, top=4000)
        values = [p.estimates[0].estimate for p in ranked.places]
        found = (values[-1], round(median(values), 1), values[0])
        check(f"{measure}, 2025: lowest, middle, highest", found, (low, middle, high))
        check(f"{measure}, 2025: counties", len(values), 3143)
        print("    ", ranked.places[0].geography, "/", ranked.places[-1].geography)

    names: dict[str, set[str]] = {}
    for year in range(small_area.FIRST_YEAR, newest + 1):
        areas = (
            await small_area.files.load(small_area.url(year), small_area.parse)
        ).value
        for area in areas:
            names.setdefault(small_area.plain(area.name), set()).add(area.geo_id)
        accents = [a.name for a in areas if not a.name.isascii()]
        check(f"{year}: names the scripts could not match", accents, [])
        states = [a for a in areas if a.geo_id.startswith("040")]
        counties = [a for a in areas if a.geo_id.startswith("050")]
        check(f"{year}: states", len(states), 51)
        empty = {
            a.name
            for a in areas
            for m, cell in a.cells.items()
            if cell is None
            and not (a in counties and m in small_area.STATES_ONLY)
            and a.geo_id != "0500000US15005"
        }
        check(f"{year}: places without a figure", empty, set())
        outside = [
            (a.name, m)
            for a in areas
            for m, cell in a.cells.items()
            if cell and not cell.low <= cell.estimate <= cell.high
        ]
        check(f"{year}: figures outside their interval", outside, [])
        # Census makes the counties add up to their state.
        apart = {}
        for state in states:
            inside = [
                a.cells["people_in_poverty"]
                for a in counties
                if a.geo_id[9:11] == state.geo_id[9:]
            ]
            gap = sum(c.estimate for c in inside if c)
            gap -= state.cells["people_in_poverty"].estimate
            if abs(gap) > len(inside):
                apart[state.name] = gap
        check(f"{year}: states that their counties do not add up to", apart, {})
    several = {name: ids for name, ids in names.items() if len(ids) > 1}
    check("names with several codes", several, {})

    for arguments in [
        {"geographies": ["usa", "all states"], "years": [2005, newest]},
        {
            "geographies": ["all counties"],
            "years": [newest],
            "rank_by": "poverty_rate",
            "measures": ["poverty_rate", "median_household_income"],
            "top": 25,
        },
        {
            "geographies": ["all counties in Texas"],
            "years": [2014],
            "measures": ["child_poverty_rate", "children_in_poverty"],
        },
        {"geographies": ["Doña Ana County, New Mexico"], "years": [2010, newest]},
    ]:
        options = {k: v for k, v in arguments.items() if k != "geographies"}
        result = await get(arguments["geographies"], **options)
        expected = [
            (p.geo_id, p.geography, e.year, e.measure, e.estimate, e.low, e.high)
            for p in result.places
            for e in p.estimates
        ]
        for language in RUNNER:
            found = [
                (
                    r["geo_id"],
                    r["geography"],
                    int(r["year"]),
                    r["measure"],
                    *(number(r[c]) for c in ("estimate", "low", "high")),
                )
                for r in script_rows("census_get_small_areas", arguments, language)
            ]
            if "rank_by" not in arguments:
                # The tool gives every year the newest name of a county.
                found, expected = sorted(found, key=str), sorted(expected, key=str)
            check(f"SAIPE, {language} script: same rows", found == expected, True)


async def check_county_business() -> None:
    options = {"rank_by": "pay_per_job", "year": 2023, "top": 5}
    result = await county_business.get_county_business(**options)
    first = result.places[0]
    # Read in cbp23co.txt on 2026-12-25.
    check("highest pay per job", first.geography, "San Mateo County, California")
    check("its jobs, payroll", (first.jobs, first.annual_payroll), (477938, 87650568))
    newest = await county_business.get_county_business(["Harris County, Texas"])
    check("a newer year than 2022", newest.year >= 2023, True)
    ranked = [(p.geography, p.pay_per_job) for p in result.places]
    for language in RUNNER:
        rows = script_rows("census_get_county_business", options, language)
        found = [(r["geography"], number(r["pay_per_job"])) for r in rows]
        check(f"{language} ranks the counties", found, ranked)


async def check_variables() -> None:
    for query, expected in (
        ("voting and registration", "cps/voting/nov"),
        ("food security supplement", "cps/foodsec/dec"),
        ("exports by harmonized system product", "timeseries/intltrade/exports/hs"),
        ("ACS 1-year subject tables", "acs/acs1/subject"),
        ("county business patterns", "cbp"),
    ):
        matches = (await variables.search_datasets(query, None)).matches
        for match in matches:
            years = f"{match.years[0]}-{match.years[-1]}" if match.years else "series"
            print("      ", match.dataset, years, "|", match.title)
        check(f"datasets for {query!r}", expected in [m.dataset for m in matches], True)
    for query, dataset, name in (
        ("PES1", "cps/voting/nov", "PES1"),
        ("median household income", "acs/acs1/subject", "S1901_C01_012E"),
        ("exports total value", "timeseries/intltrade/exports/hs", "ALL_VAL_MO"),
        ("number of employees", "cbp", "EMP"),
    ):
        found = await variables.search_variables(query, dataset, None)
        for match in found.matches[:5]:
            print("      ", found.year, match.name, "|", match.label[:90], match.codes)
        names = [m.name for m in found.matches]
        check(f"{query!r} in {dataset}", name in names[:5], True)


async def say_which_files_exist() -> None:
    """How the files by product can be read: their size, and whether in part."""
    base = "https://www.census.gov/foreign-trade/statistics/product/enduse"
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT}, timeout=40, follow_redirects=True
    ) as client:

        async def part(url: str, where: str) -> bytes:
            started = time.monotonic()
            try:
                answer = await client.get(url, headers={"Range": f"bytes={where}"})
            except httpx.TransportError as exc:
                print("       ", url[-12:], where, type(exc).__name__)
                return b""
            seconds = time.monotonic() - started
            size = answer.headers.get("content-range")
            print("       ", url[-12:], where, answer.status_code, size, seconds)
            return answer.content if answer.status_code == 206 else b""

        for flow, at in (
            ("imports", (2026, 10)),
            ("exports", (2026, 10)),
            ("imports", (2025, 12)),
            ("imports", (2024, 12)),
        ):
            url = product_trade.file_url(flow, product_trade.Month(*at))
            end = await part(url, "-65536")
            start = end.find(b"PK\x01\x02")
            if start < 0:
                continue
            # Only the list of members: enough for zipfile to name them.
            with zipfile.ZipFile(io.BytesIO(end[start:])) as archive:
                members = archive.infolist()
            for member in members:
                print("         ", member.filename, member.compress_size, end=" ")
                print(member.file_size, member.compress_type)
            if flow == "imports":
                one = next(m for m in members if "IMP_CTY" in m.filename.upper())
                size = int(one.compress_size)
                first = one.header_offset + len(end[:start]) * 0
                print("         header", one.header_offset, one.orig_filename, first)
                print("         size", size)
        for flow in ("imports", "exports"):
            started = time.monotonic()
            answer = await client.get(f"{base}/{flow}/enduse_{flow}.xlsx")
            print("    ", flow, answer.status_code, len(answer.content), end=" ")
            print(answer.headers.get("last-modified"), time.monotonic() - started)
            book = load_workbook(io.BytesIO(answer.content), read_only=True)
            rows = list(book.worksheets[0].iter_rows(values_only=True))
            print("    ", book.sheetnames, len(rows), time.monotonic() - started)
            for row in [*rows[:4], *rows[-2:]]:
                print("       ", row)
            own = [row for row in rows if "3310" in map(str, row)]
            print("     Ecuador:", len(own))
            for row in own[:12]:
                print("       ", row)


async def check_products() -> None:
    """Trade by product against the totals that Census publishes elsewhere."""
    for flow in product_trade.LAYOUTS:
        months = await product_trade.published(flow)
        print("    ", flow, "by product:", months[0], "to", months[-1])
    check("files of 2010", months[0], (product_trade.FIRST_YEAR, 1))
    await say_which_files_exist()
    sys.exit("Only a look at the files.")

    # The same zip has a line for each country, which the products must add up to.
    december = product_trade.Month(2025, 12)
    file = await get_file(product_trade.file_url("imports", december))
    print("     bytes of the file:", len(file.content))
    with zipfile.ZipFile(io.BytesIO(file.content)) as archive:
        line = next(
            text.decode("latin-1")
            for text in product_trade._lines(archive, "IMP_CTY.TXT")
            if text.startswith(b"3310")
        )
    published = tuple(int(line[start : start + 15]) for start in (325, 340, 355))
    started = time.monotonic()
    result = await product_trade.get_products("Ecuador", "imports", 2025, 4, None, 10)
    print("     seconds:", round(time.monotonic() - started, 1))
    total = result.total
    check(
        "imports from Ecuador, 2025: value, dutiable value and duty",
        (total.value, total.dutiable_value, total.calculated_duty),
        published,
    )
    print("     average duty rate:", total.average_duty_rate)
    for product in result.products:
        print("    ", product.model_dump_json())
    yearly = await trade.get_trade(["Ecuador"], 2025, 2025, "annual")
    general = yearly.partners[0].observations[0]
    # General imports count the goods that enter bonded warehouses too.
    apart = abs(total.value / 1e6 / general.imports - 1)
    check("within 3 percent of general imports", apart < 0.03, True)
    sold = await product_trade.get_products("Ecuador", "exports", 2025, 4, None, 5)
    check(
        "exports to Ecuador, 2025, as in the file by country",
        round(sold.total.value / 1e6, 1),
        round(general.exports, 1),
    )
    for product in sold.products:
        print("    ", product.model_dump_json())
    for language in RUNNER:
        for arguments, found in (
            ({"partner": "Ecuador", "year": 2025}, result),
            ({"partner": "3310", "flow": "exports", "year": 2025, "top": 5}, sold),
        ):
            rows = script_rows("census_get_trade_by_product", arguments, language)
            check(
                f"{found.flow} by product, {language} script",
                [(r["code"], int(float(r["value"]))) for r in rows],
                [(p.code, p.value) for p in (found.total, *found.products)],
            )


async def check_country_profile() -> None:
    cache.clear()
    started = time.monotonic()
    result = await us_get_country_profile()
    print("     seconds:", round(time.monotonic() - started, 1))
    for figure in result.figures:
        margin = figure.margin_of_error
        print("    ", figure.label, figure.period, figure.value, "±", margin)
    check("parts of the profile without figures", result.missing, [])
    names = {figure.name for figure in result.figures}
    expected = {"goods_balance", "average_duty_rate", "born_there", "origin"}
    check("figures of the profile", expected - names, set())
    assert result.states
    print(
        "     states:", [tuple(s.model_dump().values()) for s in result.states.states]
    )
    nation = ["United States"]
    origins = await acs.get_acs(["B03001"], nation, None, "1-year")
    labels = {v.label.rpartition(" > ")[2].lower() for v in origins.variables}
    check("origins with another name", set(PEOPLE_OF.values()) - labels, set())
    places = await acs.get_acs(["B05006"], nation, None, "1-year")
    known = {trade.words(v.label.rpartition(" > ")[2]) for v in places.variables}
    lost = [name for name in PEOPLE_OF if trade.words(name) not in known]
    check("birthplaces with another name", lost, [])


async def main() -> None:
    await check_products()
    await check_variables()
    await check_trade()
    await check_products()
    await check_country_profile()
    await check_acs()
    await check_report()
    await check_poverty_and_insurance()
    await check_population()
    await check_small_areas()
    await check_county_business()
    if problems:
        sys.exit("FAILED: " + "; ".join(problems))
    print("OK")


asyncio.run(main())
