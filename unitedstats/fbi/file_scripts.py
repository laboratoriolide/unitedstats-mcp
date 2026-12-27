"""Python and R scripts for the FBI's yearly files, which need no key.

The crime, the state and the years passed the tool's own checks. The name of a city has
no quote, backslash or line break, so nothing a caller types becomes code.
"""

import json
import re
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.core.errors import InvalidInput
from unitedstats.fbi import yearly
from unitedstats.fbi.constants import (
    AGENCY,
    CITIES,
    DOWNLOADS,
    ESTIMATES,
    FIRST_CITY_YEAR,
    NATION,
    NOTICE,
    OFFENSES,
    SIGNER,
    YearlyCrime,
)
from unitedstats.fbi.files import HEADINGS, US
from unitedstats.irs.constants import STATES
from unitedstats.reproduce.schemas import ReproductionCode, Script

CITY_NAME = re.compile(r"[\w .,'&()/-]{1,80}")

HEADER = """\
# {title}
# Written by UnitedStats ({tool}) on {today}
# Source: {agency} (no key), from
# {page}
# Output: `data`, and the raw files in data/raw/

# 0. Setup ----

"""

PYTHON_FETCH = """\
import json
import re
import time
import urllib.error
import urllib.request
{imports}from datetime import date
from pathlib import Path
from urllib.parse import quote

import openpyxl
import polars as pl

SIGNER = "{signer}?key="
{settings}

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)

# 1. Fetch, keeping the raw files ----


def get(url):
    request = urllib.request.Request(url, headers={{"User-Agent": "unitedstats-script"}})
    # The site does not answer at times, so try up to three times.
    for wait in (2, 4, None):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.read()
        except OSError as error:
            refused = isinstance(error, urllib.error.HTTPError) and error.code < 500
            if refused or wait is None:
                raise
            time.sleep(wait)


def fetch(name, years):
    \"\"\"The file of the first of `years` that has one.\"\"\"
    for year in years:
        path = name.replace("{{year}}", str(year)).replace("{{first}}", str(year - 19))
        # The FBI answers with the address of the day, or {{}} if there is no such file.
        address = json.loads(get(SIGNER + quote(path))).get(path)
        if address:
            raw = raw_dir / path.split("/")[-1].replace(".csv", ".xlsx")
            raw.write_bytes(get(address))
            return raw
    raise SystemExit(f"The FBI has no file {{name}} for {{list(years)}}")


def clean(cell):
    \"\"\"Without line breaks and the number of a footnote.\"\"\"
    text = " ".join(str(cell or "").split()).replace("- ", "-")
    return re.sub(r"\\s*\\d+$", "", text)


newest = date.today().year - 1
recent = range(newest, newest - 3, -1)
"""

PYTHON_YEARLY = """\

# 2. Prepare ----

found = {{}}
if STATE or START:
    # An Excel workbook, in spite of its name.
    book = openpyxl.load_workbook(fetch(ESTIMATES, recent), read_only=True)
    heading, *rows = book.worksheets[0].iter_rows(values_only=True)
    for row in rows:
        row = dict(zip(heading, row))
        # By name: the row of North Dakota in 2022 has the letters of North Carolina.
        name = clean(row["state_name"]) if row["state_abbr"] else ""
        if row["year"] and name == STATE:
            # The FBI's newer definition of rape, where the file has it.
            old, new = row["rape_legacy"], row["rape_revised"]
            row["rape"] = old if new is None else new
            found[row["year"]] = (row[CRIME], row["population"], row["caveats"])
if not STATE:
    # The last 20 years, with the FBI's corrections.
    book = openpyxl.load_workbook(fetch(NATION, recent), read_only=True)
    rows = [list(r) for r in book.worksheets[0].iter_rows(values_only=True)]
    start = next(i for i, r in enumerate(rows) if r[0] == "Year")
    heading = [clean(cell).lower() for cell in rows[start]]
    for row in rows[start + 1 :]:
        # 20214 is 2021 with footnote 4. The rows end where the notes start.
        if not re.fullmatch(r"\\d{{4,5}}", str(row[0]).strip()):
            break
        counts = (row[heading.index(HEADING)], row[heading.index("population")])
        found[int(str(row[0])[:4])] = (*counts, None)

last = END or max(found)
first = START or last - {count} + 1
data = pl.DataFrame(
    [
        (year, offenses, round(100_000 * offenses / people, 1), people, note)
        for year, (offenses, people, note) in sorted(found.items(), reverse=True)
        if first <= year <= last
    ],
    schema=["year", "offenses", "rate", "population", "fbi_note"],
    orient="row",
    infer_schema_length=None,
)
print(data)
"""

PYTHON_CITY = """\

# 2. Prepare ----

found = []
for wanted in [[year] for year in YEARS] or [recent]:
    path = fetch(CITIES, wanted)
    with zipfile.ZipFile(path) as folder:
        (member,) = [n for n in folder.namelist() if "Table_8_" in n]
        content = io.BytesIO(folder.read(member))
    book = openpyxl.load_workbook(content, read_only=True)
    rows = list(book.worksheets[0].iter_rows(values_only=True))
    start = next(i for i, r in enumerate(rows) if r[0] == "State")
    heading = [clean(cell).lower() for cell in rows[start]]
    state = ""
    for row in rows[start + 1 :]:
        # In some years only the first city of a state has its name.
        state = clean(row[0]) or state
        if state.lower() == STATE.lower() and clean(row[1]).lower() in NAMES:
            people = row[heading.index("population")]
            for name, crime in CRIMES.items():
                offenses = row[heading.index(name)]
                known = people and offenses is not None
                rate = round(100_000 * offenses / people, 1) if known else None
                year = int(re.search(r"\\d{{4}}", path.name)[0])
                found.append((year, clean(row[1]), crime, offenses, rate, people))
if not found:
    raise SystemExit("The FBI's table does not have this city")
data = pl.DataFrame(
    found,
    schema=["year", "city", "crime", "offenses", "rate", "population"],
    orient="row",
    infer_schema_length=None,
)
print(data)
"""

R_FETCH = """\
library(dplyr)
library(httr2)
library(jsonlite)
library(readxl)

signer <- "{signer}"
{settings}

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

# 1. Fetch, keeping the raw files ----

# The site does not answer at times, so try up to three times. It can take longer to
# connect than the 10 seconds that R allows.
ask <- function(url) {{
  request(url) |>
    req_user_agent("unitedstats-script") |>
    req_options(connecttimeout = 60) |>
    req_retry(
      max_tries = 3,
      retry_on_failure = TRUE,
      is_transient = \\(reply) resp_status(reply) %in% c(429, 500:599)
    )
}}

# The file of the first of `years` that has one.
fetch <- function(name, years) {{
  for (year in years) {{
    path <- gsub("{{year}}", year, name, fixed = TRUE)
    path <- gsub("{{first}}", year - 19, path, fixed = TRUE)
    # The FBI answers with the address of the day, or {{}} if there is no such file.
    address <- ask(signer) |>
      req_url_query(key = path) |>
      req_perform() |>
      resp_body_string() |>
      fromJSON()
    if (length(address) > 0) {{
      raw <- file.path("data/raw", sub("[.]csv$", ".xlsx", basename(path)))
      ask(address[[1]]) |>
        req_perform(path = raw)
      return(raw)
    }}
  }}
  stop("The FBI has no file ", name, " for these years")
}}

# Without line breaks and the number of a footnote.
clean <- function(cell) {{
  text <- gsub("- ", "-", trimws(gsub("\\\\s+", " ", coalesce(cell, ""))), fixed = TRUE)
  sub("\\\\s*[0-9]+$", "", text)
}}

# Every cell of the first sheet, as text.
cells <- function(path) {{
  sheet <- read_excel(
    path,
    col_names = FALSE, col_types = "text", .name_repair = "minimal"
  )
  unname(as.matrix(sheet))
}}

newest <- as.integer(format(Sys.Date(), "%Y")) - 1
recent <- newest - 0:2
"""

R_YEARLY = """\

# 2. Prepare ----

data <- tibble()
if (state != "" || !is.na(start)) {{
  # An Excel workbook, in spite of its name.
  all <- cells(fetch(estimates, recent))
  column <- function(name) all[-1, match(name, all[1, ])]
  # By name: the row of North Dakota in 2022 has the letters of North Carolina.
  place <- if_else(is.na(column("state_abbr")), "", clean(column("state_name")))
  # The FBI's newer definition of rape, where the file has it.
  counts <- if (crime == "rape") {{
    coalesce(column("rape_revised"), column("rape_legacy"))
  }} else {{
    column(crime)
  }}
  data <- tibble(
    year = as.numeric(column("year")),
    offenses = as.numeric(counts),
    population = as.numeric(column("population")),
    fbi_note = column("caveats")
  )[place == state, ]
}}
if (state == "") {{
  # The last 20 years, with the FBI's corrections.
  all <- cells(fetch(nation, recent))
  from <- match("Year", all[, 1])
  names <- tolower(clean(all[from, ]))
  # 20214 is 2021 with footnote 4. The rows end where the notes start.
  is_year <- grepl("^[0-9]{{4,5}}$", trimws(all[-(1:from), 1]))
  rows <- from + seq_len(match(FALSE, is_year) - 1)
  corrected <- tibble(
    year = as.numeric(substr(all[rows, 1], 1, 4)),
    offenses = as.numeric(all[rows, match(heading, names)]),
    population = as.numeric(all[rows, match("population", names)]),
    fbi_note = NA_character_
  )
  data <- bind_rows(corrected, if (nrow(data)) anti_join(data, corrected, by = "year"))
}}
last <- coalesce(end, max(data$year))
first <- coalesce(start, last - {count} + 1)
data <- data |>
  filter(year >= first, year <= last) |>
  mutate(rate = round(1e5 * offenses / population, 1), .after = offenses) |>
  arrange(desc(year))
print(data, n = Inf)
"""

R_CITY = """\

# 2. Prepare ----

data <- tibble()
for (wanted in if (length(years)) as.list(years) else list(recent)) {{
  path <- fetch(cities, wanted)
  member <- grep("Table_8_", unzip(path, list = TRUE)$Name, value = TRUE)
  all <- cells(unzip(path, files = member, exdir = tempdir()))
  from <- match("State", all[, 1])
  names <- tolower(clean(all[from, ]))
  all <- all[-(1:from), ]
  # In some years only the first city of a state has its name.
  states <- clean(all[, 1])
  states <- states[states != ""][cumsum(states != "")]
  is_city <- tolower(states) == tolower(state) & tolower(clean(all[, 2])) %in% places
  for (row in which(is_city)) {{
    data <- bind_rows(data, tibble(
      year = as.numeric(sub(".*([0-9]{{4}})[.]zip$", "\\\\1", path)),
      city = clean(all[row, 2]),
      crime = unname(crimes),
      offenses = as.numeric(all[row, match(names(crimes), names)]),
      population = as.numeric(all[row, match("population", names)])
    ))
  }}
}}
if (nrow(data) == 0) stop("The FBI's table does not have this city")
data <- mutate(
  data,
  rate = if_else(population > 0, round(1e5 * offenses / population, 1), NA),
  .after = offenses
)
print(data, n = Inf)
"""


def _code(
    tool: str,
    title: str,
    python: tuple[str, str, str],
    r: tuple[str, str],
    notes: list[str],
) -> ReproductionCode:
    header = HEADER.format(
        title=title,
        tool=tool,
        today=f"{datetime.now(UTC):%Y-%m-%d}",
        agency=AGENCY,
        page=DOWNLOADS,
    )
    imports, settings, body = python
    r_settings, r_body = r
    return ReproductionCode(
        tool=tool,
        source_url=DOWNLOADS,
        scripts=[
            Script(
                language="python",
                code=header
                + PYTHON_FETCH.format(signer=SIGNER, imports=imports, settings=settings)
                + body.format(count=yearly.DEFAULT_YEARS),
                packages=["openpyxl", "polars"],
            ),
            Script(
                language="r",
                code=header
                + R_FETCH.format(signer=SIGNER, settings=r_settings)
                + r_body.format(count=yearly.DEFAULT_YEARS),
                packages=["dplyr", "httr2", "jsonlite", "readxl"],
            ),
        ],
        notes=[
            (
                "Units: offenses are counts, and rate is per 100,000 people, computed "
                "from the two figures of the FBI. An empty value is not zero."
            ),
            *notes,
            NOTICE,
        ],
    )


@validate_call(config=ConfigDict(extra="forbid"))
def yearly_scripts(
    crime: YearlyCrime,
    state: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> ReproductionCode:
    place = yearly.find_place(state)
    if start_year is None and end_year is not None:
        start_year = end_year - yearly.DEFAULT_YEARS + 1
    name = "" if place == US else STATES[place]
    heading = next(h for h, c in HEADINGS.items() if c == crime)
    settings = (
        f'ESTIMATES = "{ESTIMATES}"\n'
        f'NATION = (\n    "{NATION[:60]}"\n    "{NATION[60:]}"\n)\n'
        f'CRIME, HEADING = "{crime}", "{heading}"\n'
        "# Empty means the nation.\n"
        f'STATE = "{name}"\n'
        f"# None means the newest {yearly.DEFAULT_YEARS} years.\n"
        f"START, END = {start_year}, {end_year}"
    )
    r_settings = (
        f'estimates <- "{ESTIMATES}"\n'
        f'nation <- paste0(\n  "{NATION[:60]}",\n  "{NATION[60:]}"\n)\n'
        f'crime <- "{crime}"\nheading <- "{heading}"\n'
        "# Empty means the nation.\n"
        f'state <- "{name}"\n'
        f"# NA means the newest {yearly.DEFAULT_YEARS} years.\n"
        f"start <- {start_year or 'NA_real_'}\nend <- {end_year or 'NA_real_'}"
    )
    return _code(
        "fbi_get_yearly_crime",
        f"{OFFENSES[crime].title} by year, {name or 'United States'}",
        ("", settings, PYTHON_YEARLY),
        (r_settings, R_YEARLY),
        [
            yearly.KNOWN,
            yearly.RAPE,
            yearly.YEAR_2021 if name else yearly.YEAR_2021_US,
            yearly.STATES_DIFFER
            if name
            else "The last 20 years come from the FBI's newest table, and the years "
            "before from another file, which it corrects at different times.",
            yearly.NO_RANKING,
        ],
    )


@validate_call(config=ConfigDict(extra="forbid"))
def city_scripts(
    city: str, state: str, years: list[int] | None = None
) -> ReproductionCode:
    place = STATES[yearly.find_state(state)]
    words = " ".join(city.split())
    if not CITY_NAME.fullmatch(words):
        raise InvalidInput(f"{city!r} is not the name of a city.")
    chosen = sorted(set(years or []), reverse=True)
    if chosen and chosen[-1] < FIRST_CITY_YEAR or len(chosen) > yearly.MAX_CITY_YEARS:
        raise InvalidInput(
            f"Give up to {yearly.MAX_CITY_YEARS} years, from {FIRST_CITY_YEAR} on."
        )
    # The table says New York, and not New York City.
    names = list(dict.fromkeys([words.lower(), re.sub(r" city$", "", words.lower())]))
    crimes = ",\n".join(f'    "{h}": "{c}"' for h, c in HEADINGS.items())
    r_crimes = ",\n".join(f'  "{h}" = "{c}"' for h, c in HEADINGS.items())
    settings = (
        f'CITIES = "{CITIES}"\n'
        f'STATE = "{place}"\nNAMES = {json.dumps(names, ensure_ascii=False)}\n'
        "# Empty means the newest.\n"
        f"YEARS = {chosen}\n"
        f"CRIMES = {{\n{crimes},\n}}"
    )
    r_names = ", ".join(json.dumps(n, ensure_ascii=False) for n in names)
    r_settings = (
        f'cities <- "{CITIES}"\nstate <- "{place}"\nplaces <- c({r_names})\n'
        "# Empty means the newest.\n"
        f"years <- c({', '.join(map(str, chosen))})\n"
        f"crimes <- c(\n{r_crimes}\n)"
    )
    return _code(
        "fbi_get_city_crime",
        f"Crimes reported by the police of a city in {place}",
        ("import io\nimport zipfile\n", settings, PYTHON_CITY),
        (r_settings, R_CITY),
        [yearly.KNOWN, yearly.CITY, yearly.NO_RANKING],
    )
