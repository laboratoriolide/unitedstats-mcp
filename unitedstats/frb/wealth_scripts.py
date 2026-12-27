"""Python and R scripts for frb_get_wealth_distribution.

Every argument is a whole number or one of a fixed set of words, so nothing a caller can
type becomes code.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.archive.pins import Pins
from unitedstats.frb import constants
from unitedstats.frb.wealth import (
    COLUMNS,
    LEVEL_UNITS,
    PAGE,
    TITLE,
    URL,
    By,
    Component,
    resolve_years,
    warnings_for,
)
from unitedstats.reproduce.schemas import ReproductionCode, Script

PYTHON = """\
{header}
# 0. Setup ----

import urllib.request
import zipfile
from pathlib import Path

import polars as pl

URL = "{url}"
FILE = "dfa-{word}"
COLUMN = "{column}"
START_YEAR = {start}
END_YEAR = {end}
# Newest quarters to keep, or None for all.
LATEST = {latest}
# Groups added up from those of the file.
COMBINED = {combined}

# 1. Fetch, keeping the raw file ----

path = Path("data/raw/dfa.zip")
path.parent.mkdir(parents=True, exist_ok=True)
request = urllib.request.Request(URL, headers={{"User-Agent": "unitedstats-script"}})
with urllib.request.urlopen(request, timeout=120) as response:
    path.write_bytes(response.read())
with zipfile.ZipFile(path) as archive:
    levels = pl.read_csv(archive.read(f"{{FILE}}-levels.csv"))

# 2. Prepare ----

groups = levels.select(
    period=pl.col("Date").str.replace(":", "-"),
    group=pl.col("Category"),
    level=pl.col(COLUMN),
)
added = [
    groups.filter(pl.col("group").is_in(parts))
    .group_by("period")
    .agg(pl.col("level").sum())
    .select("period", pl.lit(name).alias("group"), "level")
    for name, parts in COMBINED.items()
]
own = groups["group"].unique().to_list()
everyone = pl.col("level").filter(pl.col("group").is_in(own))
year = pl.col("period").str.slice(0, 4).cast(pl.Int32)
data = (
    pl.concat([groups, *added])
    # `share` is the percent of all households together, as the Board publishes it.
    .with_columns(
        share=(100 * pl.col("level") / everyone.sum().over("period")).round(1)
    )
    .filter(year.is_between(START_YEAR, END_YEAR))
    .sort("period", descending=True, maintain_order=True)
)
if LATEST:
    newest = data["period"].unique().sort(descending=True).head(LATEST)
    data = data.filter(pl.col("period").is_in(newest.to_list()))
print(data)
"""

R = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
library(readr)

url <- "{url}"
file <- "dfa-{word}"
column <- "{column}"
start_year <- {start}
end_year <- {end}
# Newest quarters to keep, or Inf for all.
latest <- {r_latest}
# Groups added up from those of the file.
combined <- list({r_combined})

# 1. Fetch, keeping the raw file ----

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
path <- "data/raw/dfa.zip"
request(url) |>
  req_user_agent("unitedstats-script") |>
  req_perform(path = path)
levels <- read_csv(unz(path, paste0(file, "-levels.csv")), show_col_types = FALSE)

# 2. Prepare ----

groups <- levels |>
  transmute(
    period = sub(":", "-", Date),
    group = Category,
    level = .data[[column]]
  )
# `share` is the percent of all households together, as the Board publishes it.
totals <- groups |>
  summarise(total = sum(level), .by = period)
added <- bind_rows(lapply(names(combined), function(name) {{
  groups |>
    filter(group %in% combined[[name]]) |>
    summarise(level = sum(level), .by = period) |>
    mutate(group = name)
}}))
data <- bind_rows(groups, added) |>
  left_join(totals, by = join_by(period)) |>
  mutate(share = round(100 * level / total, 1)) |>
  select(period, group, level, share) |>
  filter(between(as.integer(substr(period, 1, 4)), start_year, end_year)) |>
  arrange(desc(period)) |>
  filter(dense_rank(desc(period)) <= latest)
print(data)
"""

# In the words of the file, which the scripts read.
TOP_GROUPS = {
    "Top 1%": ["TopPt1", "RemainingTop1"],
    "Top 10%": ["TopPt1", "RemainingTop1", "Next9"],
}


# Pins is a class of our own, so a caller cannot send one.
@validate_call(config=ConfigDict(extra="forbid", arbitrary_types_allowed=True))
def wealth_scripts(
    by: By = "wealth",
    component: Component = "net_worth",
    start_year: int | None = None,
    end_year: int | None = None,
    latest: int | None = None,
    pins: Pins | None = None,
) -> ReproductionCode:
    if pins:
        end_year = end_year or pins.day.year
    start, end = resolve_years(start_year, end_year, latest)
    url = pins.url("frb-dfa", TITLE) if pins else URL
    column = COLUMNS[component]
    combined = TOP_GROUPS if by == "wealth" else {}
    shared = {
        "header": (
            f"# {column} of households by {by}, {start} to {end}\n"
            "# Written by UnitedStats (frb_get_wealth_distribution) on "
            f"{datetime.now(UTC):%Y-%m-%d}\n"
            f"# Source: {constants.AGENCY} (no key)\n"
            "# Output: `data`, and the raw file in data/raw/\n"
        ),
        "url": url,
        "word": "networth" if by == "wealth" else by,
        "column": column,
        "start": start,
        "end": end,
    }
    result = ReproductionCode(
        tool="frb_get_wealth_distribution",
        source_url=url,
        scripts=[
            Script(
                language="python",
                code=PYTHON.format(
                    **shared, latest=latest, combined=json.dumps(combined, indent=4)
                ),
                packages=["polars"],
            ),
            Script(
                language="r",
                code=R.format(
                    **shared,
                    r_latest=latest or "Inf",
                    r_combined=", ".join(
                        f"{json.dumps(name)} = c({', '.join(map(json.dumps, parts))})"
                        for name, parts in combined.items()
                    ),
                ),
                packages=["dplyr", "httr2", "readr"],
            ),
        ],
        notes=[
            f"Units: `level` is in {LEVEL_UNITS.lower()}; `share` is a percent.",
            (
                "`group` has the file's own words: TopPt1 is the top 0.1%, "
                "RemainingTop1 the next 0.9%, and pct80to99 the 80th to 99th "
                f"percentile. The groups are explained at {PAGE}."
            ),
            *warnings_for(by, component),
            constants.LICENCE,
        ],
    )
    return pins.fix(result) if pins else result
