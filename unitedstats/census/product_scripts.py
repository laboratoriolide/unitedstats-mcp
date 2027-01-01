"""Python and R scripts for trade by product and for the duties on imports."""

import json

from pydantic import validate_call

from unitedstats.census import constants, duties, product_trade
from unitedstats.census.schemas import Flow
from unitedstats.census.scripts import (
    AGENT,
    REVISIONS,
    STRICT,
    r_strings,
    script_header,
)
from unitedstats.census.trade import ALIASES, WORLD
from unitedstats.core.errors import InvalidInput
from unitedstats.reproduce.schemas import ReproductionCode, Script

WHOLE_ZIP = (
    "The script downloads the whole zip, which can have over 200 MB, and Census's site "
    "can take minutes to send it. The tool reads one file inside it."
)
MATCH = "The scripts match a full country name or a code, not part of a name."

PYTHON_START = """\
{header}
# 0. Setup ----

import re
import urllib.request
{imports}from pathlib import Path

{packages}import polars as pl

{settings}

# 1. Fetch, keeping the raw file ----

Path("data/raw").mkdir(parents=True, exist_ok=True)


def fetch(url):
    raw = Path("data/raw") / url.rsplit("/", 1)[1]
    request = urllib.request.Request(url, headers={{"User-Agent": "{agent}"}})
    with urllib.request.urlopen(request, timeout=300) as response:
        with raw.open("wb") as file:
            while chunk := response.read(1024 * 1024):
                file.write(chunk)
    return raw


{fetch}
# 2. Prepare ----


def words(name):
    # "South Korea" matches "Korea, South".
    return set(re.findall("[a-z]+", name.lower())) - {{"the", "of", "and"}}


"""

R_START = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
{packages}
{settings}

# 1. Fetch, keeping the raw file ----

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
{fetch}
# 2. Prepare ----

# "South Korea" matches "Korea, South".
key <- function(names) {{
  vapply(tolower(names), function(name) {{
    words <- regmatches(name, gregexpr("[a-z]+", name))[[1]]
    paste(sort(unique(setdiff(words, c("the", "of", "and")))), collapse = " ")
  }}, character(1), USE.NAMES = FALSE)
}}

"""

PRODUCTS_FETCH = 'raw = fetch("{url}")\n'
PRODUCTS_R_FETCH = """\
raw <- "data/raw/{file}"
request("{url}") |>
  req_user_agent("{agent}") |>
  req_perform(path = raw)
"""

PRODUCTS_PYTHON = """\
sheet = openpyxl.load_workbook(raw, read_only=True).worksheets[0]
heading, *rows = sheet.iter_rows(values_only=True)
rows = [dict(zip(heading, row)) for row in rows if row[0] is not None]
YEAR = YEAR or 2000 + max(int(n[6:]) for n in heading if n.startswith("value_"))
value = f"value_{YEAR % 100:02d}"
if value not in heading:
    raise SystemExit(f"The file does not have {YEAR}.")
own = [
    row
    for row in rows
    if PARTNER == row["CTY_CODE"] or words(PARTNER) == words(row["CTY_DESC"])
]
if len({row["CTY_CODE"] for row in own}) != 1:
    raise SystemExit(f"No one country is called {PARTNER!r}. Use its Census code.")
whole = sum(int(row[value] or 0) for row in own)
if not whole:
    raise SystemExit("No trade with this country in this year.")

# Dollars, goods on a Census basis. The first row is every product.
records = [{"code": "all", "name": "All products", "value": whole}]
records += sorted(
    (
        {
            "code": row["END_USE"],
            "name": " ".join(row["COMM_DESC"].split()),
            "value": int(row[value] or 0),
        }
        for row in own
        if (row["END_USE"] in PRODUCTS if PRODUCTS else row[value])
    ),
    key=lambda record: (-record["value"], record["code"]),
)
if not PRODUCTS:
    records = records[: TOP + 1]
data = pl.DataFrame(records).with_columns(
    period=pl.lit(str(YEAR)), share_of_value=100 * pl.col("value") / whole
)
print(data)
"""

PRODUCTS_R = """\
rows <- read_excel(raw, guess_max = 30000) |>
  mutate(CTY_CODE = as.character(CTY_CODE), END_USE = as.character(END_USE))
columns <- grep("^value_", names(rows), value = TRUE)
if (is.na(year)) year <- 2000L + max(as.integer(sub("value_", "", columns)))
column <- sprintf("value_%02d", year %% 100)
if (!column %in% columns) stop("The file does not have ", year, ".")

own <- rows |>
  filter(CTY_CODE == partner | key(CTY_DESC) == key(partner)) |>
  transmute(
    CTY_CODE,
    code = END_USE,
    name = gsub(" +", " ", trimws(COMM_DESC)),
    value = coalesce(as.numeric(.data[[column]]), 0)
  )
if (n_distinct(own$CTY_CODE) != 1) {
  stop("No one country is called '", partner, "'. Use its Census code.")
}
whole <- sum(own$value)
if (whole == 0) stop("No trade with this country in this year.")

chosen <- if (length(products) > 0) {
  filter(own, code %in% products)
} else {
  filter(own, value != 0)
}
chosen <- arrange(chosen, desc(value), code)
if (length(products) == 0) chosen <- head(chosen, top)

# Dollars, goods on a Census basis. The first row is every product.
data <- bind_rows(tibble(code = "all", name = "All products", value = whole), chosen) |>
  select(code, name, value) |>
  mutate(period = as.character(year), share_of_value = 100 * value / whole)
print(data)
"""

# The zip of a month comes about five weeks after it. Census's list of them is late, and
# its site at times answers 404 for a file that it has, so the scripts ask 5 times.
DUTIES_FETCH = """\
today = date.today()
if YEAR is None:
    months = [divmod(today.year * 12 + today.month - 1 - back, 12) for back in range(7)]
else:
    months = [(YEAR, month) for month in range(11, -1, -1)]
    months = [m for m in months if m <= (today.year, today.month - 1)]
for YEAR, before in [m for m in months for _ in range(5)]:
    MONTH = before + 1
    name = f"IMDB{{YEAR % 100:02d}}{{MONTH:02d}}.ZIP"
    try:
        raw = fetch(f"{base}/{{YEAR}}/Merch/im_m/{{name}}")
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        time.sleep(2)  # the site can say 404 for a file that it has
    else:
        break
else:
    raise SystemExit("Census has no file for these months.")
print("Read from", name)

"""
DUTIES_R_FETCH = """\
today <- as.POSIXlt(Sys.Date())
this_month <- (today$year + 1900L) * 12L + today$mon
tries <- if (is.na(year)) this_month - 0:6 else year * 12L + 11:0
raw <- NULL
for (at in rep(tries[tries <= this_month], each = 5)) {{
  year <- at %/% 12L
  month <- at %% 12L + 1L
  name <- sprintf("IMDB%02d%02d.ZIP", year %% 100L, month)
  path <- file.path("data/raw", name)
  # On a new connection each time, or the same server answers again.
  answer <- request(sprintf("{base}/%d/Merch/im_m/%s", year, name)) |>
    req_options(fresh_connect = TRUE, forbid_reuse = TRUE) |>
    req_user_agent("{agent}") |>
    req_error(is_error = function(response) resp_status(response) != 404 &&
      resp_status(response) >= 400) |>
    req_perform(path = path)
  if (resp_status(answer) != 404) {{
    raw <- path
    break
  }}
  Sys.sleep(2) # the site can say 404 for a file that it has
}}
if (is.null(raw)) stop("Census has no file for these months.")
message("Read from ", name)
"""

DUTIES_PYTHON = """\
with zipfile.ZipFile(raw) as archive:
    lines = archive.read("{member}").decode("latin-1").splitlines()

records = []
for line in lines:
    for period, months, starts in (
        (YEAR, MONTH, {year}),
        (f"{{YEAR}}-{{MONTH:02d}}", 1, {month}),
    ):
        imports, dutiable, duty = (int(line[start : start + 15]) for start in starts)
        records.append(
            {{
                "code": line[:4],
                "partner": line[4:34].strip(),
                "period": str(period),
                "months": months,  # fewer than 12 for a year means it is incomplete
                "imports": imports,
                "dutiable_value": dutiable,
                "calculated_duty": duty,
            }}
        )
rows = pl.DataFrame(records)
amounts = ["imports", "dutiable_value", "calculated_duty"]
world = (
    rows.group_by("period", "months")
    .agg(pl.col(amounts).sum())
    .with_columns(code=pl.lit("world"), partner=pl.lit("All countries"))
)


def chosen(code, name):
    return any(p == code or words(p) == words(name) for p in PARTNERS)


codes = [c for c, n in rows.select("code", "partner").unique().rows() if chosen(c, n)]
if "world" in [partner.lower() for partner in PARTNERS]:
    codes.append("world")
if len(codes) != len(PARTNERS):
    raise SystemExit("A country was not found. Use full names or Census codes.")

# Dollars. The rate is the duty over all the imports, with those that enter free.
data = (
    pl.concat([rows, world.select(rows.columns)])
    .filter(pl.col("code").is_in(codes))
    .with_columns(
        average_duty_rate=100 * pl.col("calculated_duty") / pl.col("imports"),
        dutiable_share=100 * pl.col("dutiable_value") / pl.col("imports"),
    )
    .sort("code", "period")
)
print(data)
"""

DUTIES_R = """\
lines <- readLines(unz(raw, "{member}"), warn = FALSE)
amount <- function(start) as.numeric(substr(lines, start + 1, start + 15))
read_rows <- function(period, months, starts) {{
  tibble(
    code = substr(lines, 1, 4),
    partner = trimws(substr(lines, 5, 34)),
    period = period,
    months = months, # fewer than 12 for a year means it is incomplete
    imports = amount(starts[1]),
    dutiable_value = amount(starts[2]),
    calculated_duty = amount(starts[3])
  )
}}
rows <- bind_rows(
  read_rows(as.character(year), month, c{year}),
  read_rows(sprintf("%d-%02d", year, month), 1L, c{month})
)
world <- rows |>
  summarise(across(c(imports, dutiable_value, calculated_duty), sum), .by = c(period, months)) |>
  mutate(code = "world", partner = "All countries")

wanted <- key(partners)
countries <- distinct(rows, code, partner)
codes <- countries$code[
  countries$code %in% partners | key(countries$partner) %in% wanted[wanted != ""]
]
if ("world" %in% tolower(partners)) codes <- c(codes, "world")
if (length(codes) != length(partners)) {{
  stop("A country was not found. Use full names or Census codes.")
}}

# Dollars. The rate is the duty over all the imports, with those that enter free.
data <- bind_rows(rows, world) |>
  filter(code %in% codes) |>
  mutate(
    average_duty_rate = 100 * calculated_duty / imports,
    dutiable_share = 100 * dutiable_value / imports
  ) |>
  arrange(code, period)
print(data)
"""


def _name(partner: str) -> str:
    name = ALIASES.get(partner.strip().lower(), partner.strip())
    if not name:
        raise InvalidInput("Name a trading partner.")
    return name


@validate_call(config=STRICT)
def product_scripts(
    partner: str,
    flow: Flow = "imports",
    year: int | None = None,
    products: list[str] | None = None,
    top: int = 10,
) -> ReproductionCode:
    name, url = json.dumps(_name(partner)), product_trade.file_url(flow)
    product_trade.check_top(top)
    codes = list(dict.fromkeys(products or []))
    header = script_header(
        f"U.S. {flow} by product with one country",
        "census_get_trade_by_product",
        f"U.S. {flow.capitalize()} by End-Use Category",
    )
    python = PYTHON_START.format(
        header=header,
        agent=AGENT,
        imports="",
        packages="import openpyxl\n",
        settings=f"# A full name, or a Census code.\nPARTNER = {name}\n"
        f"YEAR = {year}  # None for the latest\n"
        f"# Codes to keep. Empty for the largest.\nPRODUCTS = {json.dumps(codes)}\n"
        f"TOP = {top}",
        fetch=PRODUCTS_FETCH.format(url=url),
    )
    r = R_START.format(
        header=header,
        packages="library(readxl)\n",
        settings=f"# A full name, or a Census code.\npartner <- {name}\n"
        f"year <- {'NA' if year is None else f'{year}L'} # NA for the latest\n"
        "# Codes to keep. Empty for the largest.\n"
        f"products <- c({r_strings(codes)})\ntop <- {top}",
        fetch=PRODUCTS_R_FETCH.format(
            url=url, agent=AGENT, file=url.rpartition("/")[2]
        ),
    )
    return ReproductionCode(
        tool="census_get_trade_by_product",
        source_url=url,
        scripts=[
            Script(
                language="python",
                code=python + PRODUCTS_PYTHON,
                packages=["openpyxl", "polars"],
            ),
            Script(
                language="r",
                code=r + PRODUCTS_R,
                packages=["dplyr", "httr2", "readxl"],
            ),
        ],
        notes=[
            f"Units: {product_trade.UNITS}.",
            product_trade.CATEGORIES,
            REVISIONS,
            MATCH,
        ],
    )


@validate_call(config=STRICT)
def duty_scripts(partners: list[str], year: int | None = None) -> ReproductionCode:
    duties.check_partners(partners)
    names = ["World" if (n := _name(p)) == WORLD else n for p in partners]
    header = script_header(
        "Duties calculated on U.S. imports, by country",
        "census_get_import_duties",
        "Merchandise Trade Imports",
    )
    where = {
        "member": constants.DUTY_MEMBER,
        "year": duties.OF_THE_YEAR,
        "month": duties.OF_THE_MONTH,
    }
    about = '# Full names or Census codes, or "World" for all countries.\n'
    python = PYTHON_START.format(
        header=header,
        agent=AGENT,
        imports="import time\nimport urllib.error\nimport zipfile\nfrom datetime import date\n",
        packages="",
        settings=f"{about}PARTNERS = {json.dumps(names)}\n"
        f"YEAR = {year}  # None for the latest",
        fetch=DUTIES_FETCH.format(base=constants.DUTY_FILES),
    )
    r = R_START.format(
        header=header,
        packages="",
        settings=f"{about}partners <- c({r_strings(names)})\n"
        f"year <- {'NA_integer_' if year is None else f'{year}L'} # NA for the latest",
        fetch=DUTIES_R_FETCH.format(base=constants.DUTY_FILES, agent=AGENT),
    )
    return ReproductionCode(
        tool="census_get_import_duties",
        source_url=constants.DUTY_FILES,
        scripts=[
            Script(
                language="python",
                code=python + DUTIES_PYTHON.format(**where),
                packages=["polars"],
            ),
            Script(
                language="r",
                code=r + DUTIES_R.format(**where),
                packages=["dplyr", "httr2"],
            ),
        ],
        notes=[
            f"Units: {duties.UNITS}.",
            duties.BASIS,
            duties.DUTY,
            duties.AVERAGE,
            WHOLE_ZIP,
            REVISIONS,
            MATCH,
        ],
    )
