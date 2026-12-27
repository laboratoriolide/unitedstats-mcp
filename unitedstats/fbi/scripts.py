"""Python and R scripts for fbi_get_reported_crime. They read the key where they run.

The place and the months passed the tool's own checks, so nothing a caller types
becomes code.
"""

from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.fbi import crime as reports
from unitedstats.fbi.client import path_of
from unitedstats.fbi.constants import (
    AGENCY,
    API,
    DEFAULT_MONTHS,
    KEY,
    LOW_COVERAGE,
    NOTICE,
    OFFENSES,
    Crime,
)
from unitedstats.reproduce.schemas import ReproductionCode, Script

HEADER = """\
# {title}: offenses reported to police by month ({place})
# Written by UnitedStats (fbi_get_reported_crime) on {today}
# Source: {agency}, Crime Data API
# Needs your own free key in the environment variable {key}, from
# https://api.data.gov/signup/
# Output: `data`, and the raw reply in data/raw/

# 0. Setup ----

"""

PYTHON = """\
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

import polars as pl

URL = "{url}"
# Empty: up to the newest month that agencies serving {low:g} percent of the people
# reported, and {count} months in all.
START, END = "{start}", "{end}"

key = os.environ.get("{key}", "").strip()
if not key:
    raise SystemExit("Set {key} to your own key: https://api.data.gov/signup/")

# 1. Fetch, keeping the raw reply ----

request = urllib.request.Request(URL, headers={{"User-Agent": "unitedstats-script"}})
# The key is not sent on if the address redirects elsewhere.
request.add_unredirected_header("X-Api-Key", key)
# The API is unavailable (503) for moments at a time, so try up to three times.
for wait in (2, 4, None):
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
        break
    except urllib.error.HTTPError as error:
        if error.code == 403:
            raise SystemExit("The FBI did not accept the key in {key}") from None
        if error.code != 503 or wait is None:
            raise
        time.sleep(wait)
try:
    reply = json.loads(raw)
except ValueError:
    raise SystemExit("The FBI sent an error in place of figures. Try again") from None
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)
(raw_dir / "{file}.json").write_bytes(raw)

# 2. Prepare ----

counts, rates = reply["offenses"]["actuals"], reply["offenses"]["rates"]
# The counts are only of the place asked for.
place = next(name for name in counts if name.endswith(" Offenses"))[: -len(" Offenses")]
people = reply["populations"]
columns = {{
    "offenses": counts[f"{{place}} Offenses"],
    "rate": rates[f"{{place}} Offenses"],
    "clearances": counts[f"{{place}} Clearances"],
    "covered_population": people["participated_population"][place],
    "population": people["population"][place],
}}
months = list(columns["offenses"])
data = (
    pl.DataFrame(
        {{"month": months}}
        | {{name: [v.get(m) for m in months] for name, v in columns.items()}},
        strict=False,
    )
    # The FBI writes November 2026 as 11-2026.
    .with_columns(pl.col("month").str.replace(r"(\\d+)-(\\d+)", "$2-$1"))
    .with_columns(
        coverage_percent=100 * pl.col("covered_population") / pl.col("population"),
        cleared_percent=100 * pl.col("clearances") / pl.col("offenses"),
    )
    .sort("month", descending=True)
)
covered = data.filter(
    pl.col("offenses").is_not_null()
    & (pl.col("coverage_percent").fill_nan(None).fill_null(100) >= {low})
)
last = END or covered["month"].max() or data["month"].max()
data = data.filter(pl.col("month") >= START, pl.col("month") <= last)
if not START:
    data = data.head({count})
print(place)
print(data)
"""

R = """\
library(dplyr)
library(httr2)
library(jsonlite)

url <- "{url}"
# Empty: up to the newest month that agencies serving {low:g} percent of the people
# reported, and {count} months in all.
start <- "{start}"
end <- "{end}"

key <- trimws(Sys.getenv("{key}"))
if (key == "") stop("Set {key} to your own key: https://api.data.gov/signup/")

# 1. Fetch, keeping the raw reply ----

raw <- request(url) |>
  req_user_agent("unitedstats-script") |>
  req_headers(`X-Api-Key` = key, .redact = "X-Api-Key") |>
  # The key is not sent on if the address redirects elsewhere.
  req_options(followlocation = FALSE) |>
  # The API is unavailable (503) for moments at a time, so try up to three times.
  req_retry(max_tries = 3) |>
  req_perform() |>
  resp_body_string()
if (!validate(raw)) stop("The FBI sent an error in place of figures. Try again")
dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
writeLines(raw, "data/raw/{file}.json", useBytes = TRUE)
reply <- fromJSON(raw, simplifyVector = FALSE)

# 2. Prepare ----

counts <- reply$offenses$actuals
# The counts are only of the place asked for.
place <- sub(" Offenses$", "", grep(" Offenses$", names(counts), value = TRUE)[1])
months <- names(counts[[paste(place, "Offenses")]])
# One value for each month, empty where nobody reported.
column <- function(values) {{
  sapply(months, \\(m) if (is.null(values[[m]])) NA_real_ else values[[m]])
}}
data <- tibble(
  # The FBI writes November 2026 as 11-2026.
  month = sub("(\\\\d+)-(\\\\d+)", "\\\\2-\\\\1", months),
  offenses = column(counts[[paste(place, "Offenses")]]),
  rate = column(reply$offenses$rates[[paste(place, "Offenses")]]),
  clearances = column(counts[[paste(place, "Clearances")]]),
  covered_population = column(reply$populations$participated_population[[place]]),
  population = column(reply$populations$population[[place]])
) |>
  mutate(
    coverage_percent = 100 * covered_population / population,
    cleared_percent = 100 * clearances / offenses
  ) |>
  arrange(desc(month))
covered <- filter(data, !is.na(offenses), coalesce(coverage_percent, 100) >= {low})
last <- if (end != "") end else max(c(covered$month, min(data$month)))
data <- filter(data, month >= start, month <= last)
if (start == "") data <- head(data, {count})
print(place)
print(data, n = Inf)
"""


@validate_call(config=ConfigDict(extra="forbid"))
def crime_scripts(
    crime: Crime,
    state: str | None = None,
    agency: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ReproductionCode:
    place = reports.find_place(state, agency)
    reports.check_months(start, end)
    url = f"{API}/{path_of(crime, place)}"
    fill = {
        "url": url,
        "start": start or "",
        "end": end or "",
        "key": KEY,
        "low": LOW_COVERAGE,
        "count": DEFAULT_MONTHS,
        "file": f"{crime}_{place.replace('/', '_')}",
    }
    header = HEADER.format(
        title=OFFENSES[crime].title,
        place=place,
        today=f"{datetime.now(UTC):%Y-%m-%d}",
        agency=AGENCY,
        key=KEY,
    )
    notes = [
        (
            "Units: offenses and clearances are counts, rate is per 100,000 people covered "
            "in that month, and coverage_percent is the share of the people of the place "
            "whose police reported. An empty value means that nobody reported, not zero."
        ),
        (
            f"Months under {LOW_COVERAGE:.0f} percent coverage are too low for the whole "
            "place. The script keeps them if you set END."
        ),
        (
            "If December stands far above the other months, some agencies sent the whole "
            "year as one report, counted in December: no month of that year is right."
        ),
        (
            f"The script needs your own free key in {KEY}. The key is not written to any "
            "file."
        ),
        *reports.warnings(crime, place, [], []),
        NOTICE,
    ]
    return ReproductionCode(
        tool="fbi_get_reported_crime",
        source_url=url,
        scripts=[
            Script(
                language="python",
                code=header + PYTHON.format(**fill),
                packages=["polars"],
            ),
            Script(
                language="r",
                code=header + R.format(**fill),
                packages=["dplyr", "httr2", "jsonlite"],
            ),
        ],
        notes=notes,
    )
