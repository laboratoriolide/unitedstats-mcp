"""The tables, places and periods a caller can ask for. Tools and scripts share this.

An unknown table is refused here, because each refusal by BEA counts against the key.
"""

import re
from datetime import UTC, datetime
from math import ceil
from typing import Literal, NamedTuple

from unitedstats.bea.national_tables import NATIONAL_TABLES
from unitedstats.census.constants import STATE_FIPS
from unitedstats.core.errors import InvalidInput
from unitedstats.core.search import Index
from unitedstats.irs.constants import POSTAL

Frequency = Literal["A", "Q", "M"]
Covers = Literal["nation", "states"]
PER_YEAR = {"A": 1, "Q": 4, "M": 12}
# Most questions are about these. BEA asks not to fetch every year without need.
RECENT_YEARS = 10

NATIONAL_NUMBER = re.compile(r"(?:TABLE )?(\d)\.(\d{1,2})(?:\.(\d{1,2}))?([A-Z]?)")

# The state tables in appendix N of BEA's API guide of April 2026, with real income and
# the price deflators, which BEA's release of December 2026 names. After the bar, words
# only for search.
STATE_SEARCH = {
    "SASUMMARY": "State annual summary: personal income, GDP, consumer "
    "spending, price indexes and employment | overview profile economy",
    "SARPP": "Regional price parities by state | cost of living price level "
    "expensive cheap rent housing",
    "SARPI": "Real personal income and real consumer spending (PCE) by state | "
    "adjusted for prices inflation purchasing power",
    "SAIRPD": "Implicit regional price deflators by state | inflation",
    "SAINC1": "Personal income summary by state, annual: personal income, "
    "population, per capita personal income | rich poor",
    "SAINC4": "Personal income and employment by major component | wages jobs",
    "SAINC5N": "Personal income by major component and earnings by industry",
    "SAINC6N": "Compensation of employees by industry | wages benefits",
    "SAINC7N": "Wages and salaries by industry | pay",
    "SAINC30": "Economic profile | average wages transfers",
    "SAINC35": "Personal current transfer receipts | social security medicare "
    "medicaid snap benefits",
    "SAINC40": "Property income | dividends interest rent",
    "SAINC50": "Personal current taxes",
    "SAINC51": "Disposable personal income summary | after tax",
    "SAINC91": "Gross flow of earnings | commuters",
    "SAGDP1": "GDP summary by state, annual",
    "SAGDP2": "GDP by state and industry, current dollars, annual | economy size",
    "SAGDP3": "Taxes on production and imports less subsidies by state",
    "SAGDP4": "Compensation of employees by state (a part of GDP)",
    "SAGDP5": "Subsidies by state",
    "SAGDP6": "Taxes on production and imports by state",
    "SAGDP7": "Gross operating surplus by state",
    "SAGDP8": "Quantity indexes for real GDP by state, annual",
    "SAGDP9": "Real GDP by state and industry, annual",
    "SAGDP11": "Contributions to percent change in real GDP by state, annual | "
    "growth economic",
    "SAPCE1": "Consumer spending (PCE) by state and major type of product",
    "SAPCE2": "Consumer spending (PCE) per person by state and major type of "
    "product | per capita",
    "SAPCE3": "Consumer spending (PCE) by state and type of product",
    "SAPCE4": "Consumer spending (PCE) by state and function",
    "SQGDP1": "GDP summary by state, quarterly",
    "SQGDP2": "GDP by state and industry, current dollars, quarterly",
    "SQGDP8": "Quantity indexes for real GDP by state, quarterly",
    "SQGDP9": "Real GDP by state and industry, quarterly",
    "SQGDP11": "Contributions to percent change in real GDP by state, quarterly "
    "| growth economic",
    "SQINC1": "Personal income summary by state, quarterly: personal income, "
    "population, per capita personal income",
    "SQINC4": "Personal income by major component, quarterly",
    "SQINC5N": "Personal income by major component and earnings by industry, quarterly",
    "SQINC6N": "Compensation of employees by industry, quarterly",
    "SQINC7N": "Wages and salaries by industry, quarterly",
    "SQINC35": "Personal current transfer receipts, quarterly",
}
STATE_TABLES = {t: text.partition(" | ")[0] for t, text in STATE_SEARCH.items()}
# Everyday words for the national tables that most questions need.
EVERYDAY = {
    "T10101": "real gdp growth rate economic growth economy",
    "T10105": "nominal gdp size of the economy current dollars trillion",
    "T10106": "real gdp level economy",
    "T20100": "personal saving savings rate disposable income after tax",
    "T20307": "pce inflation core prices",
    "T30100": "government spending revenue deficit",
    "T20600": "monthly personal saving savings rate disposable income",
    "T20804": "pce inflation core price index fed monthly",
    "T70100": "gdp per capita per person income per capita",
}

NATION = "United States"
STATES = [name for name in STATE_FIPS if name != "Puerto Rico"]
# BEA's own regions, which are not the Census Bureau's.
REGIONS = [
    "New England",
    "Mideast",
    "Great Lakes",
    "Plains",
    "Southeast",
    "Southwest",
    "Rocky Mountain",
    "Far West",
]
AREAS = {name.lower(): name for name in (NATION, *STATES, *REGIONS)} | {
    code.lower(): name for name, code in POSTAL.items() if name in STATES
}
AREAS |= {"us": NATION, "usa": NATION}


def _with_letters(title: str) -> str:
    title = re.sub("(?i)gross domestic product", "gross domestic product GDP", title)
    return re.sub("(?i)gross domestic income", "gross domestic income GDI", title)


SEARCHED: list[tuple[str, str, Covers, str]] = [
    *(
        (t, title, "nation", EVERYDAY.get(t, ""))
        for t, title in NATIONAL_TABLES.items()
    ),
    *((t, STATE_TABLES[t], "states", "state") for t in STATE_TABLES),
]
_INDEX = Index(
    [
        f"{table} {_with_letters(STATE_SEARCH.get(table, title))} {more}"
        for table, title, _, more in SEARCHED
    ]
)


def search(query: str, limit: int) -> list[tuple[str, str, Covers]]:
    """(table, title, what it covers), the best first."""
    return [SEARCHED[i][:3] for i in _INDEX.best(query, limit)]


def national(table: str) -> str:
    """BEA's ID for a table: '1.1.1' and 'T10101' are the same one."""
    text = table.strip().upper().rstrip(".")
    if match := NATIONAL_NUMBER.fullmatch(text):
        section, group, item, letter = match.groups()
        text = f"T{section}{int(group):02d}{int(item or 0):02d}{letter}"
    if text not in NATIONAL_TABLES:
        raise InvalidInput(
            f"Not a national table: {table[:40]!r}. Give an ID such as T10101 or a "
            "number such as 1.1.1. bea_search_tables finds them."
        )
    return text


def dataset(table: str) -> str:
    """BEA keeps its underlying detail apart."""
    return "NIUnderlyingDetail" if table.startswith("U") else "NIPA"


def state(table: str) -> str:
    text = table.strip().upper()
    if text not in STATE_TABLES:
        raise InvalidInput(
            f"Not a state table: {table[:40]!r}. Give an ID such as SAINC1 or SARPP. "
            "bea_search_tables finds them."
        )
    return text


def areas(names: list[str] | None) -> list[str] | None:
    """Full names, from names or postal codes. None means every state."""
    if not names:
        return None
    if unknown := [n[:40] for n in names if n.strip().lower() not in AREAS]:
        raise InvalidInput(
            f"Not in BEA's state tables: {', '.join(unknown[:5])}. Use names or postal "
            "codes, such as Iowa or IA, US for the country, or a BEA region such as Far "
            "West. Puerto Rico and the other territories are not in them."
        )
    return list(dict.fromkeys(AREAS[n.strip().lower()] for n in names))


class Window(NamedTuple):
    """The periods to keep: a range of years, or else the newest `last_n`."""

    last_n: int
    start_year: int | None
    end_year: int | None

    @property
    def dated(self) -> bool:
        return self.start_year is not None or self.end_year is not None

    def keep(self, periods: set[str]) -> list[str]:
        """Newest first."""
        newest_first = sorted(periods, reverse=True)
        if not self.dated:
            return newest_first[: self.last_n]
        first, last = self.start_year or 0, self.end_year or 9999
        return [p for p in newest_first if first <= int(p[:4]) <= last]

    def recent(self, per_year: int) -> bool:
        """Whether the last RECENT_YEARS hold it, with the period before for changes."""
        if self.dated:
            this_year = datetime.now(UTC).year
            return (self.start_year or 0) > this_year - RECENT_YEARS + 1
        # The current year may have no figures yet.
        return ceil(self.last_n / per_year) + 2 <= RECENT_YEARS


def window(last_n: int, start_year: int | None, end_year: int | None) -> Window:
    if last_n < 1:
        raise InvalidInput("last_n must be 1 or more.")
    if start_year and end_year and start_year > end_year:
        raise InvalidInput("start_year is after end_year.")
    return Window(last_n, start_year, end_year)
