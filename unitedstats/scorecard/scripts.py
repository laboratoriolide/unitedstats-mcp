"""Python and R scripts for the College Scorecard tools.

They find the newest file on the department's page, as the tools do. The page has no
other edition, so a script run later can read a newer one.
"""

import json
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.reproduce.schemas import ReproductionCode, Script
from unitedstats.scorecard import colleges, constants
from unitedstats.scorecard.constants import (
    ABOUT,
    FEW_STUDENTS,
    Control,
    Degree,
    Measure,
    Order,
)

STRICT = ConfigDict(extra="forbid")

PYTHON = """\
{header}
# 0. Setup ----

import re
import urllib.request
import zipfile
from pathlib import Path

import openpyxl
import polars as pl

PAGE = "{page}"
LINK = r"{link}"
DICTIONARY = "{dictionary}"
# Measure, column with its value, column with its number of students, and what to
# multiply by. Some have a second column, for other colleges.
MEASURES = [
{python_measures}
]

# 1. Fetch ----

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


def download(url):
    request = urllib.request.Request(url, headers={{"User-Agent": "unitedstats-script"}})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


# The name of the file has the date of its edition.
link = re.search(LINK, download(PAGE).decode("utf-8", "replace"))
if link is None:
    raise SystemExit(f"{{PAGE}} no longer links to the file")
path = raw_dir / link[0].rsplit("/", 1)[1]
path.write_bytes(download(link[0]))
print("Edition:", path.name)
with zipfile.ZipFile(path) as archive:
    member = next(n for n in archive.namelist() if re.fullmatch(r"[^/]+[.]csv", n))
    columns = ["UNITID", "INSTNM", "STABBR", "PREDDEG", "CONTROL", "CURROPER"]
    columns += [column for m in MEASURES for column in m[1:3] if column]
    table = pl.read_csv(
        archive.read(member), columns=columns, infer_schema=False, encoding="utf8-lossy"
    )

# The dictionary says the students and years behind each measure.
path = raw_dir / "CollegeScorecardDataDictionary.xlsx"
path.write_bytes(download(DICTIONARY))
sheet = openpyxl.load_workbook(path, read_only=True)["{sheet}"]
groups = {{row[0]: row[1] for row in sheet.iter_rows(values_only=True)}}

# 2. Prepare. PS is withheld for privacy and NA not reported: neither is a zero ----


def number(column):
    return pl.col(column).cast(pl.Float64, strict=False)


{choose}
data = pl.concat(
    table.select(
        id=pl.col("UNITID").cast(pl.Int64),
        name="INSTNM",
        measure=pl.lit(measure),
        value=(number(column) * times).round(2),
        students=(number(students) if students else pl.lit(None)).cast(pl.Int64),
        group=pl.when(number(column).is_not_null()).then(pl.lit(groups[column])),
    )
    for measure, column, students, times in MEASURES
)
# Of the two columns that some measures have, keep the one with a value.
data = data.sort(pl.col("value").is_null(), maintain_order=True).unique(
    ["id", "measure"], keep="first", maintain_order=True
)
{prepare}
print(data)
"""

R = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
library(readxl)

page <- "{page}"
link <- "{r_link}"
dictionary <- "{dictionary}"
# Measure, column with its value, column with its number of students, and what to
# multiply by. Some have a second column, for other colleges.
measures <- tribble(
  ~measure, ~column, ~students, ~times,
{r_measures}
)

# 1. Fetch ----

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

download <- function(url, path) {{
  request(url) |>
    req_user_agent("unitedstats-script") |>
    req_perform(path = path)
  path
}}

# The name of the file has the date of its edition.
html <- paste(readLines(download(page, tempfile()), warn = FALSE), collapse = " ")
url <- regmatches(html, regexpr(link, html))
if (length(url) == 0) stop(page, " no longer links to the file")
message("Edition: ", basename(url))
path <- download(url, file.path("data/raw", basename(url)))
member <- grep("^[^/]+[.]csv$", unzip(path, list = TRUE)$Name, value = TRUE)
file <- unzip(path, member, exdir = tempdir())

# The file has over 3,000 columns. "NULL" skips those that are not needed.
header <- scan(
  file, "", sep = ",", nlines = 1, quiet = TRUE, fileEncoding = "UTF-8-BOM"
)
columns <- c(
  "UNITID", "INSTNM", "STABBR", "PREDDEG", "CONTROL", "CURROPER",
  measures$column, measures$students
)
table <- read.csv(
  file, header = FALSE, skip = 1, col.names = header, check.names = FALSE,
  colClasses = if_else(header %in% columns, "character", "NULL"),
  na.strings = c("NA", "PS"), encoding = "UTF-8"
)

# The dictionary says the students and years behind each measure.
groups <- read_excel(
  download(dictionary, "data/raw/CollegeScorecardDataDictionary.xlsx"),
  sheet = "{sheet}", col_types = "text"
)

# 2. Prepare. PS is withheld for privacy and NA not reported: neither is a zero ----

{r_choose}
data <- lapply(seq_len(nrow(measures)), \\(i) {{
  one <- measures[i, ]
  tibble(
    id = as.integer(table$UNITID),
    name = table$INSTNM,
    measure = one$measure,
    value = round(as.numeric(table[[one$column]]) * one$times, 2),
    students = as.integer(if (one$students == "") NA else table[[one$students]]),
    group = if_else(is.na(value), NA, groups[[2]][match(one$column, groups[[1]])])
  )
}}) |>
  bind_rows() |>
  # Of the two columns that some measures have, keep the one with a value.
  arrange(is.na(value)) |>
  distinct(id, measure, .keep_all = TRUE)
{prepare}
print(data)
"""


def _code(
    tool: str,
    title: str,
    measures: Sequence[Measure],
    choose: tuple[str, str],
    prepare: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    header = (
        f"# {title}\n"
        f"# Written by UnitedStats ({tool}) on {datetime.now(UTC):%Y-%m-%d}\n"
        f"# {constants.NOTICE}\n"
        f"# {constants.PAGE}\n"
        "# Output: `data`, and the files in data/raw/\n"
    )
    listed = [
        ", ".join(
            map(json.dumps, (m, *s, 100 if ABOUT[m].unit == "Percent" else 1)),
        )
        for m in measures
        for s in ABOUT[m].sources
    ]
    common = {
        "header": header,
        "page": constants.PAGE,
        "dictionary": constants.DICTIONARY,
        "sheet": constants.DICTIONARY_SHEET,
    }
    python = PYTHON.format(
        **common,
        link=constants.LINK,
        python_measures="\n".join(f"    ({line})," for line in listed),
        choose=choose[0],
        prepare=prepare[0].strip("\n"),
    )
    r = R.format(
        **common,
        r_link=constants.LINK.replace("\\d", "[0-9]").replace("\\.", "[.]"),
        r_measures=",\n".join(f"  {line}" for line in listed),
        r_choose=choose[1],
        prepare=prepare[1].strip("\n"),
    )
    units = "; ".join(f"{m}, {ABOUT[m].unit.lower()}" for m in measures)
    return ReproductionCode(
        tool=tool,
        source_url=constants.PAGE,
        scripts=[
            Script(language="python", code=python, packages=["openpyxl", "polars"]),
            Script(language="r", code=r, packages=["dplyr", "httr2", "readxl"]),
        ],
        notes=[
            f"Units: {units}.",
            *(f"{m}: {ABOUT[m].covers}" for m in measures),
            colleges.YEARS,
            *notes,
            (
                "It reads the newest edition, and prints its file, whose name ends in "
                "the month, day and year. A later one can have other figures."
            ),
        ],
    )


def _warnings(measures: Sequence[Measure]) -> list[str]:
    notes = colleges.warnings_for(measures)
    if any(ABOUT[m].whole_university for m in measures):
        notes.append(
            "Debt and earnings are one figure for the whole university, all its "
            "campuses together."
        )
    if "earnings_4_years_after_completing" in measures:
        notes.append(constants.ERRATUM)
    return notes


COLLEGES_PY = """
# The colleges and measures in the order asked for.
ids = {ids}
names = list(dict.fromkeys(m[0] for m in MEASURES))
data = data.sort(
    pl.col("id").replace_strict(ids, range(len(ids))),
    pl.col("measure").replace_strict(names, range(len(names))),
)
"""
COLLEGES_R = """
# The colleges and measures in the order asked for.
ids <- c({ids})
data <- data |>
  arrange(match(id, ids), match(measure, unique(measures$measure)))
"""


@validate_call(config=STRICT)
def colleges_scripts(
    ids: list[int], measures: list[Measure] | None = None
) -> ReproductionCode:
    ids, chosen = colleges.check_ids(ids), colleges.check_measures(measures)
    text = ", ".join(map(str, ids))
    return _code(
        "scorecard_get_colleges",
        "Costs, admission and results of US colleges",
        chosen,
        (
            f'table = table.filter(pl.col("UNITID").cast(pl.Int64).is_in([{text}]))',
            f"table <- table |> filter(UNITID %in% c({text}))",
        ),
        (COLLEGES_PY.format(ids=f"[{text}]"), COLLEGES_R.format(ids=text)),
        _warnings(chosen),
    )


STATE_PY = """
# Without a figure, or with one on too few students, a college has no place in the order.
data = data.filter(
    pl.col("value").is_not_null(), pl.col("students").fill_null({few}) >= {few}
).sort(["value", "name"], descending=[{descending}, False])
"""
STATE_R = """
# Without a figure, or with one on too few students, a college has no place in the order.
data <- data |>
  filter(!is.na(value), coalesce(students, {few}L) >= {few}) |>
  arrange({order}, name)
"""


@validate_call(config=STRICT)
def state_scripts(
    state: str,
    measure: Measure,
    degree: Degree = "bachelor",
    control: Control | None = None,
    order: Order = "highest",
    limit: int = 25,
) -> ReproductionCode:
    asked = colleges.kind(state, degree, control)
    # Open colleges of the state, by the undergraduate award that they give most.
    codes = {
        "STABBR": asked.state,
        "PREDDEG": asked.main_degree,
        "CURROPER": 1,
        **({} if asked.control is None else {"CONTROL": asked.control}),
    }
    highest = order == "highest"
    return _code(
        "scorecard_compare_state",
        f"Colleges of {asked.state}: {measure}",
        [measure],
        (
            "table = table.filter("
            + ", ".join(f'pl.col("{c}") == "{v}"' for c, v in codes.items())
            + ")",
            "table <- table |> filter("
            + ", ".join(f'{c} == "{v}"' for c, v in codes.items())
            + ")",
        ),
        (
            STATE_PY.format(few=FEW_STUDENTS, descending=highest),
            STATE_R.format(
                few=FEW_STUDENTS, order="desc(value)" if highest else "value"
            ),
        ),
        [
            colleges.NOT_A_RANKING,
            *_warnings([measure]),
            "The scripts keep every college with a figure: `limit` does not apply.",
        ],
    )
