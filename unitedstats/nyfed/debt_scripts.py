"""Python and R scripts for the household debt tools.

Each quarter's file has its own address, so each script finds the newest one on the New
York Fed's page. Measures, states and quarters are checked against the tool's own rules,
so nothing a caller types becomes code.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.nyfed import debt
from unitedstats.nyfed import debt_constants as names
from unitedstats.nyfed.constants import DEBT_NOTICE, LICENCE
from unitedstats.nyfed.debt_constants import HouseholdMeasure, StateMeasure
from unitedstats.reproduce.schemas import ReproductionCode, Script

PYTHON_START = """\
# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: New York Fed Consumer Credit Panel / Equifax (no key)
# Output: `data`, and the raw file in data/raw/

# 0. Setup ----

import re
import urllib.request
from pathlib import Path

import polars as pl
from openpyxl import load_workbook

SITE = "{site}"
PAGE = "{page}"
{settings}

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


def download(url):
    request = urllib.request.Request(url, headers={{"User-Agent": "unitedstats-script"}})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


# 1. Fetch ----

# The page links to the file of the newest quarter.
links = re.findall(r'href="([^"]*/HHD_C_Report_\\d{{4}}Q\\d[^"]*)"', download(PAGE).decode())
if not links:
    raise SystemExit(f"{{PAGE}} no longer links to the data")
path = raw_dir / (Path(max(links)).stem + ".xlsx")
path.write_bytes(download(SITE + max(links)))

# 2. Prepare ----


def quarter(cell):
    \"\"\"'26:Q3' -> '2026-Q3'. None for any other text.\"\"\"
    found = re.fullmatch(r"(\\d\\d):(Q[1-4])", str(cell or "").strip())
    return f"20{{found[1]}}-{{found[2]}}" if found else None


def number(cell):
    return round(float(cell), 4) if isinstance(cell, (int, float)) else None


# Sheets have the numbers of the report's pages, so find this one by its title.
for sheet in load_workbook(path, data_only=True).worksheets:
    title = " ".join(str(sheet["A1"].value or "").replace("*", " ").split())
    if title.lower() == TITLE:
        rows = list(sheet.iter_rows(values_only=True))
"""
R_START = """\
# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: New York Fed Consumer Credit Panel / Equifax (no key)
# Output: `data`, and the raw file in data/raw/

# 0. Setup ----

library(dplyr)
library(httr2)
library(readxl)

site <- "{site}"
page <- "{page}"
{settings}

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

download <- function(url, path) {{
  request(url) |>
    req_user_agent("unitedstats-script") |>
    req_perform(path = path)
  path
}}

# 1. Fetch ----

# The page links to the file of the newest quarter.
html <- paste(readLines(download(page, tempfile()), warn = FALSE), collapse = " ")
links <- regmatches(html, gregexpr('/[^"]*/HHD_C_Report_[0-9]{{4}}Q[0-9][^"]*', html))[[1]]
if (length(links) == 0) stop(page, " no longer links to the data")
link <- max(links)
file_name <- paste0(tools::file_path_sans_ext(basename(link)), ".xlsx")
path <- download(paste0(site, link), file.path("data/raw", file_name))

# 2. Prepare ----

# "26:Q3" -> "2026-Q3", and NA for any other text.
quarter <- function(text) {{
  text <- trimws(text)
  ifelse(grepl("^[0-9]{{2}}:Q[1-4]$", text), paste0("20", sub(":", "-", text)), NA)
}}
number <- function(text) round(suppressWarnings(as.numeric(text)), 4)

# Sheets have the numbers of the report's pages, so find this one by its title.
# Each chart is a sheet too, such as "Chart3", and read_excel stops on those.
for (sheet in grep("Data", excel_sheets(path), value = TRUE)) {{
  found <- suppressMessages(
    read_excel(path, sheet = sheet, col_names = FALSE, col_types = "text")
  )
  if (length(found) == 0) next
  title <- tolower(gsub(" +", " ", trimws(gsub("[*]", " ", found[[1]][1]))))
  if (identical(title, sheet_title)) raw <- as.matrix(found)
}}
"""
PYTHON_NATION = """
# One row per quarter, under a row with the kinds of loan.
first = next(i for i, row in enumerate(rows) if quarter(row[0]))
labels = [str(cell or "").strip().lower() for cell in rows[first - 1]]
data = pl.DataFrame(
    [
        {"period": quarter(row[0])}
        | {COLUMNS[x]: number(row[i]) for i, x in enumerate(labels) if x in COLUMNS}
        for row in rows[first:]
        if quarter(row[0])
    ],
    infer_schema_length=None,
)
"""
R_NATION = """
# One row per quarter, under a row with the kinds of loan.
first <- which(!is.na(quarter(raw[, 1])))[1]
labels <- tolower(trimws(raw[first - 1, ]))
raw <- raw[!is.na(quarter(raw[, 1])), ]
data <- tibble(period = quarter(raw[, 1]))
for (i in which(labels %in% names(columns))) {
  data[[columns[[labels[i]]]]] <- number(raw[, i])
}
"""
PYTHON_ADDED = """\
# Every balance 30 or more days late, or severely derogatory.
data = data.select(
    "period", total=pl.sum_horizontal(*COLUMNS.values(), ignore_nulls=False).round(4)
)
"""
R_ADDED = """\
# Every balance 30 or more days late, or severely derogatory.
data <- tibble(period = data$period, total = round(rowSums(data[-1]), 4))
"""
PYTHON_STATUS = """
# The share of all loans comes from the balance by how late it is, as in the tool.
for sheet in load_workbook(path, data_only=True).worksheets:
    title = " ".join(str(sheet["A1"].value or "").replace("*", " ").split())
    if title.lower() == STATUS_TITLE:
        rows = list(sheet.iter_rows(values_only=True))
first = next(i for i, row in enumerate(rows) if quarter(row[0]))
labels = [str(cell or "").strip().lower() for cell in rows[first - 1]]
status = pl.DataFrame(
    [
        {"period": quarter(row[0])}
        | {x: number(row[i]) for i, x in enumerate(labels) if x in SERIOUS}
        for row in rows[first:]
        if quarter(row[0])
    ],
    infer_schema_length=None,
).select("period", total=pl.sum_horizontal(*SERIOUS, ignore_nulls=False).round(4))
data = data.drop("total").join(status, on="period", how="left", validate="1:1")
"""
R_STATUS = """
# The share of all loans comes from the balance by how late it is, as in the tool.
for (sheet in grep("Data", excel_sheets(path), value = TRUE)) {
  found <- suppressMessages(
    read_excel(path, sheet = sheet, col_names = FALSE, col_types = "text")
  )
  if (length(found) == 0) next
  title <- tolower(gsub(" +", " ", trimws(gsub("[*]", " ", found[[1]][1]))))
  if (identical(title, status_title)) raw <- as.matrix(found)
}
first <- which(!is.na(quarter(raw[, 1])))[1]
labels <- tolower(trimws(raw[first - 1, ]))
raw <- raw[!is.na(quarter(raw[, 1])), ]
late <- apply(raw[, match(serious, labels)], 2, number)
data$total <- round(rowSums(late), 4)[match(data$period, quarter(raw[, 1]))]
"""
PYTHON_STATES = """
# One row per place, under a row with the quarters.
header = next(row for row in rows if sum(quarter(cell) is not None for cell in row) > 1)
data = pl.DataFrame(
    [
        {"period": quarter(cell), "state": PLACES[row[0]], "value": number(row[i])}
        for row in rows
        if row[0] in PLACES
        for i, cell in enumerate(header)
        if quarter(cell)
    ],
    infer_schema_length=None,
)
"""
R_STATES = """
# One row per place, under a row with the quarters.
header <- which(rowSums(!is.na(matrix(quarter(raw), nrow = nrow(raw)))) > 1)[1]
periods <- quarter(raw[header, ])
rows <- which(raw[, 1] %in% names(places))
data <- bind_rows(lapply(rows, function(i) {
  tibble(period = periods, state = places[[raw[i, 1]]], value = number(raw[i, ]))
})) |>
  filter(!is.na(period))
"""
PYTHON_END = """
# 3. Choose ----

if START:
    data = data.filter(pl.col("period") >= START)
if END:
    data = data.filter(pl.col("period") <= END)
if not START:
    newest = data["period"].unique().sort(descending=True).head(QUARTERS)
    data = data.filter(pl.col("period").is_in(newest.to_list()))
data = data.sort(SORT, descending=True, nulls_last=True)
print(data)
"""
R_END = """
# 3. Choose ----

if (!is.null(start)) data <- filter(data, period >= start)
if (!is.null(end)) data <- filter(data, period <= end)
if (is.null(start)) {
  newest <- head(sort(unique(data$period), decreasing = TRUE), quarters)
  data <- filter(data, period %in% newest)
}
data <- arrange(data, across(all_of(sort_by), desc))
print(data)
"""


def _r(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, dict):
        pairs = (f"{json.dumps(k)} = {json.dumps(v)}" for k, v in value.items())
        return "c(\n  " + ",\n  ".join(pairs) + "\n)"
    if isinstance(value, list):
        return "c(" + ", ".join(map(json.dumps, value)) + ")"
    return json.dumps(value)


def _python(value: object) -> str:
    if isinstance(value, dict):
        pairs = (f"    {json.dumps(k)}: {json.dumps(v)},\n" for k, v in value.items())
        return "{\n" + "".join(pairs) + "}"
    return "None" if value is None else json.dumps(value)


def _write(
    tool: str,
    about: str,
    settings: tuple[dict[str, object], dict[str, object]],
    bodies: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    header = {
        "about": about,
        "tool": tool,
        "today": f"{datetime.now(UTC):%Y-%m-%d}",
        "site": names.SITE,
        "page": names.LINKS_PAGE,
    }
    python = "\n".join(f"{name} = {_python(v)}" for name, v in settings[0].items())
    r = "\n".join(f"{name} <- {_r(value)}" for name, value in settings[1].items())
    return ReproductionCode(
        tool=tool,
        source_url=names.PAGE,
        scripts=[
            Script(
                language="python",
                code=PYTHON_START.format(**header, settings=python)
                + bodies[0]
                + PYTHON_END,
                packages=["polars", "openpyxl"],
            ),
            Script(
                language="r",
                code=R_START.format(**header, settings=r) + bodies[1] + R_END,
                packages=["dplyr", "httr2", "readxl"],
            ),
        ],
        notes=[
            LICENCE,
            DEBT_NOTICE,
            *notes,
            (
                "The scripts read the newest report, so a later run can give revised "
                "figures. Without a start they keep the newest quarters only."
            ),
        ],
    )


@validate_call(config=ConfigDict(extra="forbid"))
def household_scripts(
    measure: HouseholdMeasure = "balance",
    start: str | None = None,
    end: str | None = None,
) -> ReproductionCode:
    first, last = debt.resolve_range(start, end)
    about = names.HOUSEHOLD[measure]
    title = debt.clean_title(about.sheet)
    added = measure == "delinquent"
    # What the sheets call each column -> its name in `data`.
    late = {label: label.replace(" ", "_").replace("+", "") for label in names.LATE}
    columns = late if added else names.LOAN_COLUMNS
    settings: tuple[dict[str, object], dict[str, object]] = (
        {
            "TITLE": title,
            "COLUMNS": columns,
            "START": first,
            "END": last,
            "QUARTERS": names.DEFAULT_QUARTERS,
            "SORT": ["period"],
        },
        {
            "sheet_title": title,
            "columns": columns,
            "start": first,
            "end": last,
            "quarters": names.DEFAULT_QUARTERS,
            "sort_by": ["period"],
        },
    )
    serious = measure == "seriously_delinquent"
    if serious:
        status = debt.clean_title(names.STATUS_SHEET)
        settings[0].update({"STATUS_TITLE": status, "SERIOUS": list(names.SERIOUS)})
        settings[1].update({"status_title": status, "serious": list(names.SERIOUS)})
    return _write(
        "nyfed_get_household_debt",
        f"Household debt in the United States: {measure.replace('_', ' ')}",
        settings,
        (
            PYTHON_NATION
            + (PYTHON_ADDED if added else PYTHON_STATUS if serious else ""),
            R_NATION + (R_ADDED if added else R_STATUS if serious else ""),
        ),
        [f"Units: {about.units}.", about.definition],
    )


@validate_call(config=ConfigDict(extra="forbid"))
def state_scripts(
    measure: StateMeasure = "debt_per_person",
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ReproductionCode:
    first, last = debt.resolve_range(start, end)
    places = debt.resolve_states(states)
    about = names.BY_STATE[measure]
    title = debt.clean_title(about.sheet)
    codes = {code: name for code, name in names.PLACES.items() if name in places}
    quarters = debt.default_quarters(places)
    order = ["period", "value"]
    settings: tuple[dict[str, object], dict[str, object]] = (
        {
            "TITLE": title,
            "PLACES": codes,
            "START": first,
            "END": last,
            "QUARTERS": quarters,
            "SORT": order,
        },
        {
            "sheet_title": title,
            "places": codes,
            "start": first,
            "end": last,
            "quarters": quarters,
            "sort_by": order,
        },
    )
    return _write(
        "nyfed_get_state_debt",
        f"Household debt in eleven states: {measure.replace('_', ' ')}",
        settings,
        (PYTHON_STATES, R_STATES),
        [f"Units: {about.units}.", about.definition],
    )
