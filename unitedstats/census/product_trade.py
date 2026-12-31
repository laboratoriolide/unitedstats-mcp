"""U.S. trade in goods by product with one country, and the duties on its imports.

Census publishes one zip for each month, for imports and for exports. Its largest file
has a line for each product, country and customs district, with the figures of the month
and of the year so far. One country is under a hundredth of the lines, so only those are
kept, and the files are read one at a time.
"""

import io
import re
import zipfile
from calendar import month_name
from collections import defaultdict
from collections.abc import Iterator
from typing import NamedTuple

from unitedstats.census import constants, files, trade
from unitedstats.census.schemas import Flow, ProductTrade, ProductTradeResult
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.core.http import get_page
from unitedstats.core.shared import large_file

DIGITS = (2, 4, 6, 10)
MAX_PRODUCTS = 100
FIRST_YEAR = 2010
ALL_PRODUCTS = "all"
UNITS = "U.S. dollars, nominal, not seasonally adjusted"
IMPORT_BASIS = (
    "Imports for consumption at customs value, without freight, insurance or duties. "
    "census_get_trade gives general imports, which also count goods that enter bonded "
    "warehouses, so the two totals differ a little."
)
EXPORT_BASIS = (
    "Exports of domestic and foreign goods, valued at the U.S. port. They include "
    "foreign goods that the United States sells on."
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
    "publishes at https://hts.usitc.gov/, and it says nothing of rates in force today."
)


class Layout(NamedTuple):
    """Where a file has each thing, as the slices of its lines."""

    page: str
    folder: str
    prefix: str
    detail: str
    product: slice
    country: slice
    period: slice
    # For the year so far: the value, then for imports the dutiable value and the duty.
    amounts: tuple[slice, ...]
    length: int


LAYOUTS: dict[Flow, Layout] = {
    "imports": Layout(
        "IMPORT_PRODUCTS_PAGE",
        "im_m",
        "IMDB",
        "IMP_DETL.TXT",
        slice(0, 10),
        slice(10, 14),
        slice(22, 28),
        (slice(403, 418), slice(418, 433), slice(433, 448)),
        688,
    ),
    "exports": Layout(
        "EXPORT_PRODUCTS_PAGE",
        "ex_m",
        "EXDB",
        "EXP_DETL.TXT",
        slice(1, 11),
        slice(11, 15),
        slice(17, 23),
        (slice(218, 233),),
        323,
    ),
}


class Month(NamedTuple):
    year: int
    month: int


class Products(NamedTuple):
    """One country's trade by product, for a year up to a month."""

    # Ten digits -> the amounts of the layout.
    amounts: dict[str, tuple[int, ...]]
    names: dict[str, str]


def file_url(flow: Flow, at: Month) -> str:
    layout = LAYOUTS[flow]
    return (
        f"{constants.PRODUCT_FILES}/{at.year}/Merch/{layout.folder}/"
        f"{layout.prefix}{at.year % 100:02d}{at.month:02d}.ZIP"
    )


async def published(flow: Flow) -> list[Month]:
    """The months with a file, oldest first, from the page that lists them."""
    layout = LAYOUTS[flow]
    page: str = getattr(constants, layout.page)

    async def read() -> list[Month]:
        text = (await get_page(page)).content.decode("utf-8", "replace")
        found = re.findall(rf"{layout.prefix}(\d\d)(\d\d)\.ZIP", text, re.IGNORECASE)
        months = {Month(2000 + int(y), int(m)) for y, m in found if 1 <= int(m) <= 12}
        if not months:
            raise UpstreamError(f"{page} no longer lists the files by product.")
        return sorted(months)

    months, _ = await cache.load(
        f"{page}#months", read, cache.until_release(constants.TRADE_RELEASE)
    )
    return months


def _lines(archive: zipfile.ZipFile, name: str) -> Iterator[bytes]:
    member = next(
        (n for n in archive.namelist() if n.upper().rpartition("/")[2] == name), None
    )
    if member is None:
        raise ValueError(f"it has no {name}")
    with archive.open(member) as file:
        yield from file


def _names(archive: zipfile.ZipFile, products: set[str]) -> dict[str, str]:
    """What each code is called, for these products and the groups they are in."""
    wanted = {code[:n] for code in products for n in DIGITS}
    found = {}
    for name, digits in (("HSDESC.TXT", 6), ("CONCORD.TXT", 10)):
        for line in _lines(archive, name):
            code = line[:digits].decode("latin-1").strip()
            if code in wanted:
                text = line[digits : digits + 150].decode("latin-1")
                found[code] = " ".join(text.split())
    return found


def parse(content: bytes, flow: Flow, country: str, at: Month) -> Products:
    layout = LAYOUTS[flow]
    code, period = country.encode(), f"{at.year}{at.month:02d}".encode()
    sums: defaultdict[str, list[int]] = defaultdict(lambda: [0] * len(layout.amounts))
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for line in _lines(archive, layout.detail):
            if line[layout.country] != code:
                continue
            if len(line.rstrip(b"\r\n")) != layout.length:
                raise ValueError(f"a line of {layout.detail} has another length")
            if line[layout.period] != period:
                raise ValueError(f"{layout.detail} is of another month")
            row = sums[line[layout.product].decode("ascii")]
            for i, where in enumerate(layout.amounts):
                row[i] += int(line[where])
        amounts = {product: tuple(row) for product, row in sums.items()}
        return Products(amounts, _names(archive, set(amounts)))


async def _load(flow: Flow, country: str, at: Month) -> files.Loaded[Products]:
    url = file_url(flow, at)

    async def read() -> files.Loaded[Products]:
        # The file itself is not kept: it is far larger than what is read from it.
        async with large_file():
            return await files.read(url, lambda c: parse(c, flow, country, at))

    loaded, cached = await cache.load(f"{url}#{country}", read, constants.CACHE_SECONDS)
    return loaded._replace(cached=cached)


async def find_country(partner: str) -> tuple[str, str, list[str]]:
    """The code and name of one country, as census_get_trade finds them."""
    warnings: list[str] = []
    data = (await trade.load_file()).value
    code = trade.find_code(partner, data, warnings)
    years = data.rows[code]
    if code < "1000":
        raise InvalidInput(
            f"{partner!r} is a group of countries. Name one country, such as 'Ecuador'."
        )
    return code, years[max(years)].name, warnings


def _product(code: str, name: str, row: tuple[int, ...], whole: int) -> ProductTrade:
    value, *duties = row
    dutiable, duty = duties or (None, None)
    return ProductTrade(
        code=code,
        name=name,
        value=value,
        share_of_value=round(100 * value / whole, 2) if whole else 0,
        dutiable_value=dutiable,
        calculated_duty=duty,
        average_duty_rate=round(100 * duty / value, 2)
        if duty is not None and value
        else None,
    )


def grouped(found: Products, digits: int) -> dict[str, tuple[int, ...]]:
    sums: dict[str, tuple[int, ...]] = {}
    for code, row in found.amounts.items():
        group = code[:digits]
        before = sums.get(group, (0,) * len(row))
        sums[group] = tuple(a + b for a, b in zip(before, row, strict=True))
    return sums


async def _month(flow: Flow, year: int | None) -> Month:
    months = await published(flow)
    if year is None:
        return months[-1]
    of_year = [m for m in months if m.year == year]
    if not of_year:
        raise NotFound(
            f"Census lists no file of {flow} by product for {year}. It has "
            f"{months[0].year} to {months[-1].year}."
        )
    return of_year[-1]


def check_size(digits: int, top: int) -> None:
    if digits not in DIGITS:
        raise InvalidInput("digits is 2, 4, 6 or 10.")
    if not 1 <= top <= MAX_PRODUCTS:
        raise InvalidInput(f"top is 1 to {MAX_PRODUCTS}.")


def read_codes(products: list[str] | None) -> list[str]:
    codes = list(dict.fromkeys(re.sub(r"[.\s]", "", code) for code in products or []))
    for code in codes:
        if not re.fullmatch("[0-9]+", code) or len(code) not in DIGITS:
            raise InvalidInput(
                f"{code!r} is not a Harmonized System code of 2, 4, 6 or 10 digits, "
                "such as 0306 for shrimp and other crustaceans."
            )
    return codes


async def get_products(
    partner: str,
    flow: Flow,
    year: int | None,
    digits: int,
    products: list[str] | None,
    top: int,
) -> ProductTradeResult:
    check_size(digits, top)
    wanted = read_codes(products)
    code, name, warnings = await find_country(partner)
    at = await _month(flow, year)
    loaded = await _load(flow, code, at)
    found = loaded.value
    if not found.amounts:
        raise NotFound(f"Census lists no {flow} for {name} in {at.year}.")

    [total] = grouped(found, 0).values()
    whole = total[0]
    if wanted:
        rows = {}
        for product in wanted:
            row = grouped(found, len(product)).get(product)
            if row is None:
                warnings.append(f"There are no {flow} under {product} in {at.year}.")
            else:
                rows[product] = row
        if not rows:
            raise NotFound(" ".join(warnings))
    else:
        rows = grouped(found, digits)
    ranked = sorted(rows, key=lambda c: (-rows[c][0], c))
    months = f"January to {month_name[at.month]}" if at.month < 12 else None
    if months:
        warnings.append(
            f"{at.year} covers {months} only. Do not compare it with a full year."
        )
    warnings += [IMPORT_BASIS, DUTY, AVERAGE] if flow == "imports" else [EXPORT_BASIS]
    page: str = getattr(constants, LAYOUTS[flow].page)
    return ProductTradeResult(
        partner=name,
        partner_code=code,
        flow=flow,
        period=str(at.year),
        months=months,
        units=UNITS,
        total=_product(ALL_PRODUCTS, "All products", total, whole),
        products=[
            _product(c, found.names.get(c, f"HS {c}"), rows[c], whole)
            for c in ranked[: None if wanted else top]
        ],
        total_products=len(rows),
        warnings=warnings,
        citation=(
            f"U.S. Census Bureau, Merchandise Trade {flow.capitalize()}, {name}, "
            f"{months + ' ' if months else ''}{at.year}, {page}, retrieved "
            f"{loaded.retrieved_at:%Y-%m-%d}."
        ),
        provenance=loaded.provenance(
            "census-merchandise-trade", "Goods only. UnitedStats adds up the products."
        ),
    )
