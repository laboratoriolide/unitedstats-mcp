"""Python and R scripts for the states' weekly claims.

The nation's figures are in a PDF, whose tables this server checks before it uses them.
A script would need as much code, so there is none. States and dates are checked against
the tool's own rules, so nothing a caller types becomes code.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.core.errors import InvalidInput
from unitedstats.core.http import USER_AGENT
from unitedstats.dol import claims, constants
from unitedstats.dol.claims import RankBy
from unitedstats.dol.constants import RELEASE, REPORTS, STATES
from unitedstats.reproduce.schemas import ReproductionCode, Script

HEADER = """\
# Weekly claims for unemployment insurance by state, not seasonally adjusted
# Written by UnitedStats (dol_get_weekly_claims) on {today}
# Source: {agency}, form ETA 539 (no key)
# Output: `data`, and the raw file in data/raw/

# 0. Setup ----

"""

PYTHON = """\
import urllib.request
from pathlib import Path

import polars as pl

URL = "{url}"
# The site refuses programs that do not say who they are.
USER_AGENT = "{agent}"
STATES = {{
{states}
}}
# Weeks are named by the Saturday they end on.
START, END = "{start}", "{end}"

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)

# 1. Fetch ----

path = raw_dir / "ar539.csv"
request = urllib.request.Request(URL, headers={{"User-Agent": USER_AGENT}})
with urllib.request.urlopen(request, timeout=300) as response:
    path.write_bytes(response.read())

# 2. Prepare ----

columns = ["st", "rptdate", "c2", "c3", "c7", "c8", "c12", "c18"]
reports = (
    pl.read_csv(path, columns=columns, infer_schema_length=None)
    .filter(pl.col("st").is_in(list(STATES)))
    .with_columns(state=pl.col("st").replace_strict(STATES))
)
# A report has the initial claims of its week (rptdate) and the insured unemployment of
# the week before (c2). DOL adds the workshare equivalents to both (c7 and c12). A zero
# stands for a report that did not arrive.
initial = reports.filter(pl.col("c3") > 0).select(
    "state", week_ending="rptdate", initial_claims=pl.col("c3") + pl.col("c7")
)
insured = (
    reports.filter(pl.col("c8") > 0)
    .with_columns(insured_unemployment=pl.col("c8") + pl.col("c12"))
    .select(
        "state",
        "insured_unemployment",
        week_ending="c2",
        # Percent of the jobs that unemployment insurance covers.
        insured_unemployment_rate=(
            pl.col("insured_unemployment") / pl.col("c18") * 100
        ).round(2),
    )
)
data = initial.join(
    insured, on=["state", "week_ending"], how="full", coalesce=True, validate="1:1"
).filter(pl.col("week_ending").is_between(pl.lit(START), pl.lit(END)))
"""

R = """\
library(dplyr)
library(httr2)

url <- "{url}"
# The site refuses programs that do not say who they are.
user_agent <- "{agent}"
states <- c(
{states}
)
# Weeks are named by the Saturday they end on.
start <- "{start}"
end <- "{end}"

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

# 1. Fetch ----

path <- "data/raw/ar539.csv"
request(url) |>
  req_user_agent(user_agent) |>
  req_perform(path = path)

# 2. Prepare ----

reports <- read.csv(path) |>
  filter(st %in% names(states)) |>
  mutate(state = unname(states[st]))
# A report has the initial claims of its week (rptdate) and the insured unemployment of
# the week before (c2). DOL adds the workshare equivalents to both (c7 and c12). A zero
# stands for a report that did not arrive.
initial <- reports |>
  filter(c3 > 0) |>
  transmute(state, week_ending = rptdate, initial_claims = c3 + c7)
insured <- reports |>
  filter(c8 > 0) |>
  transmute(
    state,
    week_ending = c2,
    insured_unemployment = c8 + c12,
    # Percent of the jobs that unemployment insurance covers.
    insured_unemployment_rate = round(insured_unemployment / c18 * 100, 2)
  )
data <- full_join(initial, insured, by = c("state", "week_ending")) |>
  filter(week_ending >= start, week_ending <= end)
"""

PYTHON_NEWEST = """\
# Only the newest weeks.
data = data.filter(pl.col("week_ending").rank("dense", descending=True) <= {weeks})
"""
R_NEWEST = """\
# Only the newest weeks.
data <- filter(data, dense_rank(desc(week_ending)) <= {weeks})
"""
PYTHON_LIST = """\
data = data.sort(["week_ending", "initial_claims"], descending=True, nulls_last=True)
print(data)
"""
R_LIST = """\
data <- arrange(data, desc(week_ending), desc(initial_claims))
print(data)
"""
PYTHON_RANK = """\
# The newest week that nearly all the states have reported.
data = data.filter(pl.col("{by}").is_not_null())
reported = data.group_by("week_ending").len().filter(pl.col("len") >= {enough})
data = (
    data.filter(pl.col("week_ending") == reported["week_ending"].max())
    .sort("{by}", descending={highest})
    .head({top})
)
print(data)
"""
R_RANK = """\
# The newest week that nearly all the states have reported.
data <- data |>
  filter(!is.na({by})) |>
  filter(n() >= {enough}, .by = week_ending) |>
  filter(week_ending == max(week_ending)) |>
  arrange({order}) |>
  head({top})
print(data)
"""
NO_NATION = (
    "There is no script for the nation's weekly claims: they are in a PDF, "
    f"{RELEASE}, whose tables need checks that a short script does not have. For the "
    "states, give `states`, such as ['Texas'] or ['all states']."
)
FROM_REPORTS = (
    "The tool takes the newest week from the news release, with advance figures for all "
    "states. This script reads the states' own reports, so its newest week can have "
    "other figures, or lack some states."
)


@validate_call(config=ConfigDict(extra="forbid"))
def claims_scripts(
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    rank_by: RankBy | None = None,
    top: int | None = None,
    lowest: bool = False,
) -> ReproductionCode:
    asked = claims.read_request(states, start, end, rank_by, top, lowest)
    if not asked.names:
        raise InvalidInput(NO_NATION)

    def write(template: str, pair: str) -> str:
        pairs = [pair.format(STATES[name], json.dumps(name)) for name in asked.names]
        return template.format(
            today=f"{datetime.now(UTC):%Y-%m-%d}",
            agency=constants.AGENCY,
            url=REPORTS,
            agent=USER_AGENT,
            states=",\n".join(pairs),
            start=max(
                asked.first or constants.FIRST_STATE_WEEK, constants.FIRST_STATE_WEEK
            ),
            end=asked.last or "9999",
            weeks=asked.newest_weeks,
            by=rank_by,
            enough=claims.enough(len(asked.names)),
            highest=not lowest,
            order=rank_by if lowest else f"desc({rank_by})",
            top=asked.top,
        )

    python, r = PYTHON_LIST, R_LIST
    if rank_by:
        python, r = PYTHON_RANK, R_RANK
    elif not asked.first:
        python, r = PYTHON_NEWEST + python, R_NEWEST + r
    return ReproductionCode(
        tool="dol_get_weekly_claims",
        source_url=REPORTS,
        scripts=[
            Script(
                language="python",
                code=write(HEADER + PYTHON + python, '    "{}": {}'),
                packages=["polars"],
            ),
            Script(
                language="r",
                code=write(HEADER + R + r, "  {} = {}"),
                packages=["dplyr", "httr2"],
            ),
        ],
        notes=[
            constants.LICENCE,
            "Units: claims are counts, and the insured unemployment rate is a percent.",
            FROM_REPORTS,
            claims.DEFINITION,
            claims.NOT_THE_RATE,
            claims.UNADJUSTED,
            claims.NO_SUM,
            claims.INCOMPLETE,
        ],
    )
