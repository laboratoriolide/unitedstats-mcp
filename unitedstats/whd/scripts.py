"""Python and R scripts for the minimum wage tools.

Places are checked against the tool's own list, so nothing a caller types becomes code.
The scripts call dol.gov by this server's name, because the site refuses the one that
the other scripts use.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.core.errors import InvalidInput
from unitedstats.core.http import USER_AGENT
from unitedstats.reproduce.schemas import ReproductionCode, Script
from unitedstats.whd.constants import (
    FEDERAL_PAGE,
    FEW_PLACES,
    HISTORY_PAGE,
    NATION,
    NOT_IN_HISTORY,
    NOTICE,
    STATE_PAGE,
    TIPPED_PAGE,
    TYPING_ERRORS,
    WRONG_CELLS,
)
from unitedstats.whd.current import LOCAL, resolve
from unitedstats.whd.history import JANUARY

PYTHON_START = '''\
# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: {url} (no key)
# Output: `data`, and the page as published in data/raw/

# 0. Setup ----

import re
import urllib.request
from html import unescape
from pathlib import Path

import polars as pl

URL = "{url}"
{settings}


def text(html):
    """The words of a piece of the page, without the numbers of its footnotes."""
    html = re.sub(r"<sup>.*?</sup>|<[^>]+>", " ", html, flags=re.DOTALL)
    return " ".join(unescape(html).split())


# 1. Fetch ----

path = Path("data/raw/{file}")
path.parent.mkdir(parents=True, exist_ok=True)
request = urllib.request.Request(URL, headers={{"User-Agent": "{agent}"}})
with urllib.request.urlopen(request, timeout=120) as response:
    path.write_bytes(response.read())
page = path.read_text(encoding="utf-8")

# 2. Prepare ----

'''
R_START = """\
# {about}
# Written by UnitedStats ({tool}) on {today}
# Source: {url} (no key)
# Output: `data`, and the page as published in data/raw/

# 0. Setup ----

library(dplyr)
library(httr2)
library(xml2)

url <- "{url}"
{settings}

# 1. Fetch ----

path <- "data/raw/{file}"
dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
request(url) |>
  req_user_agent("{agent}") |>
  req_perform(path = path)

# 2. Prepare ----

page <- read_html(path, encoding = "UTF-8")
# The numbers of the footnotes would run into the figures.
xml_remove(xml_find_all(page, "//sup"))
clean <- function(node) trimws(gsub("[[:space:]\\u00a0]+", " ", xml_text(node)))
"""

STATE_PYTHON = """\
RATE = r"Basic Minimum Rate \\(per hour\\): ?(.+)"
rows = []
found = set()
# Each place is in an element named after its postal code.
for section in re.split(r'<div id="(?:[a-z]{2}|wdc|cnmi)">', page)[1:]:
    place = text(re.search(r"<h2>(.*?)</h2>", section, re.DOTALL)[1])
    group = None
    for kind, html in re.findall(r"<p([^>]*)>(.*?)(?=</?p\\b)", section, re.DOTALL):
        words = text(html)
        if rate := re.fullmatch(RATE, words):
            # Some places have a rate for each region.
            for part in rate[1].split("; "):
                number, where = re.fullmatch(r"\\$([\\d.]+)(?: \\((.+)\\))?", part).groups()
                rows.append([place, float(number), where or group])
            found.add(place)
            group = None
        elif "applicable" in kind:
            group = words.rstrip(":")
        elif re.match("No state minimum wage law|American Samoa has special", words):
            rows.append([place, None, words])
            found.add(place)
if len(found) != 56:
    raise SystemExit(f"{URL} has another layout: {len(found)} places, not 56")
print(*re.findall(r"Updated:? *[A-Z][a-z]+ [\\d, ]*\\d{4}", text(page))[:1])

data = pl.DataFrame(
    rows, schema={"place": pl.String, "rate": pl.Float64, "applies_to": pl.String},
    orient="row",
).filter(pl.col("place").is_in(PLACES))
print(data)
"""
STATE_R = """\
# Each place is in an element named after its postal code.
sections <- xml_find_all(page, "//div[@id='states']//div[@id][h2]")
read_place <- function(section) {
  paragraphs <- xml_find_all(section, "./p")
  words <- clean(paragraphs)
  is_rate <- grepl("^Basic Minimum Rate \\\\(per hour\\\\):", words)
  is_group <- grepl("applicable", xml_attr(paragraphs, "class")) & !is_rate
  none <- grepl("^No state minimum wage law|^American Samoa has special", words)
  place <- clean(xml_find_first(section, "./h2"))
  if (any(none)) {
    return(data.frame(place = place, rate = NA_real_, applies_to = words[none]))
  }
  lapply(which(is_rate), \\(i) {
    # Some places have a rate for each region.
    parts <- strsplit(sub("^[^$]+", "", words[i]), "; ")[[1]]
    where <- ifelse(grepl("(", parts, fixed = TRUE),
      sub("^[^(]+\\\\((.*)\\\\)$", "\\\\1", parts),
      if (i > 1 && is_group[i - 1]) sub(":$", "", words[i - 1]) else NA
    )
    rate <- as.numeric(sub("^\\\\$([0-9.]+).*", "\\\\1", parts))
    data.frame(place = place, rate = rate, applies_to = where)
  }) |>
    bind_rows()
}
data <- lapply(sections, read_place) |>
  bind_rows()
if (n_distinct(data$place) != 56) stop(url, " has another layout")
words <- clean(page)
message(regmatches(words, regexpr("Updated:? *[A-Z][a-z]+ [0-9, ]*[0-9]{4}", words)))
data <- data |>
  filter(place %in% places)
print(data)
"""
HISTORY_PYTHON = """\
rows = []
for table in re.findall(r"<table.*?</table>", page, re.DOTALL):
    lines = [
        [text(cell) for cell in re.findall(r"<t[dh][ >].*?</t[dh]>", line, re.DOTALL)]
        for line in re.findall(r"<tr.*?</tr>", table, re.DOTALL)
    ]
    years = [int(label[:4]) for label in lines[0][1:]]
    rows += [
        [line[0], year, cell]
        for line in lines[1:]
        for year, cell in zip(years, line[1:], strict=True)
    ]

number = pl.col("read").str.extract_all(r"\\d*\\.\\d\\d").cast(pl.List(pl.Float64))
wrong = pl.concat_str("place", "year", "printed", separator="|").is_in(WRONG)
data = (
    pl.DataFrame(rows, schema=["place", "year", "printed"], orient="row")
    .filter(
        pl.col("place").is_in(PLACES),
        pl.col("year").is_between(FIRST_YEAR, LAST_YEAR),
        ~wrong,
    )
    .filter(pl.lit(not NEWEST_ONLY) | (pl.col("year") == pl.col("year").max()))
    .with_columns(read=pl.col("printed").replace(TYPING_ERRORS))
    # Two rates are the ends of a range, or those of two groups of employers.
    .with_columns(lowest=number.list.min(), highest=number.list.max())
    .drop("read")
    .sort("place", "year")
)
print(data)
"""
HISTORY_R = """\
tables <- xml_find_all(page, "//table")
read_table <- function(table) {
  lines <- lapply(xml_find_all(table, ".//tr"), \\(line) {
    clean(xml_find_all(line, "./td|./th"))
  })
  years <- as.integer(substr(lines[[1]][-1], 1, 4))
  lapply(lines[-1], \\(line) {
    data.frame(place = line[1], year = years, printed = line[-1])
  }) |>
    bind_rows()
}
data <- lapply(tables, read_table) |>
  bind_rows() |>
  filter(
    place %in% places, year >= first_year, year <= last_year,
    !paste(place, year, printed, sep = "|") %in% wrong
  ) |>
  filter(!newest_only | year == max(year))
# Two rates are the ends of a range, or those of two groups of employers.
read <- ifelse(data$printed %in% names(typing_errors),
  typing_errors[data$printed], data$printed
)
numbers <- lapply(regmatches(read, gregexpr("[0-9]*\\\\.[0-9]{2}", read)), as.numeric)
end <- function(of) {
  vapply(numbers, \\(n) if (length(n)) of(n) else NA_real_, numeric(1))
}
data <- data |>
  mutate(lowest = end(min), highest = end(max)) |>
  arrange(place, year)
print(data)
"""
FEDERAL_PYTHON = """\
lines = [
    [text(cell) for cell in re.findall(r"<td.*?</td>", line, re.DOTALL)]
    for line in re.findall(r"<tr.*?</tr>", page, re.DOTALL)
]
columns = ["effective_date", "since_1938_act", "since_1961", "since_1966"]
day = pl.col("effective_date").str.replace(".", "", literal=True)
data = (
    pl.DataFrame([line for line in lines if line], schema=columns, orient="row")
    .with_columns(
        effective_date=day.str.to_date("%b %d, %Y"),
        # The headline rate. Blank where only that of other groups changed.
        rate=pl.col("since_1938_act").str.extract(r"\\$([\\d.]+)").cast(pl.Float64),
    )
    .filter(pl.col("effective_date").dt.year().is_between(FIRST_YEAR, LAST_YEAR))
)
print(data)
"""
FEDERAL_R = """\
lines <- lapply(xml_find_all(page, "//table//tr[td]"), \\(line) {
  clean(xml_find_all(line, "./td"))
})
months <- c("Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
day <- "^([A-Z][a-z]{2})[.]? ([0-9]+), ([0-9]{4})$"
data <- as.data.frame(do.call(rbind, lines))
names(data) <- c("effective_date", "since_1938_act", "since_1961", "since_1966")
data <- data |>
  mutate(
    effective_date = as.Date(paste(
      sub(day, "\\\\3", effective_date),
      match(sub(day, "\\\\1", effective_date), months),
      sub(day, "\\\\2", effective_date),
      sep = "-"
    )),
    # The headline rate. Blank where only that of other groups changed.
    rate = as.numeric(ifelse(since_1938_act == "", NA,
      sub("^\\\\$([0-9.]+).*", "\\\\1", since_1938_act)
    )),
    year = as.integer(format(effective_date, "%Y"))
  ) |>
  filter(year >= first_year, year <= last_year) |>
  select(-year)
print(data)
"""
TIPPED_PYTHON = """\
rows = []
place = None
for line in re.findall(r"<tr.*?</tr>", page, re.DOTALL):
    cells = re.findall(r"<td.*?</td>", line, re.DOTALL)
    if len(cells) != 5:
        continue
    # The names of the places are in bold. The rows without one belong to the last.
    if name := re.search(r"<strong>(.*?)</strong>", cells[0], re.DOTALL):
        place = text(name[1]).strip("*: ")
    rows.append([place, *map(text, cells)])

columns = ["place", "jurisdiction", "combined", "tip_credit", "cash_wage", "tipped_means"]
data = pl.DataFrame(rows, schema=columns, orient="row").filter(
    pl.col("place").is_in(PLACES)
)
print(data)
"""
TIPPED_R = """\
lines <- xml_find_all(page, "//table//tr[count(td) = 5]")
cells <- lapply(lines, \\(line) clean(xml_find_all(line, "./td")))
# The names of the places are in bold. The rows without one belong to the last.
name <- clean(xml_find_first(lines, "./td[1]//strong"))
name <- gsub("[*:]", "", name)
data <- as.data.frame(do.call(rbind, cells))
names(data) <- c("jurisdiction", "combined", "tip_credit", "cash_wage", "tipped_means")
data <- data |>
  mutate(place = name[!is.na(name)][cumsum(!is.na(name))], .before = 1) |>
  filter(place %in% places)
print(data)
"""

STRICT = ConfigDict(extra="forbid")
UNITS = "Units: U.S. dollars per hour, not adjusted for inflation."


def _code(
    tool: str,
    about: str,
    url: str,
    settings: tuple[str, str],
    bodies: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    shared = {
        "about": about,
        "tool": tool,
        "today": f"{datetime.now(UTC):%Y-%m-%d}",
        "url": url,
        "agent": USER_AGENT,
        "file": url.rsplit("/", 1)[1] + ".html",
    }
    python = PYTHON_START.format(**shared, settings=settings[0]) + bodies[0]
    r = R_START.format(**shared, settings=settings[1]) + bodies[1]
    return ReproductionCode(
        tool=tool,
        source_url=url,
        scripts=[
            Script(language="python", code=python, packages=["polars"]),
            Script(language="r", code=r, packages=["dplyr", "httr2", "xml2"]),
        ],
        notes=[UNITS, *notes, NOTICE],
    )


def _list(names: list[str]) -> tuple[str, str]:
    """The names as a list of Python and as one of R."""
    quoted = [json.dumps(name) for name in names]
    return (
        "[\n" + "".join(f"    {name},\n" for name in quoted) + "]",
        "c(\n" + ",\n".join(f"  {name}" for name in quoted) + "\n)",
    )


def _names(places: list[str] | None, spelled: dict[str, str]) -> tuple[str, str]:
    """The places as a page writes them, for the settings of both scripts."""
    names = resolve(places or [NATION])
    python, r = _list([spelled.get(name, name) for name in names])
    return f"PLACES = {python}", f"places <- {r}"


def _federal(tool: str, first: int, last: int) -> ReproductionCode:
    return _code(
        tool,
        "Every change of the federal minimum wage",
        FEDERAL_PAGE,
        (
            f"FIRST_YEAR = {first}\nLAST_YEAR = {last}",
            f"first_year <- {first}\nlast_year <- {last}",
        ),
        (FEDERAL_PYTHON, FEDERAL_R),
        [
            (
                "Each rate lasts until the next one, and the last one is in force. The "
                "script gives only the changes of the years asked."
            ),
            (
                "The page's $1.00 for February 1, 1970 is a likely misprint, which the "
                "tool leaves out."
            ),
        ],
    )


@validate_call(config=STRICT)
def current_scripts(places: list[str] | None = None) -> ReproductionCode:
    tool = "whd_get_minimum_wages"
    names = [name for name in resolve(places or [NATION]) if name != NATION]
    if not names:
        return _federal(tool, 0, 9999)
    return _code(
        tool,
        "Minimum wage in force, by state",
        STATE_PAGE,
        _names(names, {}),
        (STATE_PYTHON, STATE_R),
        [
            (
                "These are the states' own rates. Where they are lower than the federal "
                "one, or there is none, the federal rate applies to most workers."
            ),
            (
                "Many states change their rate on January 1, and some on July 1. If the "
                "date that the script prints is before the last of those days, the rates "
                "can be out of date. If it is a few days before one, they can be those of "
                "that day on: the tool's `effective_date` says it."
            ),
            (
                "The script does not compare the page with the Division's other table, as "
                "the tool does."
            ),
            LOCAL,
        ],
    )


@validate_call(config=STRICT)
def history_scripts(
    places: list[str] | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> ReproductionCode:
    tool = "whd_get_minimum_wage_history"
    names = [name for name in resolve(places or [NATION]) if name != NATION]
    first, last = start_year or 0, end_year or 9999
    python = f"FIRST_YEAR = {first}\nLAST_YEAR = {last}"
    r = f"first_year <- {first}\nlast_year <- {last}"
    if not names:
        return _federal(tool, first, last)
    names = [name for name in names if name not in NOT_IN_HISTORY]
    if not names:
        raise InvalidInput("The Division's history leaves those places out.")
    newest = len(names) > FEW_PLACES and not start_year
    listed = _names(names, {"Virgin Islands": "U.S. Virgin Islands"})
    wrong = _list([f"{p}|{y}|{cell}" for (p, y), cell in WRONG_CELLS.items()])
    errors = json.dumps(TYPING_ERRORS)
    right, printed = _list(list(TYPING_ERRORS.values())), _list(list(TYPING_ERRORS))
    return _code(
        tool,
        "Minimum wage by state and year",
        HISTORY_PAGE,
        (
            (
                f"{listed[0]}\n{python}\nNEWEST_ONLY = {newest}\n"
                f"# Likely misprints, left out while the page has them.\nWRONG = {wrong[0]}\n"
                f"TYPING_ERRORS = {errors}"
            ),
            (
                f"{listed[1]}\n{r}\nnewest_only <- {str(newest).upper()}\n"
                f"# Likely misprints, left out while the page has them.\nwrong <- {wrong[1]}\n"
                f"typing_errors <- {right[1]}\nnames(typing_errors) <- {printed[1]}"
            ),
        ),
        (HISTORY_PYTHON, HISTORY_R),
        [JANUARY, "A few old rates are per day or week, as `printed` says."],
    )


@validate_call(config=STRICT)
def tipped_scripts(places: list[str] | None = None) -> ReproductionCode:
    names = [NATION, *(n for n in resolve(places or [NATION]) if n != NATION)]
    spelled = {
        NATION: "FEDERAL",
        "Northern Mariana Islands": "Commonwealth of the Northern Mariana Islands",
    }
    return _code(
        "whd_get_tipped_wages",
        "Minimum cash wage of tipped workers, by state",
        TIPPED_PAGE,
        _names(names, spelled),
        (TIPPED_PYTHON, TIPPED_R),
        ["The columns are as the page prints them, with its words.", LOCAL],
    )
