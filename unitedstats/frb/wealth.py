"""Who holds the wealth of households: the Board's Distributional Financial Accounts.

One zip holds a CSV file for each way of grouping households. Its own file of
definitions gives the names of the wealth groups and says what each component holds.
"""

import asyncio
import csv
import zipfile
from datetime import UTC, datetime, time
from io import BytesIO, TextIOWrapper
from typing import Literal, NamedTuple, cast, get_args

from unitedstats.answer_check.reading import pick, split_id
from unitedstats.archive.model import Reading
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_file
from unitedstats.core.models import Provenance
from unitedstats.frb import constants
from unitedstats.frb.schemas import WealthGroup, WealthPoint, WealthResult

URL = "https://www.federalreserve.gov/releases/z1/dataviz/download/zips/dfa.zip"
PAGE = "https://www.federalreserve.gov/releases/z1/dataviz/dfa/index.html"
TITLE = "Distributional Financial Accounts"
# It comes out some days after the Z.1 release, at noon Eastern time.
RELEASE_TIME = time(12)
FIRST_YEAR = 1989

By = Literal["wealth", "income", "age", "generation", "education", "race"]
Component = Literal[
    "net_worth",
    "assets",
    "real_estate",
    "consumer_durables",
    "stocks_and_mutual_funds",
    "defined_benefit_pensions",
    "defined_contribution_pensions",
    "unincorporated_businesses",
    "other_assets",
    "liabilities",
    "home_mortgages",
    "consumer_credit",
    "other_liabilities",
]
# The column of each component, in the order above.
COLUMNS: dict[Component, str] = dict(
    zip(
        get_args(Component),
        (
            "Net worth",
            "Assets",
            "Real estate",
            "Consumer durables",
            "Corporate equities and mutual fund shares",
            "DB pension entitlements",
            "DC pension entitlements",
            "Unincorporated businesses",
            "Other assets",
            "Liabilities",
            "Home mortgages",
            "Consumer credit",
            "Other liabilities",
        ),
        strict=True,
    )
)
# How the file writes each group. A group that is not here keeps the file's word.
LABELS = {
    "TopPt1": "Top 0.1%",
    "RemainingTop1": "Next 0.9%",
    "Next9": "Next 9%",
    "Next40": "Next 40%",
    "Bottom50": "Bottom 50%",
    "pct99to100": "Top 1%",
    "pct80to99": "80th to 99th percentile",
    "pct60to80": "60th to 80th percentile",
    "pct40to60": "40th to 60th percentile",
    "pct20to40": "20th to 40th percentile",
    "pct00to20": "Bottom 20%",
    "age70plus": "70 and over",
    "age55to69": "55 to 69",
    "age40to54": "40 to 54",
    "ageunder40": "Under 40",
    "Silent": "Silent and earlier (born before 1946)",
    "BabyBoom": "Baby Boomer (born 1946-1964)",
    "GenX": "Gen X (born 1965-1980)",
    "Millennial": "Millennial (born 1981 or later)",
    "College": "College degree",
    "SomeCollege": "Some college",
    "HS": "High school",
    "NoHS": "No high school diploma",
}
EVERYONE = "All households"
# Groups people ask about that the file leaves to add up.
COMBINED: dict[str, tuple[str, ...]] = {
    "Top 1%": ("Top 0.1%", "Next 0.9%"),
    "Top 10%": ("Top 0.1%", "Next 0.9%", "Next 9%"),
}
LEVEL_UNITS = "Millions of dollars"
SHARE_UNITS = "Percent"

# The page above and federalreserve.gov/econres/notes/feds-notes/
# updating-the-distributional-financial-accounts-20201109.html, read 2026-12-25.
WARNINGS = [
    (
        "These are estimates. The Board splits the household totals of the Financial "
        "Accounts (Z.1) with the Survey of Consumer Finances, which is taken every "
        "three years. Quarters between two surveys are interpolated and those after "
        "the last one are projected. No margin of error is published, and each new "
        "survey revises past quarters: give the date of the release."
    ),
    (
        "Levels are at the end of the quarter, in the dollars of that time, with no "
        "adjustment for inflation. Shares can be compared over time."
    ),
    (
        "A level divided by the households of a group is an average, which a few very "
        "rich households raise. It is not what a typical household has."
    ),
]
# The release of 2026-12-18 and FRED's copy of the one of September, read 2026-12-26.
REVISED = (
    "The release of December 18, 2026 took in the 2025 survey and lowered past shares of "
    "the top: the top 1% had 32.5 percent of wealth in 2026-Q2 in the release of "
    "September, and 29.1 now. Never compare these figures with those of older reports or "
    "news, because that would show a fall that did not happen."
)
STOCKS = (
    "Stocks and mutual funds leave out those held in 401(k) and similar pensions. They "
    "include shares of private corporations and, for now, shares of hedge funds and "
    "private debt funds. So this is not a share of the stock market."
)
RANKED = (
    "Households are ranked again each quarter, so a group is not the same households "
    "over time."
)
RACE = (
    "Race is that of the person who answered the survey. White and Black leave out "
    "Hispanic people, and Other includes people of more than one race."
)


class Table(NamedTuple):
    """One way of grouping households: figures by group and then by quarter."""

    levels: dict[str, dict[str, dict[str, int]]]
    shares: dict[str, dict[str, dict[str, float]]]
    households: dict[str, dict[str, int]]
    # The least wealth of a household in the group, only in quarters with a survey.
    minimums: dict[str, dict[str, int]]


class Loaded(NamedTuple):
    tables: dict[By, Table]
    retrieved_at: datetime
    last_modified: datetime | None


def _table(archive: zipfile.ZipFile, by: By) -> Table:
    table = Table({}, {}, {}, {})
    word = "networth" if by == "wealth" else by

    def rows(kind: str) -> list[tuple[str, str, dict[str, str]]]:
        with archive.open(f"dfa-{word}-{kind}.csv") as file:
            found = csv.DictReader(TextIOWrapper(file, encoding="utf-8-sig"))
            return [
                (
                    LABELS.get(row["Category"], row["Category"]),
                    row["Date"].replace(":", "-"),
                    row,
                )
                for row in found
            ]

    for group, period, row in rows("levels"):
        figures = {column: int(row[column]) for column in COLUMNS.values()}
        table.levels.setdefault(group, {})[period] = figures
    for group, period, row in rows("shares"):
        shares = {column: float(row[column]) for column in COLUMNS.values()}
        table.shares.setdefault(group, {})[period] = shares
    for group, period, row in rows("levels-detail"):
        table.households.setdefault(group, {})[period] = int(row["Household count"])
        minimum = row.get("Minimum Wealth Cutoff", "")
        if minimum not in ("", "NA"):
            table.minimums.setdefault(group, {})[period] = int(minimum)
    return table


def _combine(table: Table, group: str, parts: tuple[str, ...]) -> None:
    """Add a group made of others. Its shares come from the levels, as the Board's do."""
    first = table.levels[parts[0]]
    levels = {
        period: {
            column: sum(table.levels[part][period][column] for part in parts)
            for column in COLUMNS.values()
        }
        for period in first
    }
    table.levels[group] = levels
    totals = table.levels.get(EVERYONE, levels)
    table.shares[group] = {
        period: {
            column: round(100 * level / totals[period][column], 1)
            for column, level in figures.items()
        }
        for period, figures in levels.items()
    }
    table.households[group] = {
        period: sum(table.households[part][period] for part in parts)
        for period in first
    }
    # The poorest household of the group is in its last part.
    if parts[-1] in table.minimums and group != EVERYONE:
        table.minimums[group] = table.minimums[parts[-1]]


def parse(content: bytes, only: By | None = None) -> dict[By, Table]:
    """Every way of grouping households, or just the one named `only`."""
    tables: dict[By, Table] = {}
    ways: tuple[By, ...] = get_args(By)
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            for by in ways:
                if only not in (None, by):
                    continue
                table = _table(archive, by)
                _combine(table, EVERYONE, tuple(table.levels))
                if by == "wealth":
                    for group, parts in COMBINED.items():
                        _combine(table, group, parts)
                tables[by] = table
    except (zipfile.BadZipFile, LookupError, ValueError, ZeroDivisionError) as e:
        raise UpstreamError(
            f"The Federal Reserve Board's wealth file has an unexpected layout: {e!r}"
        ) from e
    return tables


async def load() -> tuple[Loaded, bool]:
    async def read() -> Loaded:
        download = await get_file(URL)
        tables = await asyncio.to_thread(parse, download.content)
        return Loaded(tables, download.retrieved_at, download.last_modified)

    return await cache.load(URL, read, cache.until_release(RELEASE_TIME))


def provenance(loaded: Loaded, cached: bool) -> Provenance:
    return Provenance(
        source="federal-reserve-board-dfa",
        url=URL,
        queried_at=loaded.retrieved_at,
        cached=cached,
        licence=constants.LICENCE,
    )


def resolve_years(
    start_year: int | None, end_year: int | None, latest: int | None
) -> tuple[int, int]:
    end = end_year or datetime.now(UTC).year
    if latest is not None and latest < 1:
        raise InvalidInput("latest is how many quarters to return, so at least 1.")
    start = start_year or (FIRST_YEAR if latest else end - constants.DEFAULT_YEARS + 1)
    if start > end:
        raise InvalidInput("start_year is after end_year.")
    return start, end


def warnings_for(by: By, component: Component) -> list[str]:
    more = {"wealth": [RANKED], "income": [RANKED], "race": [RACE]}
    stocks = [STOCKS] if component == "stocks_and_mutual_funds" else []
    return [*WARNINGS, REVISED, *stocks, *more.get(by, [])]


async def get_distribution(
    by: By = "wealth",
    component: Component = "net_worth",
    start_year: int | None = None,
    end_year: int | None = None,
    latest: int | None = None,
) -> WealthResult:
    start, end = resolve_years(start_year, end_year, latest)
    loaded, cached = await load()
    table = loaded.tables[by]
    every = sorted(table.levels[EVERYONE], reverse=True)
    periods = [p for p in every if start <= int(p[:4]) <= end][:latest]
    if not periods:
        raise NotFound(
            f"There are no figures from {start} to {end}. They run from {every[-1]} "
            f"to {every[0]}."
        )
    column = COLUMNS[component]
    groups = []
    for group, levels in table.levels.items():
        minimums = table.minimums.get(group, {})
        survey = max((p for p in minimums if p <= periods[0]), default=None)
        groups.append(
            WealthGroup(
                group=group,
                combined=group == EVERYONE or (by == "wealth" and group in COMBINED),
                households=table.households[group][periods[0]],
                minimum_wealth=minimums[survey] if survey else None,
                minimum_wealth_period=survey,
                observations=[
                    WealthPoint(
                        period=period,
                        level=levels[period][column],
                        share=table.shares[group][period][column],
                    )
                    for period in periods
                ],
            )
        )
    dated = f"file of {loaded.last_modified:%Y-%m-%d}, " if loaded.last_modified else ""
    return WealthResult(
        by=by,
        component=column,
        level_units=LEVEL_UNITS,
        share_units=f"Percent of the {column.lower()} of all households",
        groups=groups,
        warnings=warnings_for(by, component),
        citation=(
            f"{constants.AGENCY}, {TITLE}, {column.lower()} by {by}, {dated}{PAGE}, "
            f"retrieved {loaded.retrieved_at:%Y-%m-%d}."
        ),
        provenance=provenance(loaded, cached),
    )


FORM = "'wealth/net_worth/share/Top 1%' (or level)"


def split_series(series_id: str) -> tuple[By, Component, str, str]:
    """How the figures are grouped, the component, level or share, and the group."""
    by, component, kind, group = split_id(series_id, 4, FORM)
    ways: tuple[By, ...] = get_args(By)
    components: tuple[Component, ...] = get_args(Component)
    return (
        cast(By, pick(by, ways, "way of grouping households")),
        cast(Component, pick(component, components, "component of wealth")),
        pick(kind, ("level", "share"), "kind of figure"),
        group,
    )


def read_table(table: Table, series_id: str) -> Reading:
    """One group's figures, for check_answer and the dated copies."""
    _, component, kind, group = split_series(series_id)
    # "Gen X" is enough for "Gen X (born 1965-1980)".
    names = {label.split(" (")[0]: label for label in table.levels}
    short = pick(group.split(" (")[0], names, "group")
    column = COLUMNS[component]
    figures: dict[str, float | None]
    if kind == "share":
        shares = table.shares[names[short]]
        figures = {period: row[column] for period, row in shares.items()}
    else:
        levels = table.levels[names[short]]
        figures = {period: row[column] for period, row in levels.items()}
    return Reading(
        title=f"{column}, {kind}, {names[short]}",
        units=SHARE_UNITS if kind == "share" else LEVEL_UNITS,
        values=figures,
    )
