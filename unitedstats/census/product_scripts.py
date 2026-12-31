"""Python and R scripts for census_get_trade_by_product, over the same zip files."""

import json

from pydantic import validate_call

from unitedstats.census import constants, product_trade
from unitedstats.census.schemas import Flow
from unitedstats.census.scripts import (
    AGENT,
    REVISIONS,
    STRICT,
    r_strings,
    script_header,
)
from unitedstats.census.trade import ALIASES
from unitedstats.core.errors import InvalidInput
from unitedstats.reproduce.schemas import ReproductionCode, Script

PYTHON = """\
{header}
# 0. Setup ----

import re
import urllib.request
import zipfile
from pathlib import Path

import polars as pl

PAGE = "{page}"
FILES = "{files}"
# A full name, or a Census code.
PARTNER = {partner}
YEAR = {year}  # None for the latest
DIGITS = {digits}
# Codes to keep. Empty for the largest.
PRODUCTS = {products}
TOP = {top}

# 1. Fetch, keeping the raw file ----


def get(url):
    request = urllib.request.Request(url, headers={{"User-Agent": "{agent}"}})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


# The last file of a year has the whole year, or the year so far.
listed = re.findall(r"{prefix}(\\d\\d)(\\d\\d)\\.ZIP", get(PAGE).decode("utf-8", "replace"))
months = sorted({{(2000 + int(year), int(month)) for year, month in listed}})
year, month = [m for m in months if YEAR in (None, m[0])][-1]
name = f"{prefix}{{year % 100:02d}}{{month:02d}}.ZIP"
raw = Path("data/raw") / name
raw.parent.mkdir(parents=True, exist_ok=True)
raw.write_bytes(get(f"{{FILES}}/{{year}}/Merch/{folder}/{{name}}"))

# 2. Prepare ----


def words(name):
    # "South Korea" matches "Korea, South".
    return set(re.findall("[a-z]+", name.lower())) - {{"the", "of", "and"}}


def lines(archive, name):
    member = next(n for n in archive.namelist() if n.upper().endswith(name))
    with archive.open(member) as file:
        for line in file:
            yield line.decode("latin-1")


products = {{}}  # ten digits -> its amounts, in dollars, for the year so far
names = {{}}
with zipfile.ZipFile(raw) as archive:
    codes = {{
        line[:4]
        for line in lines(archive, "COUNTRY.TXT")
        if PARTNER == line[:4] or words(PARTNER) == words(line[11:61])
    }}
    if len(codes) != 1:
        raise SystemExit(f"No one country is called {{PARTNER!r}}. Use its Census code.")
    [code] = codes
    for line in lines(archive, "{detail}"):
        if line[{country}] == code:
            product = products.setdefault(line[{product}], [0] * {count})
            for i, start in enumerate({starts}):
                product[i] += int(line[start : start + 15])
    for file, digits in (("HSDESC.TXT", 6), ("CONCORD.TXT", 10)):
        for line in lines(archive, file):
            names[line[:digits].strip()] = " ".join(line[digits : digits + 150].split())
if not products:
    raise SystemExit("No trade with this country in this year.")


def total(prefix):
    rows = [row for product, row in products.items() if product.startswith(prefix)]
    return [sum(column) for column in zip(*rows)]


whole = total("")[0]
wanted = PRODUCTS or {{product[:DIGITS] for product in products}}
records = []
for product in ["", *wanted]:
    amounts = total(product)
    if amounts:
        record = {{
            "period": str(year),
            "months": month,  # fewer than 12 means the year is incomplete
            "code": product or "all",
            "name": names.get(product, "") if product else "All products",
            "value": amounts[0],
            "share_of_value": 100 * amounts[0] / whole,
        }}
{python_duty}        records.append(record)

# The first row is every product.
data = pl.DataFrame(records, infer_schema_length=None).sort(
    [pl.col("code") == "all", "value", "code"], descending=[True, True, False]
)
if not PRODUCTS:
    data = data.head(TOP + 1)
print(data)
"""

PYTHON_DUTY = """\
        record["dutiable_value"] = amounts[1]
        record["calculated_duty"] = amounts[2]
        # Of the value of all the imports, with those that enter free.
        record["average_duty_rate"] = (
            100 * amounts[2] / amounts[0] if amounts[0] else None
        )
"""

R = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)

page <- "{page}"
files <- "{files}"
# A full name, or a Census code.
partner <- {partner}
year_wanted <- {year} # NA for the latest
digits <- {digits}
# Codes to keep. Empty for the largest.
products <- c({r_products})
top <- {top}

# 1. Fetch, keeping the raw file ----

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
listed <- request(page) |>
  req_user_agent("{agent}") |>
  req_perform() |>
  resp_body_string()
listed <- unique(regmatches(listed, gregexpr("{prefix}[0-9]{{4}}[.]ZIP", listed))[[1]])
# The last file of a year has the whole year, or the year so far.
listed <- sort(listed)
if (!is.na(year_wanted)) {{
  listed <- listed[substr(listed, 5, 6) == sprintf("%02d", year_wanted %% 100)]
}}
if (length(listed) == 0) stop("Census lists no file for this year.")
name <- tail(listed, 1)
year <- 2000L + as.integer(substr(name, 5, 6))
month <- as.integer(substr(name, 7, 8))
raw <- file.path("data/raw", name)
request(paste0(files, "/", year, "/Merch/{folder}/", name)) |>
  req_user_agent("{agent}") |>
  req_perform(path = raw)

# 2. Prepare ----

members <- unzip(raw, list = TRUE)$Name

# The lines of a file that `keep` accepts, read in blocks: the largest has hundreds of MB.
lines_of <- function(file, keep = function(lines) TRUE) {{
  connection <- unz(raw, members[endsWith(toupper(members), file)][1])
  open(connection, "r")
  on.exit(close(connection))
  kept <- list()
  repeat {{
    block <- readLines(connection, n = 50000, warn = FALSE)
    if (length(block) == 0) break
    block <- iconv(block, "latin1", "UTF-8")
    kept[[length(kept) + 1]] <- block[keep(block)]
  }}
  unlist(kept)
}}

# "South Korea" matches "Korea, South".
key <- function(names) {{
  vapply(tolower(names), function(name) {{
    words <- regmatches(name, gregexpr("[a-z]+", name))[[1]]
    paste(sort(unique(setdiff(words, c("the", "of", "and")))), collapse = " ")
  }}, character(1), USE.NAMES = FALSE)
}}

countries <- lines_of("COUNTRY.TXT")
code <- unique(substr(countries, 1, 4)[
  substr(countries, 1, 4) == partner | key(substr(countries, 12, 61)) == key(partner)
])
if (length(code) != 1) {{
  stop("No one country is called '", partner, "'. Use its Census code.")
}}

detail <- lines_of(
  "{detail}",
  function(lines) substr(lines, {r_country}) == code
)
if (length(detail) == 0) stop("No trade with this country in this year.")
amount <- function(start) as.numeric(substr(detail, start, start + 14))
# In dollars, for the year so far.
detail <- tibble(
  product = substr(detail, {r_product}),
  value = amount({r_value}){r_columns}
)

groups <- lines_of("HSDESC.TXT")
full <- lines_of("CONCORD.TXT")
names_of <- tibble(
  code = trimws(c(substr(groups, 1, 6), substr(full, 1, 10))),
  name = gsub(" +", " ", trimws(c(substr(groups, 7, 156), substr(full, 11, 160))))
) |>
  distinct(code, .keep_all = TRUE)

add_up <- function(rows) summarise(rows, across(where(is.numeric), sum), .by = code)
if (length(products) > 0) {{
  chosen <- bind_rows(lapply(products, function(product) {{
    detail |>
      filter(startsWith(.data$product, .env$product)) |>
      mutate(code = .env$product)
  }}))
}} else {{
  chosen <- mutate(detail, code = substr(product, 1, digits))
}}
chosen <- add_up(chosen) |>
  arrange(desc(value), code)
if (length(products) == 0) chosen <- head(chosen, top)

# The first row is every product.
data <- bind_rows(add_up(mutate(detail, code = "all")), chosen) |>
  left_join(names_of, by = "code") |>
  mutate(
    period = as.character(year),
    months = month, # fewer than 12 means the year is incomplete
    name = if_else(code == "all", "All products", name),
    share_of_value = 100 * value / value[1]{r_duty}
  )
print(data)
"""

R_COLUMNS = """,
  dutiable_value = amount(419),
  calculated_duty = amount(434)"""
R_DUTY = """,
    # Of the value of all the imports, with those that enter free.
    average_duty_rate = if_else(value > 0, 100 * calculated_duty / value, NA_real_)"""


def _r_range(where: slice) -> str:
    return f"{where.start + 1}, {where.stop}"


def _slice(where: slice) -> str:
    return f"{where.start}:{where.stop}"


@validate_call(config=STRICT)
def product_scripts(
    partner: str,
    flow: Flow = "imports",
    year: int | None = None,
    digits: int = 4,
    products: list[str] | None = None,
    top: int = 10,
) -> ReproductionCode:
    layout = product_trade.LAYOUTS[flow]
    name = ALIASES.get(partner.strip().lower(), partner.strip())
    if not name:
        raise InvalidInput("Name a trading partner.")
    codes = product_trade.read_codes(products)
    product_trade.check_size(digits, top)
    imports = flow == "imports"
    page: str = getattr(constants, layout.page)
    shared = {
        "header": script_header(
            f"U.S. {flow} by product with one country",
            "census_get_trade_by_product",
            f"Merchandise Trade {flow.capitalize()}",
        ),
        "page": page,
        "files": constants.PRODUCT_FILES,
        "agent": AGENT,
        "partner": json.dumps(name),
        "digits": digits,
        "top": top,
        "prefix": layout.prefix,
        "folder": layout.folder,
        "detail": layout.detail,
    }
    python = PYTHON.format(
        **shared,
        year=year,
        products=json.dumps(codes),
        country=_slice(layout.country),
        product=_slice(layout.product),
        count=len(layout.amounts),
        starts=tuple(where.start for where in layout.amounts),
        python_duty=PYTHON_DUTY if imports else "",
    )
    r = R.format(
        **shared,
        year="NA" if year is None else f"{year}L",
        r_products=r_strings(codes),
        r_country=_r_range(layout.country),
        r_product=_r_range(layout.product),
        r_value=layout.amounts[0].start + 1,
        r_columns=R_COLUMNS if imports else "",
        r_duty=R_DUTY if imports else "",
    )
    return ReproductionCode(
        tool="census_get_trade_by_product",
        source_url=page,
        scripts=[
            Script(language="python", code=python, packages=["polars"]),
            Script(language="r", code=r, packages=["dplyr", "httr2"]),
        ],
        notes=[
            f"Units: {product_trade.UNITS}. Rates and shares are in percent.",
            *(
                [product_trade.IMPORT_BASIS, product_trade.DUTY, product_trade.AVERAGE]
                if imports
                else [product_trade.EXPORT_BASIS]
            ),
            REVISIONS,
            "The scripts match a full country name or a code, not part of a name.",
        ],
    )
