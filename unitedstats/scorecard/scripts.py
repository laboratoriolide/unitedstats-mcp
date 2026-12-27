"""Python and R scripts for the College Scorecard tools.

They read the key from the environment and send it as the tools do, in a header. The
address holds only what passed the tool's checks.
"""

import json
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.core import keys
from unitedstats.reproduce.schemas import ReproductionCode, Script
from unitedstats.scorecard import client, colleges, constants
from unitedstats.scorecard.constants import (
    ABOUT,
    FEW_STUDENTS,
    KEY,
    Control,
    Degree,
    Measure,
    Order,
)

STRICT = ConfigDict(extra="forbid")

PYTHON = """\
{header}
# 0. Setup ----

import json
import os
import urllib.request
from pathlib import Path

import openpyxl
import polars as pl

KEY = os.environ.get("{key}", "").strip()
if not KEY:
    raise SystemExit("Set {key} to your own free key: {signup}")
URL = "{url}"
DICTIONARY = "{dictionary}"
# Measure, field with its value, field with its number of students, name in the
# dictionary, and what to multiply by. Some have a second field, for other colleges.
MEASURES = [
{python_measures}
]

# 1. Fetch, keeping the raw replies ----

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


def fetch(url, name, headers):
    headers = {{"User-Agent": "unitedstats-script", **headers}}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=120) as response:
        (raw_dir / name).write_bytes(response.read())
    return raw_dir / name


# The API gives up to 100 colleges in each page.
colleges, page, total = [], 0, 1
while len(colleges) < total and page < {max_pages}:
    path = fetch(f"{{URL}}&page={{page}}", f"page-{{page}}.json", {{"X-Api-Key": KEY}})
    reply = json.loads(path.read_text(encoding="utf-8"))
    colleges, page = colleges + reply["results"], page + 1
    total = reply["metadata"]["total"]

# The dictionary says the students and years behind each measure.
path = fetch(DICTIONARY, "dictionary.xlsx", {{}})
sheet = openpyxl.load_workbook(path, read_only=True)["{sheet}"]
groups = {{row[0]: row[1] for row in sheet.iter_rows(values_only=True)}}

# 2. Prepare. An empty value is withheld or not reported, never a zero ----

rows = []
for college in colleges:
    for measure, field, students, variable, times in MEASURES:
        value = college[field]
        rows.append(
            {{
                "id": college["id"],
                "name": college["school.name"],
                "measure": measure,
                "value": None if value is None else round(value * times, 2),
                "students": college.get(students),
                "group": None if value is None else groups[variable],
            }}
        )
data = pl.DataFrame(
    rows,
    schema={{
        "id": pl.Int64,
        "name": pl.String,
        "measure": pl.String,
        "value": pl.Float64,
        "students": pl.Int64,
        "group": pl.String,
    }},
    strict=False,
)
# Of the two fields that some measures have, keep the one with a value.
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
library(jsonlite)
library(readxl)

key <- trimws(Sys.getenv("{key}"))
if (key == "") {{
  stop("Set {key} to your own free key: {signup}")
}}
url <- "{url}"
dictionary <- "{dictionary}"
# Measure, field with its value, field with its number of students, name in the
# dictionary, and what to multiply by. Some have a second field, for other colleges.
measures <- tribble(
  ~measure, ~field, ~students, ~variable, ~times,
{r_measures}
)

# 1. Fetch, keeping the raw replies ----

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

# The API gives up to 100 colleges in each page.
colleges <- tibble()
page <- 0
total <- 1
while (nrow(colleges) < total && page < {max_pages}) {{
  path <- paste0("data/raw/page-", page, ".json")
  request(paste0(url, "&page=", page)) |>
    req_user_agent("unitedstats-script") |>
    req_headers("X-Api-Key" = key, .redact = "X-Api-Key") |>
    req_perform() |>
    resp_body_raw() |>
    writeBin(path)
  reply <- fromJSON(path)
  colleges <- bind_rows(colleges, reply$results)
  total <- reply$metadata$total
  page <- page + 1
}}

# The dictionary says the students and years behind each measure.
request(dictionary) |>
  req_user_agent("unitedstats-script") |>
  req_perform(path = "data/raw/dictionary.xlsx")
groups <- read_excel(
  "data/raw/dictionary.xlsx",
  sheet = "{sheet}", col_types = "text"
)

# 2. Prepare. An empty value is withheld or not reported, never a zero ----

data <- lapply(seq_len(nrow(measures)), \\(i) {{
  one <- measures[i, ]
  students <- if (one$students == "") NA else colleges[[one$students]]
  tibble(
    id = colleges$id,
    name = colleges$school.name,
    measure = one$measure,
    value = round(as.numeric(colleges[[one$field]]) * one$times, 2),
    students = as.integer(students),
    group = if_else(
      is.na(value), NA, groups[[2]][match(one$variable, groups[[1]])]
    )
  )
}}) |>
  bind_rows() |>
  # Of the two fields that some measures have, keep the one with a value.
  arrange(is.na(value)) |>
  distinct(id, measure, .keep_all = TRUE)
{prepare}
print(data)
"""


def _measures(chosen: Sequence[Measure]) -> list[tuple[str, str, str, str, int]]:
    return [
        (m, s.field, s.students, s.variable, 100 if ABOUT[m].unit == "Percent" else 1)
        for m in chosen
        for s in ABOUT[m].sources
    ]


def _code(
    tool: str,
    title: str,
    query: dict[str, str],
    measures: Sequence[Measure],
    prepare: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    fields = ["id", "school.name"]
    lines = _measures(measures)
    fields += [field for line in lines for field in line[1:3] if field]
    url = client.address(
        {**query, "fields": ",".join(fields), "per_page": str(constants.PER_PAGE)}
    )
    signup = keys.KEYS[KEY].signup
    header = (
        f"# {title}\n"
        f"# Written by UnitedStats ({tool}) on {datetime.now(UTC):%Y-%m-%d}\n"
        f"# Source: {constants.AGENCY}\n"
        f"# {constants.PAGE}\n"
        f"# It needs your own free key, in the environment variable {KEY}:\n"
        f"# {signup}\n"
        "# Output: `data`, and the raw replies in data/raw/\n"
    )
    common = {
        "header": header,
        "key": KEY,
        "signup": signup,
        "url": url,
        "dictionary": constants.DICTIONARY,
        "sheet": constants.DICTIONARY_SHEET,
        "max_pages": constants.MAX_PAGES,
    }
    listed = [", ".join(map(json.dumps, line)) for line in lines]
    python = PYTHON.format(
        **common,
        python_measures="\n".join(f"    ({line})," for line in listed),
        prepare=prepare[0].strip("\n"),
    )
    r = R.format(
        **common,
        r_measures=",\n".join(f"  {line}" for line in listed),
        prepare=prepare[1].strip("\n"),
    )
    units = "; ".join(f"{m}, {ABOUT[m].unit.lower()}" for m in measures)
    return ReproductionCode(
        tool=tool,
        source_url=url,
        scripts=[
            Script(language="python", code=python, packages=["openpyxl", "polars"]),
            Script(
                language="r",
                code=r,
                packages=["dplyr", "httr2", "jsonlite", "readxl"],
            ),
        ],
        notes=[
            f"Units: {units}.",
            *(f"{m}: {ABOUT[m].covers}" for m in measures),
            colleges.YEARS,
            *notes,
            (
                "A later run can return other figures: the department updates them a few "
                "times a year."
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
        client.ids_query(ids),
        chosen,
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
    query, code = colleges.compare_query(state, degree, control)
    highest = order == "highest"
    return _code(
        "scorecard_compare_state",
        f"Colleges of {code}: {measure}",
        query,
        [measure],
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
