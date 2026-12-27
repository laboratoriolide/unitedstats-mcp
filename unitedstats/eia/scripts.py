"""Python and R scripts for eia_get_energy.

All that they hold comes from the constants, or passed the tool's checks. EIA's site
refuses the short name that this project's other scripts send (HTTP 403, on 2026-12-26)
and answers the server's own, which says what the project is and links to it. These
scripts send that one, as those for HMDA do.
"""

import json
from datetime import UTC, datetime
from typing import NamedTuple

from pydantic import ConfigDict, validate_call

from unitedstats.core.http import USER_AGENT
from unitedstats.eia.constants import ELECTRICITY, Category, Frequency, MeasureName
from unitedstats.eia.energy import NO_SALES, Request, resolve
from unitedstats.eia.files import GENERATION, SALES
from unitedstats.reproduce.schemas import ReproductionCode, Script

STRICT = ConfigDict(extra="forbid")

HEADER = """\
# {title}, {frequency}
# Written by UnitedStats (eia_get_energy) on {today}
# Source: U.S. Energy Information Administration (no key)
# Output: `data`, in {units}, and the raw files in data/raw/
"""

PYTHON_START = """\
{header}
# 0. Setup ----

{imports}

# Where each figure is in the files, and what it stands for.
CHOSEN = {{
{chosen}
}}
START, END = {start}, {end}
# EIA's site answers only programs that say what they are.
AGENT = "{agent}"
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


def download(url):
    request = urllib.request.Request(url, headers={{"User-Agent": AGENT}})
    with urllib.request.urlopen(request, timeout=300) as reply:
        path = raw_dir / urllib.parse.unquote(url.rstrip("/").rsplit("/", 1)[1])
        path.write_bytes(reply.read())
    return path


def number(value):
    # What is not a number has no figure: it is not zero.
    return float(value) if isinstance(value, (int, float)) else None


rows = []

# 1. Fetch and read ----

"""

PYTHON_READ = {
    "series": """\
for url in [
{urls}
]:
    book = xlrd.open_workbook(download(url))
    for sheet in book.sheets()[1:]:
        # The codes of the series are in the second row, and the figures from the fourth.
        for column, code in enumerate(sheet.row_values(1) if sheet.nrows > 3 else []):
            if code in CHOSEN:
                for row in range(3, sheet.nrows):
                    day = xlrd.xldate_as_datetime(sheet.cell_value(row, 0), 0)
                    value = number(sheet.cell_value(row, column))
                    rows.append((code, day.strftime("{date}"), value))
""",
    "sales": """\
PAGE = "{page}"
page = download(PAGE).read_text(encoding="utf-8", errors="replace")
for link in re.findall(r'href="([^"]+)"', page):
    years = re.fullmatch(r"{name}", link.rsplit("/", 1)[1] if "/" in link else link)
    if not years or years[1] > END[:4] or (years[2] or "9") < START[:4]:
        continue
    url = urllib.parse.urljoin(PAGE, urllib.parse.quote(link, safe="/:%"))
    book = load_workbook(download(url), read_only=True, data_only=True)
    for name in book.sheetnames:
        if not re.fullmatch("{sheets}", name):
            continue
        sheet = book[name].iter_rows(values_only=True)
        # Three rows of names: the customers (once for four columns), the figure, its unit.
        customers, figures, labels = next(sheet), next(sheet), next(sheet)
        kinds = {{}}
        kind = None
        for i, figure in enumerate(figures):
            kind = customers[i] or kind
            if figure:
                kinds[i] = f"{{kind}}/{{figure}}"
        for row in sheet:
            cells = dict(zip((str(label).lower() for label in labels), row))
            month = cells.get("month")
            # The last row is a note, and a dot for the month is the year so far.
            if not isinstance(cells["year"], int) or month == ".":
                continue
            period = f"{{cells['year']}}" + (f"-{{month:02d}}" if month else "")
            for i, kind in kinds.items():
                key = f"{{cells.get('state', 'US')}}/{{kind}}"
                if key in CHOSEN:
                    rows.append((key, period, number(row[i])))
""",
    "generation": """\
path = download("{page}{name}")
book = load_workbook(path, read_only=True, data_only=True)
for name in book.sheetnames:
    # By month there is a sheet for each year, or for a few: "2005-2007_FINAL".
    years = re.findall(r"\\d{{4}}", name)
    if years and (years[0] > END[:4] or years[-1] < START[:4]):
        continue
    for row in book[name].iter_rows(values_only=True):
        if not isinstance(row[0], int):
            continue
        year, *month, state, producer, fuel, value = row[:{width}]
        period = "-".join([f"{{year}}", *(f"{{m:02d}}" for m in month)])
        place = "US" if state.upper() == "US-TOTAL" else state
        everyone = producer.strip().lower() == "total electric power industry"
        if everyone and f"{{place}}/{{fuel}}" in CHOSEN:
            rows.append((f"{{place}}/{{fuel}}", period, number(value)))
""",
    "emissions": """\
for url in [
{urls}
]:
    book = load_workbook(download(url), read_only=True, data_only=True)
    for name in book.sheetnames:
        table = list(book[name].iter_rows(values_only=True))
        for row in table[3:]:
            if f"{{row[0]}}/{{name}}" in CHOSEN:
                for year, value in zip(table[2][1:], row[1:]):
                    rows.append((f"{{row[0]}}/{{name}}", str(year), number(value)))
""",
}

PYTHON_END = """
# 2. Prepare the figures ----

chosen = pl.DataFrame(
    [(key, *label) for key, label in CHOSEN.items()],
    schema=["key", "place", "category"],
    orient="row",
)
data = (
    pl.DataFrame(
        rows,
        schema={{"key": pl.String, "period": pl.String, "value": pl.Float64}},
        orient="row",
    )
    .filter(pl.col("period").is_between(pl.lit(START), pl.lit(END)))
    .join(chosen, on="key", how="inner", validate="m:1")
    .select("place", "category", "period", {value})
    .sort("place", "category", "period")
)
{more}print(data)
"""

R_START = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)
library(readxl)
library(tidyr)

# Where each figure is in the files, and what it stands for.
chosen <- tribble(
  ~key, ~place, ~category,
{chosen}
)
start <- {start}
end <- {end}
dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

download <- function(url) {{
  path <- file.path("data/raw", URLdecode(basename(url)))
  request(url) |>
    # EIA's site answers only programs that say what they are.
    req_user_agent("{agent}") |>
    req_perform(path = path)
  path
}}

# All cells as text. What is not a number then has no figure: it is not zero.
read_text <- function(path, sheet) {{
  suppressMessages(
    read_excel(path, sheet = sheet, col_names = FALSE, col_types = "text", skip = 0)
  )
}}
number <- function(text) suppressWarnings(as.numeric(text))
parts <- list()

# 1. Fetch and read ----

"""

R_READ = {
    "series": """\
for (url in c(
{urls}
)) {{
  path <- download(url)
  for (sheet in grep("^Data", excel_sheets(path), value = TRUE)) {{
    # The codes of the series are in the row that starts with "Sourcekey", then a row of
    # titles, and then the figures, with the days that Excel counts from 1899-12-30.
    cells <- read_text(path, sheet)
    top <- which(cells[[1]] == "Sourcekey")
    codes <- unlist(cells[top, ])
    cells <- cells[-seq_len(top + 1), ]
    days <- as.Date(number(cells[[1]]), origin = "1899-12-30")
    for (column in which(codes %in% chosen$key)) {{
      parts[[length(parts) + 1]] <- tibble(
        key = codes[[column]],
        period = format(days, "{date}"),
        value = number(cells[[column]])
      )
    }}
  }}
}}
""",
    "sales": """\
page <- "{page}"
html <- paste(readLines(download(page), warn = FALSE), collapse = " ")
links <- regmatches(html, gregexpr('[^"]+/{name_r}', html))[[1]]
for (link in unique(links)) {{
  years <- regmatches(link, gregexpr("[0-9]{{4}}", link))[[1]]
  if (years[1] > substr(end, 1, 4) ||
    (length(years) > 1 && years[2] < substr(start, 1, 4))) {{
    next
  }}
  path <- download(paste0(page, gsub(" ", "%20", link)))
  for (sheet in grep("^({sheets})$", excel_sheets(path), value = TRUE)) {{
    cells <- read_text(path, sheet)
    # Three rows of names: the customers (once for four columns), the figure, its unit.
    top <- which(cells[[1]] == "Year")
    labels <- tolower(unlist(cells[top, ]))
    figures <- unlist(cells[top - 1, ])
    kinds <- tibble(kind = unlist(cells[top - 2, ])) |>
      fill(kind)
    kinds <- paste(kinds$kind, figures, sep = "/")
    # The last row is a note, and a dot for the month is the year so far.
    cells <- cells[-seq_len(top), ]
    cells <- cells[!is.na(number(cells[[1]])), ]
    period <- cells[[1]]
    if ("month" %in% labels) {{
      month <- number(cells[[which(labels == "month")]])
      cells <- cells[!is.na(month), ]
      period <- sprintf("%s-%02d", cells[[1]], as.integer(month[!is.na(month)]))
    }}
    place <- rep("US", nrow(cells))
    if ("state" %in% labels) place <- cells[[which(labels == "state")]]
    for (column in which(kinds %in% sub("^[^/]+/", "", chosen$key))) {{
      parts[[length(parts) + 1]] <- tibble(
        key = paste(place, kinds[column], sep = "/"),
        period = period,
        value = number(cells[[column]])
      )
    }}
  }}
}}
""",
    "generation": """\
path <- download("{page}{name}")
for (sheet in excel_sheets(path)) {{
  # By month there is a sheet for each year, or for a few: "2005-2007_FINAL".
  if (grepl("Notes", sheet)) next
  years <- regmatches(sheet, gregexpr("[0-9]{{4}}", sheet))[[1]]
  if (length(years) > 0 && (years[1] > substr(end, 1, 4) ||
    years[length(years)] < substr(start, 1, 4))) {{
    next
  }}
  cells <- read_text(path, sheet)
  top <- which(cells[[1]] == "YEAR")
  names(cells) <- make.unique(coalesce(unlist(cells[top, ]), "none"))
  cells <- cells[-seq_len(top), ]
  cells <- cells[tolower(trimws(cells[["TYPE OF PRODUCER"]])) %in%
    "total electric power industry", ]
  parts[[length(parts) + 1]] <- tibble(
    key = paste(
      ifelse(toupper(cells$STATE) == "US-TOTAL", "US", cells$STATE),
      cells[["ENERGY SOURCE"]],
      sep = "/"
    ),
    period = {period},
    value = number(cells[[grep("^GENERATION", names(cells))]])
  )
}}
""",
    "emissions": """\
for (url in c(
{urls}
)) {{
  path <- download(url)
  for (sheet in setdiff(excel_sheets(path), "Contents")) {{
    cells <- read_text(path, sheet)
    top <- which(cells[[1]] == "State")
    years <- unlist(cells[top, ])
    cells <- cells[-seq_len(top), ]
    for (column in which(!is.na(number(years)))) {{
      parts[[length(parts) + 1]] <- tibble(
        key = paste(cells[[1]], sheet, sep = "/"),
        period = years[[column]],
        value = number(cells[[column]])
      )
    }}
  }}
}}
""",
}

R_END = """
# 2. Prepare the figures ----

data <- bind_rows(parts) |>
  filter(period >= start, period <= end) |>
  inner_join(chosen, by = "key", relationship = "many-to-one") |>
  mutate(value = {value}) |>
  select(place, category, period, value) |>
  arrange(place, category, period)
{more}print(data)
"""


class Steps(NamedTuple):
    """What each language does to the figures, and the steps only some requests need."""

    python_value: str
    r_value: str
    python_more: str
    r_more: str


def _steps(request: Request) -> Steps:
    scale = request.measure.scale
    python, r = '"value"', "value"
    if scale != 1:
        python, r = f'pl.col("value") / {scale}', f"value / {scale}"
    python_more = r_more = ""
    if request.name == "electricity_price":
        python = 'pl.col("value").round(2)'
        r = "round(value, 2)"
        python_more = (
            f"# {NO_SALES}\n"
            "data = data.with_columns(\n"
            '    value=pl.when(pl.col("value") != 0).then(pl.col("value"))\n'
            ")\n"
        )
        r_more = f"# {NO_SALES}\ndata <- mutate(data, value = na_if(value, 0))\n"
    if count := request.newest:
        python_more += (
            f"# The newest {count} periods with a figure.\n"
            'newest = data.drop_nulls("value")["period"].unique().sort()\n'
            f'data = data.filter(pl.col("period").is_in(newest.tail({count}).to_list()))\n'
        )
        r_more += (
            f"# The newest {count} periods with a figure.\n"
            f"newest <- tail(sort(unique(data$period[!is.na(data$value)])), {count})\n"
            "data <- filter(data, period %in% newest)\n"
        )
    return Steps(python, r, python_more, r_more)


IMPORTS = {
    "series": ("", "import xlrd"),
    "sales": ("import re\n", "from openpyxl import load_workbook"),
    "generation": ("import re\n", "from openpyxl import load_workbook"),
    "emissions": ("", "from openpyxl import load_workbook"),
}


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
    known, often = request.measure, request.frequency
    monthly = often == "monthly"
    kinds = [known.categories[kind] for kind in request.categories] or [Category("")]
    urls = [
        known.file.format(frequency=often[0].upper(), file=kind.file) for kind in kinds
    ]
    urls = list(dict.fromkeys(urls))
    name = GENERATION.get(often, "")
    if known.layout == "sales":
        name = SALES[often] + r"(?: |%20)(\d{4})-(\d{4})?\.xlsx"
    details = {
        "page": ELECTRICITY,
        "name": name,
        "name_r": f"{SALES.get(often)}(?: |%20)[0-9]{{4}}-(?:[0-9]{{4}})?[.]xlsx".replace(
            "(?:", "("
        ),
        "sheets": "Monthly(-States)?|US-YTD" if monthly else "Total Electric Industry",
        "date": {"monthly": "%Y-%m", "annual": "%Y"}.get(often, "%Y-%m-%d"),
        "width": 6 if monthly else 5,
        "period": 'sprintf("%s-%02d", cells$YEAR, as.integer(cells$MONTH))'
        if monthly
        else "cells$YEAR",
    }
    header = HEADER.format(
        title=known.title,
        frequency=often,
        today=f"{datetime.now(UTC):%Y-%m-%d}",
        units=known.units,
    )
    steps = _steps(request)
    common = {
        "header": header,
        "agent": USER_AGENT,
        "start": json.dumps(request.start or str(known.since)),
        # A later day than any: "9" comes after every year in the order of text.
        "end": json.dumps(request.end or "9999"),
    }
    standard, others = IMPORTS[known.layout]
    # In the order that linters ask for.
    third = sorted(["import polars as pl", others], key=lambda line: line.split()[1])
    third.sort(key=lambda line: line.startswith("from"))
    imports = f"{standard}import urllib.parse\nimport urllib.request\n"
    imports += "from pathlib import Path\n\n" + "\n".join(third)

    def rows(indent: str, form: str, missing: str) -> str:
        return "\n".join(
            indent
            + form.format(
                *(
                    missing if text is None else json.dumps(text)
                    for text in (key, *label)
                )
            )
            for key, label in request.chosen.items()
        )

    python = (
        PYTHON_START.format(
            imports=imports,
            chosen=rows("    ", "{}: ({}, {}),", "None"),
            **common,
        )
        + PYTHON_READ[known.layout].format(
            urls="\n".join(f'    "{url}",' for url in urls), **details
        )
        + PYTHON_END.format(value=steps.python_value, more=steps.python_more)
    )
    r = (
        R_START.format(
            chosen=rows("  ", "{}, {}, {},", "NA_character_").removesuffix(","),
            **common,
        )
        + R_READ[known.layout].format(
            urls=",\n".join(f'  "{url}"' for url in urls), **details
        )
        + R_END.format(value=steps.r_value, more=steps.r_more)
    )
    book = "xlrd" if known.layout == "series" else "openpyxl"
    return ReproductionCode(
        tool="eia_get_energy",
        source_url=ELECTRICITY if known.file == ELECTRICITY else " ".join(urls),
        scripts=[
            Script(language="python", code=python, packages=["polars", book]),
            Script(
                language="r",
                code=r,
                packages=["dplyr", "httr2", "readxl", "tidyr"],
            ),
        ],
        notes=[
            f"Units. {known.title}: {known.units}.",
            *known.notes,
            "A later run can return other figures: EIA adds periods and revises.",
        ],
    )
