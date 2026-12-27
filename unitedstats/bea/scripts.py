"""Python and R scripts for the BEA tools.

They ask the same API with the reader's own key, read from BEA_API_KEY and never written
in the script or in the file it saves. The table, the lines and the places are checked
first, so nothing a caller types can become code.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.bea import api, regional, tables
from unitedstats.core import keys
from unitedstats.reproduce.schemas import ReproductionCode, Script

STRICT = ConfigDict(extra="forbid")
# A longer list of years is asked for as all of them.
MAX_LISTED = 30

# BEA repeats the request in its answer, and the request holds the key. Both scripts keep
# only the results, and hide the key in what BEA says about an error.
PYTHON_FETCH = """\
{header}
# 0. Setup ----

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import polars as pl

KEY = os.environ.get("BEA_API_KEY", "").strip()
if not KEY:
    raise SystemExit("Set BEA_API_KEY to your own free BEA key: {signup}")
URL = "{url}"
REQUEST = {request}
{settings}
# 1. Fetch, keeping the answer without the key ----

query = urllib.parse.urlencode({{"UserID": KEY, **REQUEST}})
request = urllib.request.Request(
    f"{{URL}}?{{query}}", headers={{"User-Agent": "unitedstats-script"}}
)
with urllib.request.urlopen(request, timeout=120) as response:
    answer = json.loads(response.read().decode("utf-8", errors="replace"))["BEAAPI"]
results = answer.get("Results") or {{}}
if not results.get("Data"):
    error = str(results.get("Error") or answer.get("Error"))
    raise SystemExit("BEA sent no data: " + error.replace(KEY, "<key>"))
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)
(raw_dir / "bea_{name}.json").write_text(json.dumps(results), encoding="utf-8")

# 2. Prepare ----

"""

R_FETCH = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
library(jsonlite)

key <- trimws(Sys.getenv("BEA_API_KEY"))
if (key == "") stop("Set BEA_API_KEY to your own free BEA key: {signup}")
url <- "{url}"
{settings}
# 1. Fetch, keeping the answer without the key ----

answer <- request(url) |>
  req_user_agent("unitedstats-script") |>
  req_url_query(
    UserID = key,
{request}
  ) |>
  req_perform() |>
  resp_body_string() |>
  fromJSON()
results <- answer$BEAAPI$Results
if (is.null(results$Data)) {{
  error <- toJSON(c(results$Error, answer$BEAAPI$Error), auto_unbox = TRUE)
  stop("BEA sent no data: ", gsub(key, "<key>", error, fixed = TRUE))
}}
dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
write_json(results, "data/raw/bea_{name}.json", auto_unbox = TRUE)

# 2. Prepare ----

"""

# `value` is in `unit`, times ten to the power of `unit_mult`.
PYTHON_NATIONAL = """\
data = pl.DataFrame(
    [
        {{
            "line": int(row["LineNumber"]),
            "label": row["LineDescription"],
            "series_code": row["SeriesCode"],
            "year": int(row["TimePeriod"][:4]),
            # Q3 for a quarter, M11 for a month, and nothing for a year.
            "part": row["TimePeriod"][4:],
            "value": row["DataValue"].replace(",", ""),
            "unit": row["CL_UNIT"],
            # The value is times ten to this power: 6 for millions.
            "unit_mult": int(row["UNIT_MULT"]),
        }}
        for row in results["Data"]
        if not LINES or int(row["LineNumber"]) in LINES
    ]
)
# BEA writes codes such as (NA) where it gives no number; they become null.
data = data.with_columns(
    pl.col("value").cast(pl.Float64, strict=False),
    # 2026-Q3 for a quarter, 2026-11 for a month, and 2026 for a year.
    pl.when(pl.col("part").str.starts_with("M"))
    .then(
        pl.format("{{}}-{{}}", "year", pl.col("part").str.slice(1).str.zfill(2))
    )
    .when(pl.col("part") != "")
    .then(pl.format("{{}}-{{}}", "year", "part"))
    .otherwise(pl.col("year").cast(pl.String))
    .alias("period"),
).drop("part")
{keep}data = data.sort(["line", "period"], descending=[False, True])
print(data)
"""

R_NATIONAL = """\
# BEA writes codes such as (NA) where it gives no number; they become NA.
data <- as_tibble(results$Data) |>
  transmute(
    line = as.integer(LineNumber),
    label = LineDescription,
    series_code = SeriesCode,
    year = as.integer(substr(TimePeriod, 1, 4)),
    # 2026-Q3 for a quarter, 2026-11 for a month, and 2026 for a year.
    period = case_when(
      grepl("M", TimePeriod) ~
        sprintf("%d-%02d", year, suppressWarnings(as.integer(substr(TimePeriod, 6, 7)))),
      grepl("Q", TimePeriod) ~ sub("Q", "-Q", TimePeriod),
      TRUE ~ TimePeriod
    ),
    value = suppressWarnings(as.numeric(gsub(",", "", DataValue))),
    unit = CL_UNIT,
    # The value is times ten to this power: 6 for millions.
    unit_mult = as.integer(UNIT_MULT)
  ) |>
  filter(length(lines) == 0 | line %in% lines)
{keep}data <- arrange(data, line, desc(period))
print(data)
"""

PYTHON_STATE = """\
# BEA writes codes such as (NA) where it gives no number; they become null.
data = (
    pl.DataFrame(
        [
            {{
                # An asterisk after a name points to a note.
                "area": row["GeoName"].rstrip(" *"),
                "year": int(row["TimePeriod"][:4]),
                "period": row["TimePeriod"].replace("Q", "-Q"),
                "value": row["DataValue"].replace(",", ""),
                "unit": row["CL_UNIT"],
                # The value is times ten to this power: 6 for millions.
                "unit_mult": int(row["UNIT_MULT"]),
            }}
            for row in results["Data"]
        ]
    )
    .with_columns(pl.col("value").cast(pl.Float64, strict=False))
    .filter(pl.col("area").is_in(AREAS))
    .sort(["area", "period"])
)
{change}{keep}data = data.sort(["period", "value"], descending=True, nulls_last=True)
print(data)
"""

R_STATE = """\
# BEA writes codes such as (NA) where it gives no number; they become NA.
data <- as_tibble(results$Data) |>
  transmute(
    # An asterisk after a name points to a note.
    area = sub("[ *]+$", "", GeoName),
    year = as.integer(substr(TimePeriod, 1, 4)),
    period = sub("Q", "-Q", TimePeriod),
    value = suppressWarnings(as.numeric(gsub(",", "", DataValue))),
    unit = CL_UNIT,
    # The value is times ten to this power: 6 for millions.
    unit_mult = as.integer(UNIT_MULT)
  ) |>
  filter(area %in% areas) |>
  arrange(area, period)
{change}{keep}data <- arrange(data, desc(period), desc(value))
print(data)
"""

PYTHON_CHANGE = """\
# Percent change from the period before, which has no meaning from zero or below.
before = pl.col("value").shift(1).over("area")
data = data.with_columns(
    pl.when(before > 0)
    .then((100 * (pl.col("value") / before - 1)).round(1))
    .alias("percent_change")
)
"""
R_CHANGE = """\
# Percent change from the period before, which has no meaning from zero or below.
data <- data |>
  mutate(before = lag(value), .by = area) |>
  mutate(
    percent_change = if_else(before > 0, round(100 * (value / before - 1), 1), NA)
  ) |>
  select(-before)
"""


def _keep(window: tables.Window) -> tuple[str, str]:
    """Python and R lines that keep the periods the tool returns."""
    if not window.dated:
        n = window.last_n
        return (
            (
                f'# Keep the newest periods.\nnewest = data["period"].unique().sort()'
                f'[-{n}:]\ndata = data.filter(pl.col("period").is_in(newest.to_list()))\n'
            ),
            (
                f"# Keep the newest periods.\nnewest <- tail(sort(unique(data$period)), {n})"
                "\ndata <- filter(data, period %in% newest)\n"
            ),
        )
    first, last = window.start_year or 0, window.end_year or 9999
    return (
        (
            "# Keep the years asked for.\n"
            f'data = data.filter(pl.col("year").is_between({first}, {last}))\n'
        ),
        (
            "# Keep the years asked for.\n"
            f"data <- filter(data, between(year, {first}, {last}))\n"
        ),
    )


def _result(
    tool: str,
    title: str,
    name: str,
    params: dict[str, str],
    settings: tuple[str, str],
    bodies: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    signup = keys.KEYS[api.KEY].signup
    header = (
        f"# BEA: {title}\n"
        f"# Written by UnitedStats ({tool}) on {datetime.now(UTC):%Y-%m-%d}\n"
        "# Source: U.S. Bureau of Economic Analysis, BEA Data API\n"
        f"# Needs your own free key in {api.KEY}: {signup}\n"
        "# Output: `data`, and the answer without the key in data/raw/\n"
    )
    shared = {"header": header, "url": api.API_URL, "name": name, "signup": signup}
    params = {"method": "GetData", **params, "ResultFormat": "JSON"}
    python = PYTHON_FETCH.format(
        **shared,
        request=json.dumps(params, indent=4).replace('"\n}', '",\n}'),
        settings=settings[0],
    )
    r = R_FETCH.format(
        **shared,
        request=",\n".join(f'    {k} = "{v}"' for k, v in params.items()),
        settings=settings[1],
    )
    return ReproductionCode(
        tool=tool,
        source_url=api.API_URL,
        scripts=[
            Script(language="python", code=python + bodies[0], packages=["polars"]),
            Script(
                language="r",
                code=r + bodies[1],
                packages=["dplyr", "httr2", "jsonlite"],
            ),
        ],
        notes=[
            f"The scripts need your own free BEA key in {api.KEY}: {signup}",
            (
                "BEA revises these figures, so a later run can return others. Keep "
                "data/raw/ to repeat today's result."
            ),
            "Units: each value is in `unit`, times ten to the power of `unit_mult`.",
            *notes,
            api.NOTICE,
        ],
    )


@validate_call(config=STRICT)
def table_scripts(
    table: str,
    lines: list[int] | None = None,
    frequency: tables.Frequency = "Q",
    last_n: int = 4,
    start_year: int | None = None,
    end_year: int | None = None,
) -> ReproductionCode:
    table = tables.national(table)
    window = tables.window(last_n, start_year, end_year)
    chosen = sorted(set(lines or []))
    r_lines = ", ".join(map(str, chosen))
    keep_python, keep_r = _keep(window)
    years = "ALL"
    if start_year and end_year and end_year - start_year < MAX_LISTED:
        years = ",".join(map(str, range(start_year, end_year + 1)))
    note = (
        "BEA gives most quarterly and monthly amounts seasonally adjusted at annual "
        "rates: do not add periods up."
    )
    return _result(
        "bea_get_table",
        tables.NATIONAL_TABLES[table],
        f"{table}_{frequency}",
        {
            "datasetname": tables.dataset(table),
            "TableName": table,
            "Frequency": frequency,
            "Year": years,
        },
        (
            f"LINES = {chosen}  # an empty list keeps every line\n",
            f"lines <- c({r_lines})  # an empty vector keeps every line\n",
        ),
        (
            PYTHON_NATIONAL.format(keep=keep_python),
            R_NATIONAL.format(keep=keep_r),
        ),
        [note] if frequency != "A" else [],
    )


@validate_call(config=STRICT)
def state_scripts(
    table: str,
    line: int,
    states: list[str] | None = None,
    last_n: int = 1,
    start_year: int | None = None,
    end_year: int | None = None,
    percent_change: bool = False,
) -> ReproductionCode:
    areas = tables.areas(states) or [tables.NATION, *tables.STATES]
    table = tables.state(table)
    window = tables.window(last_n, start_year, end_year)
    keep_python, keep_r = _keep(window)
    recent = not window.dated and window.recent(4 if table.startswith("SQ") else 1)
    python_areas = json.dumps(areas, indent=4).replace('"\n]', '",\n]')
    r_areas = "c(\n" + ",\n".join(f'  "{a}"' for a in areas) + "\n)"
    return _result(
        "bea_get_state_data",
        f"table {table}, {tables.STATE_TABLES[table]}, line {line}",
        f"{table}_{line}",
        {
            "datasetname": "Regional",
            "TableName": table,
            "LineCode": str(line),
            "GeoFips": "STATE",
            "Year": f"LAST{tables.RECENT_YEARS}" if recent else "ALL",
        },
        (f"AREAS = {python_areas}\n", f"areas <- {r_areas}\n"),
        (
            PYTHON_STATE.format(
                change=PYTHON_CHANGE if percent_change else "", keep=keep_python
            ),
            R_STATE.format(change=R_CHANGE if percent_change else "", keep=keep_r),
        ),
        [
            "The scripts list places from the highest to the lowest value.",
            *regional.warnings(
                table, "dollars", window.dated or last_n > 1, percent_change
            ),
        ],
    )
