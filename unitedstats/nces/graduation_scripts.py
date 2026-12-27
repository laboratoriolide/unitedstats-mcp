"""Python and R scripts for the graduation rate tools.

They find the newest edition of the table as the tools do. Places, groups and school
years are checked by the tools' own rules, so nothing a caller types becomes code.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.nces.graduation import (
    BOUND_WARNING,
    DEFINITION,
    MEASURE,
    ROUNDING_WARNING,
    RULES_WARNING,
    check_places,
    check_range,
    check_school_year,
    in_words,
)
from unitedstats.nces.graduation_table import (
    AGENCY,
    CURRENT,
    DIGEST,
    GROUPS,
    HEADINGS,
    LICENCE,
    PLACES,
    TABLE,
    Group,
)
from unitedstats.reproduce.schemas import ReproductionCode, Script

STRICT = ConfigDict(extra="forbid")

PYTHON = r'''# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: {agency} (no key)
# Units: percent of students
# Output: `data`, and the raw file in data/raw/

# 0. Setup ----

import re
import urllib.request
from pathlib import Path

import polars as pl
from openpyxl import load_workbook

DIGEST = "{digest}"
{settings}

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


def download(url):
    request = urllib.request.Request(url, headers={{"User-Agent": "unitedstats-script"}})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


# 1. Fetch ----

# The list of the latest version of every table says which edition has this one.
page = download(DIGEST + "current_tables.asp").decode("latin-1")
page = re.sub("<!--.*?-->", "", page, flags=re.S)
edition = max(re.findall(r"d(\d\d)/tables/dt\d\d_219\.46\.asp", page))
path = raw_dir / f"digest_20{{edition}}_table_219.46.xlsx"
path.write_bytes(download(f"{{DIGEST}}d{{edition}}/tables/xls/tabn219.46.xlsx"))

# 2. Prepare ----


def plain(cell):
    """One line, without the marks of footnotes, such as \6\\."""
    text = re.sub(r"\\\d+(,\s*\d+)*\\", "", str("" if cell is None else cell))
    return " ".join(text.split())


table = load_workbook(path, data_only=True).worksheets[0].iter_rows(values_only=True)
lines = [[plain(cell) for cell in row] for row in table]
top = next(i for i, line in enumerate(lines) if line[:2] == ["1", "2"])

# Columns without a heading hold the marks of footnotes.
columns, section = {{}}, ""
for j in range(1, len(lines[top])):
    section = lines[1][j] or section
    headings = [line[j] for line in lines[2:top] if line[j]]
    if not headings:
        continue
    if len(headings) > 1 and headings[-1] == "Total":
        headings.pop()
    total = section.startswith("Total")
    letters = re.sub("[^a-z]", "", headings[-1].lower())
    year = re.search(r"(\d{{4}})- ?(\d\d)", headings[-1] if total else section)
    group = "all_students" if total else NAMES[letters]
    columns[j] = (group, f"{{year[1]}}-{{year[2]}}")

rows = [
    [line[0], *columns[j], line[j]]
    for line in lines[top + 1 :]
    if line[0] in PLACES
    for j in columns
]
data = pl.DataFrame(rows, schema=["place", "group", "school_year", "cell"], orient="row")
# `cell` keeps what the table has in place of a figure: "---" is not available, "‡" is
# reporting standards not met, and ">=90" is all that is told of a small group.
data = data.filter(pl.col("group").is_in(GROUPS)).with_columns(
    pl.col("cell").cast(pl.Float64, strict=False).round(2).alias("value")
)
# NCES prints whole numbers, and rounds a half up.
data = data.with_columns(
    (pl.col("value") + 0.5).floor().cast(pl.Int64).alias("published_as")
)
if NEWEST_ONLY:
    data = data.filter(pl.col("school_year") == pl.col("school_year").max())
if START:
    data = data.filter(pl.col("school_year") >= START)
if END:
    data = data.filter(pl.col("school_year") <= END)
data = data.sort(
    ["school_year", "value"], descending=True, nulls_last=True, maintain_order=True
)
print(data)
'''

R = r"""# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: {agency} (no key)
# Units: percent of students
# Output: `data`, and the raw file in data/raw/

# 0. Setup ----

library(dplyr)
library(httr2)
library(readxl)

digest <- "{digest}"
{settings}

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

download <- function(url, path) {{
  request(url) |>
    req_user_agent("unitedstats-script") |>
    req_perform(path = path)
  path
}}

# 1. Fetch ----

# The list of the latest version of every table says which edition has this one.
page <- readLines(
  download(paste0(digest, "current_tables.asp"), tempfile()),
  warn = FALSE, encoding = "latin1"
)
page <- gsub("(?s)<!--.*?-->", "", paste(page, collapse = "\n"), perl = TRUE)
link <- "d[0-9]{{2}}/tables/dt[0-9]{{2}}_219[.]46[.]asp"
links <- unlist(regmatches(page, gregexpr(link, page, useBytes = TRUE)))
edition <- max(substr(links, 2, 3))
path <- download(
  paste0(digest, "d", edition, "/tables/xls/tabn219.46.xlsx"),
  paste0("data/raw/digest_20", edition, "_table_219.46.xlsx")
)

# 2. Prepare ----

# One line, without the marks of footnotes, such as \6\.
plain <- function(cell) {{
  text <- gsub("\\\\[0-9]+(,\\s*[0-9]+)*\\\\", "", coalesce(cell, ""))
  trimws(gsub("\\s+", " ", text))
}}

table <- suppressMessages(read_excel(path, col_names = FALSE, col_types = "text"))
table <- vapply(table, plain, character(nrow(table)))
top <- which(table[, 1] == "1" & table[, 2] == "2")[1]

# Columns without a heading hold the marks of footnotes.
section <- ""
columns <- list()
for (j in 2:ncol(table)) {{
  if (table[2, j] != "") section <- table[2, j]
  headings <- table[3:(top - 1), j]
  headings <- headings[headings != ""]
  if (length(headings) == 0) next
  heading <- tail(headings, 1)
  if (length(headings) > 1 && heading == "Total") heading <- tail(headings, 2)[1]
  total <- startsWith(section, "Total")
  year <- if (total) heading else section
  columns[[length(columns) + 1]] <- tibble(
    column = j,
    group = if (total) {{
      "all_students"
    }} else {{
      names[[gsub("[^a-z]", "", tolower(heading))]]
    }},
    school_year = sub(".*([0-9]{{4}})- ?([0-9]{{2}}).*", "\\1-\\2", year)
  )
}}

lines <- which(table[, 1] %in% places & seq_len(nrow(table)) > top)
data <- bind_rows(columns) |>
  filter(group %in% groups) |>
  cross_join(tibble(line = lines, place = unname(table[lines, 1]))) |>
  # `cell` keeps what the table has in place of a figure: "---" is not available, the
  # double dagger is reporting standards not met, and ">=90" is all that is told of a
  # small group.
  mutate(
    cell = table[cbind(line, column)],
    value = round(suppressWarnings(as.numeric(cell)), 2),
    # NCES prints whole numbers, and rounds a half up.
    published_as = floor(value + 0.5)
  )
if (newest_only) data <- filter(data, school_year == max(school_year))
if (!is.null(start)) data <- filter(data, school_year >= start)
if (!is.null(end)) data <- filter(data, school_year <= end)
data <- data |>
  arrange(desc(school_year), desc(value), line, column) |>
  select(place, group, school_year, cell, value, published_as)
print(data)
"""


def _r(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return str(value).upper()
    if isinstance(value, dict):
        return "c(\n" + ",\n".join(f'  {k} = "{v}"' for k, v in value.items()) + "\n)"
    if isinstance(value, list):
        return "c(\n" + ",\n".join(f"  {json.dumps(v)}" for v in value) + "\n)"
    return json.dumps(value)


def _python(value: object) -> str:
    if isinstance(value, dict):
        inside = "".join(f'    "{k}": "{v}",\n' for k, v in value.items())
        return f"{{\n{inside}}}"
    if isinstance(value, list):
        return "[\n" + "".join(f"    {json.dumps(v)},\n" for v in value) + "]"
    return json.dumps(value) if isinstance(value, str) else repr(value)


def _write(
    tool: str,
    about: str,
    places: list[str],
    groups: list[Group],
    period: tuple[str | None, str | None],
    newest_only: bool,
) -> ReproductionCode:
    settings = {
        "places": places,
        "groups": groups,
        "start": period[0],
        "end": period[1],
        "newest_only": newest_only,
        # The letters of each group's heading in the table.
        "names": HEADINGS,
    }
    header = {
        "about": about,
        "tool": tool,
        "today": f"{datetime.now(UTC):%Y-%m-%d}",
        "agency": f"NCES, Digest of Education Statistics, table {TABLE}",
        "digest": DIGEST,
    }
    python = PYTHON.format(
        **header,
        settings="\n".join(f"{k.upper()} = {_python(v)}" for k, v in settings.items()),
    )
    r = R.format(
        **header, settings="\n".join(f"{k} <- {_r(v)}" for k, v in settings.items())
    )
    return ReproductionCode(
        tool=tool,
        source_url=CURRENT,
        scripts=[
            Script(language="python", code=python, packages=["polars", "openpyxl"]),
            Script(language="r", code=r, packages=["dplyr", "httr2", "readxl"]),
        ],
        notes=[
            "Units: percent of students. `cell` is the figure as the table has it.",
            f"{LICENCE} Source: {AGENCY}.",
            DEFINITION,
            ROUNDING_WARNING,
            BOUND_WARNING.replace("`bound` is given", "`cell` has '>='"),
            RULES_WARNING,
            (
                "The scripts leave out the table's footnotes: read them in the file. A "
                "later edition of the Digest can have other school years."
            ),
        ],
    )


@validate_call(config=STRICT)
def rates_scripts(
    places: list[str] | None = None,
    by_group: bool = False,
    start: str | None = None,
    end: str | None = None,
) -> ReproductionCode:
    return _write(
        "nces_get_graduation_rates",
        MEASURE,
        check_places(places),
        list(GROUPS if by_group else GROUPS[:1]),
        check_range(start, end),
        False,
    )


@validate_call(config=STRICT)
def states_scripts(
    group: Group = "all_students", school_year: str | None = None
) -> ReproductionCode:
    year = check_school_year(school_year)
    return _write(
        "nces_compare_graduation_rates",
        f"{MEASURE} by state, {in_words(group)}",
        list(PLACES),
        [group],
        (year, year),
        year is None,
    )
