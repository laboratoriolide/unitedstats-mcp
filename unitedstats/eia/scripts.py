"""Python and R scripts for eia_get_energy.

They read the key from the environment, and never hold it. All else in them comes from
the constants, or passed the tool's checks.
"""

import json
from datetime import UTC, datetime
from typing import NamedTuple

from pydantic import ConfigDict, validate_call

from unitedstats.core import keys
from unitedstats.eia.client import address
from unitedstats.eia.constants import KEY, Frequency, MeasureName
from unitedstats.eia.energy import NO_SALES, Request, resolve
from unitedstats.reproduce.schemas import ReproductionCode, Script

STRICT = ConfigDict(extra="forbid")

HEADER = """\
# {title}, {frequency}
# Written by UnitedStats (eia_get_energy) on {today}
# Source: U.S. Energy Information Administration. It needs your own free key, in the
# environment variable {key}: {signup}
# Output: `data`, and the raw reply in data/raw/, without your key
"""

PYTHON = """\
{header}
# 0. Setup ----

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import polars as pl

URL = (
{url}
)
# What each code of EIA stands for.
chosen = pl.DataFrame(
    {{
{chosen}
    }},
    schema_overrides={{"category": pl.String}},
)
key = os.environ.get("{key}", "").strip()
if not key:
    raise SystemExit("Set {key} to your own free key: {signup}")

# 1. Fetch, keeping the raw reply ----

address = f"{{URL}}&api_key={{urllib.parse.quote(key)}}"
request = urllib.request.Request(address, headers={{"User-Agent": "unitedstats-script"}})
with urllib.request.urlopen(request, timeout=120) as reply:
    # EIA repeats the key in the rest of its reply, so only this part is kept.
    response = json.load(reply)["response"]
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)
raw = json.dumps(response).replace(key, "<{key}>")
(raw_dir / "{name}.json").write_text(raw, encoding="utf-8")
if not response["data"]:
    raise SystemExit("EIA has no figures for this request.")
if int(response["total"]) > len(response["data"]):
    raise SystemExit("EIA has more figures than it gives in one reply. Ask for fewer.")

# 2. Prepare the figures ----

# EIA writes numbers as text. What is not a number has no figure: it is not zero.
data = (
    pl.DataFrame(response["data"], infer_schema_length=None)
    .join(chosen, on={facets}, how="inner", validate="m:1")
    .select(
        "place",
        "category",
        "period",
        pl.selectors.contains("unit"),
        value=pl.col("{column}").cast(pl.Float64, strict=False),
    )
    .sort("place", "category", "period")
)
{more}print(data)
"""

R = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
library(jsonlite)

url <- paste0(
{url}
)
# What each code of EIA stands for.
chosen <- tibble(
{chosen}
)
key <- trimws(Sys.getenv("{key}"))
if (key == "") {{
  stop("Set {key} to your own free key: {signup}")
}}

# 1. Fetch, keeping the raw reply ----

reply <- request(paste0(url, "&api_key=", URLencode(key, reserved = TRUE))) |>
  req_user_agent("unitedstats-script") |>
  req_timeout(120) |>
  req_perform() |>
  resp_body_string()
# EIA repeats the key in the rest of its reply, so only this part is kept.
response <- fromJSON(reply)$response
dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
raw <- gsub(key, "<{key}>", toJSON(response, auto_unbox = TRUE), fixed = TRUE)
writeLines(raw, "data/raw/{name}.json", useBytes = TRUE)
if (NROW(response$data) == 0) {{
  stop("EIA has no figures for this request.")
}}
if (as.numeric(response$total) > NROW(response$data)) {{
  stop("EIA has more figures than it gives in one reply. Ask for fewer.")
}}

# 2. Prepare the figures ----

# EIA writes numbers as text. What is not a number has no figure: it is not zero.
data <- as_tibble(response$data) |>
  inner_join(chosen, by = {facets}, relationship = "many-to-one") |>
  mutate(value = suppressWarnings(as.numeric(.data[["{column}"]]))) |>
  select(place, category, period, contains("unit"), value) |>
  arrange(place, category, period)
{more}print(data)
"""


class Extra(NamedTuple):
    """The steps that only some requests need, in each language."""

    python: str
    r: str


def _extra(request: Request) -> Extra:
    python = r = ""
    if request.name == "electricity_price":
        python += (
            f"# {NO_SALES}\n"
            "data = data.with_columns(\n"
            '    value=pl.when(pl.col("value") != 0).then(pl.col("value"))\n'
            ")\n"
        )
        r += f"# {NO_SALES}\ndata <- mutate(data, value = na_if(value, 0))\n"
    if count := request.newest:
        python += (
            f"# The newest {count} periods.\n"
            f'newest = data["period"].unique().sort().tail({count}).to_list()\n'
            'data = data.filter(pl.col("period").is_in(newest))\n'
        )
        r += (
            f"# The newest {count} periods.\n"
            f"newest <- tail(sort(unique(data$period)), {count})\n"
            "data <- filter(data, period %in% newest)\n"
        )
    return Extra(python, r)


def _lines(url: str, indent: str, end: str) -> str:
    """An address over several lines, cut before each part."""
    pieces = url.replace("&", "\n&").split("\n")
    return "\n".join(
        f'{indent}"{piece}"{end if i < len(pieces) - 1 else ""}'
        for i, piece in enumerate(pieces)
    )


@validate_call(config=STRICT)
def energy_scripts(
    measure: MeasureName,
    places: list[str] | None = None,
    categories: list[str] | None = None,
    frequency: Frequency | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ReproductionCode:
    request = resolve(measure, places, categories, frequency, start, end)
    known = request.measure
    url = address(request.route, request.query)
    columns: dict[str, list[str | None]] = {
        facet: [codes[i] for codes in request.chosen]
        for i, facet in enumerate(known.facets)
    }
    columns["place"] = [area for area, _ in request.chosen.values()]
    columns["category"] = [kind for _, kind in request.chosen.values()]

    def table(start: str, middle: str, end: str, missing: str) -> str:
        rows = []
        for name, values in columns.items():
            cells = [missing if v is None else json.dumps(v) for v in values]
            body = "".join(f"{start}  {cell},\n" for cell in cells)
            body = body if end == "]" else body.removesuffix(",\n") + "\n"
            quoted = f'"{name}"' if end == "]" else name
            rows.append(f"{start}{quoted}{middle}\n{body}{start}{end}")
        return ",\n".join(rows)

    facets = [f'"{facet}"' for facet in known.facets]
    extra = _extra(request)
    common = {
        "header": HEADER.format(
            title=known.title,
            frequency=request.frequency,
            today=f"{datetime.now(UTC):%Y-%m-%d}",
            key=KEY,
            signup=keys.KEYS[KEY].signup,
        ),
        "key": KEY,
        "signup": keys.KEYS[KEY].signup,
        "name": request.name,
        "column": known.column,
    }
    return ReproductionCode(
        tool="eia_get_energy",
        source_url=url,
        scripts=[
            Script(
                language="python",
                code=PYTHON.format(
                    **common,
                    url=_lines(url, "    ", ""),
                    chosen=table("        ", ": [", "]", "None"),
                    facets=f"[{', '.join(facets)}]",
                    more=extra.python,
                ),
                packages=["polars"],
            ),
            Script(
                language="r",
                code=R.format(
                    **common,
                    url=_lines(url, "  ", ","),
                    chosen=table("  ", " = c(", ")", "NA_character_"),
                    facets=f"c({', '.join(facets)})",
                    more=extra.r,
                ),
                packages=["dplyr", "httr2", "jsonlite"],
            ),
        ],
        notes=[
            f"Units. {known.title}: {known.units}.",
            *known.notes,
            f"The script needs your own free key from EIA, in {KEY}.",
            "A later run can return other figures: EIA adds periods and revises.",
        ],
    )
