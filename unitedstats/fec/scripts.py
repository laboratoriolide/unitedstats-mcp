"""Python and R scripts for the FEC tools.

What a caller types is checked first and written as numbers or codes, never as text.
"""

import json
from datetime import UTC, datetime

from pydantic import ConfigDict, validate_call

from unitedstats.core.errors import InvalidInput
from unitedstats.fec import candidates, committees, files
from unitedstats.fec.constants import (
    CAMPAIGN,
    CANDIDATE_AMOUNTS,
    CANDIDATE_TEXTS,
    COMMITTEE_AMOUNTS,
    COMMITTEE_TEXTS,
    FIRST_COMMITTEES,
    FIRST_LINKS,
    JOINT,
    KINDS,
    LETTERS,
    LICENCE,
    NO_TRAINING,
    PAGE,
    PARTY,
    SUPER_PAC,
    UNITS,
    Kind,
    Office,
)
from unitedstats.fec.files import CANDIDATE_ID, address, two_years
from unitedstats.reproduce.schemas import ReproductionCode, Script

STRICT = ConfigDict(extra="forbid")
LINK_COLUMNS = {"candidate": 0, "election": 1, "committee": 3}

PYTHON = """\
{header}
# 0. Setup ----

import io
import time
import urllib.request
import zipfile
from pathlib import Path

import polars as pl

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)


# The files have no header. FEC describes their columns, counted here from 1.
def read(url, texts, amounts=None):
    request = urllib.request.Request(url, headers={{"User-Agent": "unitedstats-script"}})
    with urllib.request.urlopen(request, timeout=300) as response:
        content = response.read()
    (raw_dir / url.rsplit("/", 1)[1]).write_bytes(content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        text = archive.read(archive.namelist()[0])
    rows = pl.read_csv(
        text, separator="|", has_header=False, infer_schema=False, quote_char=None
    )
    # FEC asks programs to wait ten seconds between requests.
    time.sleep(10)
    # By position, because the names polars gives them depend on its version.
    table = rows.select(
        **{{name: pl.nth(at - 1) for name, at in texts.items()}},
        **{{
            name: pl.nth(at - 1).cast(pl.Float64)
            for name, at in (amounts or {{}}).items()
        }},
    )
    # An amount that is 0 on every row is one the file of that period does not have.
    return table.drop([name for name in amounts or {{}} if not (table[name] != 0).any()])


# 1. Fetch and prepare. Amounts are in dollars ----
{body}
print(data)
"""

R = """\
{header}
# 0. Setup ----

library(dplyr)
library(httr2)

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)

# The files have no header. FEC describes their columns, counted here from 1.
read_file <- function(url, texts, amounts = c()) {{
  path <- file.path("data/raw", basename(url))
  request(url) |>
    req_user_agent("unitedstats-script") |>
    req_perform(path = path)
  rows <- read.table(
    unz(path, unzip(path, list = TRUE)$Name[1], encoding = "UTF-8"),
    sep = "|", quote = "", comment.char = "", colClasses = "character", fill = TRUE
  )
  # FEC asks programs to wait ten seconds between requests.
  Sys.sleep(10)
  as_tibble(rows) |>
    select(all_of(c(texts, amounts))) |>
    mutate(across(all_of(names(amounts)), as.numeric)) |>
    # An amount that is 0 on every row is one the file of that period does not have.
    select(!(any_of(names(amounts)) & where(function(x) all(x == 0, na.rm = TRUE))))
}}

# 1. Fetch and prepare. Amounts are in dollars ----
{body}
print(data)
"""

CANDIDATES_PY = """
data = (
    read(
        "{url}",
        {texts},
        {amounts},
    )
    .filter({keep})
)
"""
CANDIDATES_R = """
data <- read_file(
  "{url}",
  {texts},
  {amounts}
) |>
  filter({keep})
"""
LINKS_PY = """
links = read("{links}", {link_columns})
"""
LINKS_R = """
links <- read_file("{links}", {link_columns})
"""
# People who run in another year are left out, as the tool does.
RUNNING_PY = """
# FEC also lists people who were running in other years.
running = links.filter(pl.col("election").is_in({elections}))["candidate"].to_list()
known = links["candidate"].to_list()
data = data.filter(
    pl.col("number").is_in(running) | ~pl.col("number").is_in(known)
)
links = links.filter(pl.col("candidate").is_in(running))
"""
RUNNING_R = """
# FEC also lists people who were running in other years.
running <- links$candidate[links$election %in% c({elections})]
data <- filter(data, number %in% running | !number %in% links$candidate)
links <- filter(links, candidate %in% running)
"""
LINKED_PY = """
# PACs that FEC links to these candidates. Their money is not in `data`.
pacs = read(
    "{pacs}",
    {texts},
    {amounts},
)
linked_pacs = (
    links.filter(
        pl.col("candidate").is_in(data["number"].to_list())
        # Some candidates have no row, because all their money moved.
        | pl.col("candidate").str.contains("{pattern}")
    )
    .select("candidate", "committee")
    .unique()
    .join(pacs, left_on="committee", right_on="number", validate="m:1")
    .filter(
        pl.col("kind").is_in({kinds}),
        pl.col("designation") != "{joint}",
        (pl.col("raised") > 0) | (pl.col("spent") > 0),
    )
    .sort("raised", descending=True, nulls_last=True)
)
print(linked_pacs)
"""
LINKED_R = """
# PACs that FEC links to these candidates. Their money is not in `data`.
pacs <- read_file(
  "{pacs}",
  {texts},
  {amounts}
)
linked_pacs <- links |>
  # Some candidates have no row, because all their money moved.
  filter(candidate %in% data$number | grepl("{pattern}", candidate)) |>
  distinct(candidate, committee) |>
  inner_join(pacs, by = join_by(committee == number)) |>
  filter(
    kind %in% c({kinds}),
    designation != "{joint}",
    raised > 0 | spent > 0
  ) |>
  arrange(desc(raised))
print(linked_pacs)
"""
TOP_PY = """
data = data.sort("raised", descending=True, nulls_last=True).head({top})
"""
TOP_R = """
data <- data |>
  arrange(desc(raised)) |>
  head({top})
"""
COMMITTEES_PY = """
data = (
    read(
        "{url}",
        {texts},
        {amounts},
    )
    .filter({keep})
)
"""
COMMITTEES_R = """
data <- read_file(
  "{url}",
  {texts},
  {amounts}
) |>
  filter({keep})
"""


def _python_columns(columns: dict[str, int]) -> str:
    return json.dumps({name: at + 1 for name, at in columns.items()})


def _r_columns(columns: dict[str, int]) -> str:
    return f"c({', '.join(f'{name} = {at + 1}' for name, at in columns.items())})"


def _quoted(texts: tuple[str, ...]) -> str:
    return ", ".join(json.dumps(text) for text in texts)


def _code(
    tool: str, title: str, url: str, python: str, r: str, notes: list[str]
) -> ReproductionCode:
    header = (
        f"# {title}\n"
        f"# Written by UnitedStats ({tool}) on {datetime.now(UTC):%Y-%m-%d}\n"
        "# Source: Federal Election Commission, bulk data files (no key)\n"
        f"# {PAGE}\n"
        "# Output: `data`, and the raw files in data/raw/\n"
    )
    scripts = [
        Script(
            language="python",
            code=PYTHON.format(header=header, body=python.rstrip("\n")),
            packages=["polars"],
        ),
        Script(
            language="r",
            code=R.format(header=header, body=r.rstrip("\n")),
            packages=["dplyr", "httr2"],
        ),
    ]
    return ReproductionCode(
        tool=tool,
        source_url=url,
        scripts=scripts,
        notes=[f"Units: {UNITS}.", *notes, LICENCE, NO_TRAINING],
    )


@validate_call(config=STRICT)
def candidate_scripts(
    candidate: str | None = None,
    office: Office | None = None,
    state: str | None = None,
    district: int | None = None,
    year: int | None = None,
    top: int = 10,
) -> ReproductionCode:
    scope = candidates.check_scope(candidate, office, state, district)
    period = files.check_period(year)
    if candidate is not None:
        pattern = candidate.strip().upper()
        if not CANDIDATE_ID.fullmatch(pattern):
            raise InvalidInput(
                "A script needs FEC's number of the candidate, so that it cannot take "
                "another with the same name. Pass the result's candidate_id."
            )
    else:
        assert scope.office
        # The number of a candidate for Congress has the state and the district.
        pattern = f"^{LETTERS[scope.office]}"
        if scope.state:
            pattern += f".{scope.state}{scope.district or ''}"
    texts, amounts = CANDIDATE_TEXTS, CANDIDATE_AMOUNTS
    letter = LETTERS[scope.office] if scope.office else ""
    if candidate is not None:
        keep_py, keep_r = f'pl.col("number") == "{pattern}"', f'number == "{pattern}"'
    else:
        keep_py = f'pl.col("number").str.starts_with("{letter}")'
        keep_r = f'startsWith(number, "{letter}")'
    for column, code in (("state", scope.state), ("district", scope.district)):
        if candidate is None and code:
            keep_py += f', pl.col("{column}") == "{code}"'
            keep_r += f', {column} == "{code}"'
    url = address("weball", period)
    python = CANDIDATES_PY.format(
        url=url,
        texts=_python_columns(texts),
        amounts=_python_columns(amounts),
        keep=keep_py,
    )
    r = CANDIDATES_R.format(
        url=url,
        texts=_r_columns(texts),
        amounts=_r_columns(amounts),
        keep=keep_r,
    )
    notes = [candidates.TWO_YEARS.format(period=two_years(period))]
    if period >= FIRST_LINKS:
        links = address("ccl", period)
        python += LINKS_PY.format(
            links=links, link_columns=_python_columns(LINK_COLUMNS)
        )
        r += LINKS_R.format(links=links, link_columns=_r_columns(LINK_COLUMNS))
        if candidate is None:
            years = _quoted(tuple(str(one) for one in scope.elections(period)))
            python += RUNNING_PY.format(elections=f"[{years}]")
            r += RUNNING_R.format(elections=years)
        kinds = _quoted(tuple(one for one in KINDS if one not in (*PARTY, *CAMPAIGN)))
        about = {
            "pacs": address("webk", period),
            "pattern": pattern,
            "joint": JOINT,
        }
        texts, amounts = COMMITTEE_TEXTS, COMMITTEE_AMOUNTS
        python += LINKED_PY.format(
            **about,
            kinds=f"[{kinds}]",
            texts=_python_columns(texts),
            amounts=_python_columns(amounts),
        )
        r += LINKED_R.format(
            **about,
            kinds=kinds,
            texts=_r_columns(texts),
            amounts=_r_columns(amounts),
        )
        notes.append(
            "Read `linked_pacs` with `data`. When a campaign's own committee becomes a "
            "PAC, FEC moves its money of the two years there, out of the candidate's row."
        )
    return _code(
        "fec_get_candidate_money",
        f"Campaign money of candidates, {two_years(period)}",
        url,
        python + TOP_PY.format(top=top),
        r + TOP_R.format(top=top),
        [*notes, candidates.THROUGH, candidates.TRANSFERS, candidates.OUTSIDE],
    )


@validate_call(config=STRICT)
def committee_scripts(
    name: str | None = None,
    kind: Kind | None = None,
    year: int | None = None,
    top: int = 10,
) -> ReproductionCode:
    if (name is None) == (kind is None):
        raise InvalidInput("Give a `name` or a `kind`, and not both.")
    period = files.check_period(year, FIRST_COMMITTEES)
    if name is not None:
        number = committees.find_number(name)
        if number is None:
            raise InvalidInput(
                "A script needs FEC's number of the committee. Pass the result's "
                "committee_id as `name`."
            )
        python, r = f'pl.col("number") == "{number}"', f'number == "{number}"'
    elif kind == "joint":
        python = f'pl.col("designation") == "{JOINT}"'
        r = f'designation == "{JOINT}"'
    else:
        types = {"party": PARTY, "pac": committees.PACS, "super_pac": SUPER_PAC}
        codes = _quoted(types[kind or "pac"])
        python = f'pl.col("kind").is_in([{codes}]), pl.col("designation") != "{JOINT}"'
        r = f'kind %in% c({codes}), designation != "{JOINT}"'
    url = address("webk", period)
    texts, amounts = COMMITTEE_TEXTS, COMMITTEE_AMOUNTS
    return _code(
        "fec_get_committee_money",
        f"Money of PACs or party committees, {two_years(period)}",
        url,
        COMMITTEES_PY.format(
            url=url,
            texts=_python_columns(texts),
            amounts=_python_columns(amounts),
            keep=python,
        )
        + TOP_PY.format(top=top),
        COMMITTEES_R.format(
            url=url, texts=_r_columns(texts), amounts=_r_columns(amounts), keep=r
        )
        + TOP_R.format(top=top),
        [
            f"The figures cover the two years {two_years(period)} together.",
            candidates.THROUGH,
            candidates.TRANSFERS,
            committees.PASSED_ON,
        ],
    )
