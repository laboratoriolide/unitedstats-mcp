"""The duties calculated on what the United States imports from each country.

Census puts them in the zip of each month's imports, in a small file with a line for
each country. It has the figures of the month and of the year so far.
"""

import asyncio
from calendar import month_name
from typing import NamedTuple

from unitedstats.census import constants, trade
from unitedstats.census.files import Loaded
from unitedstats.census.schemas import DutiesResult, DutyObservation, PartnerDuties
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_zip_member

WORLD = "world"
ALL_COUNTRIES = "All countries"
MAX_PARTNERS = 60
FIRST_YEAR = 2010
# The file of a month comes with the totals by country, or a little later.
MONTHS_BACK = 3
# Census's site can take minutes with one of these, and revises them once a year.
KEEP_SECONDS = 24 * 60 * 60
UNITS = "U.S. dollars, nominal, not seasonally adjusted. Rates and shares in percent"
BASIS = (
    "The imports are imports for consumption at customs value, without freight, "
    "insurance or duties. census_get_trade gives general imports, which also count "
    "goods that enter bonded warehouses, so the two differ."
)
DUTY = (
    "Calculated duty is Census's estimate from the rates that importers declared, with "
    "the additional duties of chapter 99 where Census accepted them. It leaves out "
    "antidumping and countervailing duties. Census says that it is not necessarily what "
    "was paid, so do not call it duty collected."
)
AVERAGE = (
    "The average duty rate is that duty divided by the value of all the imports. It is "
    "not the legal rate of a product, which the U.S. International Trade Commission "
    "publishes at https://hts.usitc.gov/, nor the rate in force today."
)
RECORD = 580
# The first of the 15 digits of each amount, counted from 0: imports for consumption,
# the dutiable part and the duty.
OF_THE_MONTH = (55, 70, 85)
OF_THE_YEAR = (325, 340, 355)
DIGITS = 15


class Month(NamedTuple):
    year: int
    month: int


class Amounts(NamedTuple):
    imports: int
    dutiable: int
    duty: int


class Duties(NamedTuple):
    month: Amounts
    year: Amounts


def _amounts(line: str, starts: tuple[int, ...]) -> Amounts:
    return Amounts(*(int(line[start : start + DIGITS]) for start in starts))


def _sum(rows: list[Amounts]) -> Amounts:
    return Amounts(*(sum(column) for column in zip(*rows, strict=True)))


def parse(content: bytes, at: Month) -> dict[str, Duties]:
    """By the code of the country, and for all of them together."""
    found: dict[str, Duties] = {}
    for line in content.decode("latin-1").splitlines():
        if not line.strip():
            continue
        if len(line) != RECORD:
            raise ValueError(f"a line has {len(line)} characters, not {RECORD}")
        if line[34:40] != f"{at.year}{at.month:02d}":
            raise ValueError("it is of another month")
        code = line[:4]
        if code in found:
            raise ValueError(f"country {code} comes twice")
        found[code] = Duties(_amounts(line, OF_THE_MONTH), _amounts(line, OF_THE_YEAR))
    if not found:
        raise ValueError("it is empty")
    rows = list(found.values())
    found[WORLD] = Duties(_sum([r.month for r in rows]), _sum([r.year for r in rows]))
    return found


def file_url(at: Month) -> str:
    return (
        f"{constants.DUTY_FILES}/{at.year}/Merch/im_m/"
        f"IMDB{at.year % 100:02d}{at.month:02d}.ZIP"
    )


async def load(at: Month) -> Loaded[dict[str, Duties]]:
    url = file_url(at)

    async def read() -> Loaded[dict[str, Duties]]:
        file = await get_zip_member(url, constants.DUTY_MEMBER)
        try:
            value = await asyncio.to_thread(parse, file.content, at)
        except ValueError as exc:
            raise UpstreamError(
                f"{constants.DUTY_MEMBER} in {url} is not laid out as expected: {exc}."
            ) from exc
        return Loaded(value, url, file.retrieved_at, file.last_modified)

    loaded, cached = await cache.load(url, read, KEEP_SECONDS)
    return loaded._replace(cached=cached)


def _before(at: Month) -> Month:
    return Month(at.year - 1, 12) if at.month == 1 else Month(at.year, at.month - 1)


async def find_file(year: int | None) -> tuple[Month, Loaded[dict[str, Duties]]]:
    """The file of a whole year, or of the newest month there is."""
    data = (await trade.load_file()).value
    newest = Month(data.latest_year, data.latest_month)
    if year is not None and not FIRST_YEAR <= year <= newest.year:
        raise NotFound(
            f"Census has duties by country from {FIRST_YEAR} to {newest.year}."
        )
    if year is not None and year < newest.year:
        at = Month(year, 12)
        return at, await load(at)
    at = newest
    for _ in range(MONTHS_BACK):
        try:
            return at, await load(at)
        except NotFound:
            at = _before(at)
    raise NotFound("Census has no file with the duties of the last months.")


def _observation(period: str, row: Amounts, months: str | None) -> DutyObservation:
    return DutyObservation(
        period=period,
        months=months,
        imports=row.imports,
        dutiable_value=row.dutiable,
        calculated_duty=row.duty,
        average_duty_rate=round(100 * row.duty / row.imports, 2)
        if row.imports
        else None,
        dutiable_share=round(100 * row.dutiable / row.imports, 2)
        if row.imports
        else None,
    )


def check_partners(partners: list[str]) -> None:
    if not 1 <= len(partners) <= MAX_PARTNERS:
        raise InvalidInput(f"Name 1 to {MAX_PARTNERS} countries, or 'World'.")


async def get_duties(partners: list[str], year: int | None) -> DutiesResult:
    check_partners(partners)
    countries = (await trade.load_file()).value
    warnings: list[str] = []
    chosen: dict[str, str] = {}
    for partner in partners:
        code = trade.find_code(partner, countries, warnings)
        if code in trade.WORLDS:
            chosen[WORLD] = ALL_COUNTRIES
        elif code < "1000":
            raise InvalidInput(
                f"{partner!r} is a group of countries. This file has countries one by "
                "one, and 'World' for all of them."
            )
        else:
            years = countries.rows[code]
            chosen[code] = years[max(years)].name
    at, loaded = await find_file(year)
    newest = Month(countries.latest_year, countries.latest_month)
    if year in (None, newest.year) and at != newest:
        warnings.append(
            f"Census's site gave no file of duties for {month_name[newest.month]} "
            f"{newest.year}, so these end in {month_name[at.month]}. It can have that "
            "file all the same: ask again later for the newest month."
        )
    months = f"January to {month_name[at.month]}" if at.month < 12 else None
    found = []
    for code, name in chosen.items():
        row = loaded.value.get(code)
        if row is None:
            warnings.append(f"Census lists no imports from {name} in {at.year}.")
            continue
        found.append(
            PartnerDuties(
                code=code,
                name=name,
                observations=[
                    _observation(str(at.year), row.year, months),
                    _observation(f"{at.year}-{at.month:02d}", row.month, None),
                ],
                citation=(
                    f"U.S. Census Bureau, Merchandise Trade Imports, {name}, "
                    f"{months + ' ' if months else ''}{at.year}, {loaded.url}, "
                    f"retrieved {loaded.retrieved_at:%Y-%m-%d}."
                ),
            )
        )
    if not found:
        raise NotFound(" ".join(warnings))
    if months:
        warnings.append(
            f"{at.year} covers {months} only. Do not compare it with a full year."
        )
    return DutiesResult(
        units=UNITS,
        partners=found,
        warnings=[*warnings, BASIS, DUTY, AVERAGE],
        provenance=loaded.provenance(
            "census-merchandise-imports",
            f"Read from {constants.DUTY_MEMBER}, inside the zip. By country, with no "
            "detail by product.",
        ),
    )
