"""U.S. trade in goods with one country by product: a spreadsheet for each flow."""

from io import BytesIO
from typing import NamedTuple

from openpyxl import load_workbook

from unitedstats.census import constants, files, trade
from unitedstats.census.schemas import Flow, ProductTrade, ProductTradeResult
from unitedstats.core import cache
from unitedstats.core.errors import InvalidInput, NotFound

MAX_PRODUCTS = 100
ALL_PRODUCTS = "all"
UNITS = "U.S. dollars, nominal, goods on a Census basis, not seasonally adjusted"
CATEGORIES = (
    "Products are Census's end-use categories, such as 'Fish and shellfish', not tariff "
    "codes."
)


class ProductFile(NamedTuple):
    years: list[int]
    names: dict[str, str]  # category -> what it is
    # Country code -> category -> a value for each year.
    rows: dict[str, dict[str, tuple[int, ...]]]


def file_url(flow: Flow) -> str:
    return f"{constants.END_USE_FILES}/{flow}/enduse_{flow}.xlsx"


def parse(content: bytes) -> ProductFile:
    table = load_workbook(BytesIO(content), read_only=True).worksheets[0]
    lines = table.iter_rows(values_only=True)
    heading = [str(name) for name in next(lines)]
    # "value_25" is 2025.
    at = {
        2000 + int(name.removeprefix("value_")): i
        for i, name in enumerate(heading)
        if name.startswith("value_")
    }
    if not at:
        raise ValueError("it has no column of values")
    country, category = heading.index("CTY_CODE"), heading.index("END_USE")
    said = heading.index("COMM_DESC")
    names: dict[str, str] = {}
    rows: dict[str, dict[str, tuple[int, ...]]] = {}
    for line in lines:
        if line[country] is None:
            continue
        code = str(line[category])
        names[code] = " ".join(str(line[said]).split())
        rows.setdefault(str(line[country]), {})[code] = tuple(
            int(str(line[i] or 0)) for i in at.values()
        )
    return ProductFile(list(at), names, rows)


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


def check_top(top: int) -> None:
    if not 1 <= top <= MAX_PRODUCTS:
        raise InvalidInput(f"top is 1 to {MAX_PRODUCTS}.")


async def get_products(
    partner: str, flow: Flow, year: int | None, products: list[str] | None, top: int
) -> ProductTradeResult:
    check_top(top)
    code, name, warnings = await find_country(partner)
    url = file_url(flow)
    loaded = await files.load(
        url, parse, keep_seconds=cache.until_release(constants.TRADE_RELEASE)
    )
    data = loaded.value
    chosen = year or max(data.years)
    if chosen not in data.years:
        raise NotFound(
            f"Census's {flow} by product cover {min(data.years)} to {max(data.years)}, "
            f"not {chosen}. census_get_trade has the total of other years."
        )
    at = data.years.index(chosen)
    values = {c: row[at] for c, row in data.rows.get(code, {}).items() if row[at]}
    whole = sum(values.values())
    if not whole:
        raise NotFound(f"Census lists no {flow} for {name} in {chosen}.")

    def product(category: str) -> ProductTrade:
        value = values.get(category, 0)
        return ProductTrade(
            code=category,
            name=data.names[category],
            value=value,
            share_of_value=round(100 * value / whole, 2),
        )

    wanted = list(dict.fromkeys(c.strip() for c in products or []))
    if unknown := [c for c in wanted if c not in data.names]:
        raise InvalidInput(
            f"There is no end-use category {unknown[0]!r} in {flow}. Leave `products` "
            "out to see those of the country, with their codes."
        )
    ranked = sorted(wanted or values, key=lambda c: (-values.get(c, 0), c))
    return ProductTradeResult(
        partner=name,
        partner_code=code,
        flow=flow,
        period=str(chosen),
        units=UNITS,
        total=ProductTrade(
            code=ALL_PRODUCTS, name="All products", value=whole, share_of_value=100
        ),
        products=[product(c) for c in (ranked if wanted else ranked[:top])],
        total_products=len(values),
        warnings=[*warnings, CATEGORIES],
        citation=(
            f"U.S. Census Bureau, U.S. {flow.capitalize()} by End-Use Category, {name}, "
            f"{chosen}, {url}, retrieved {loaded.retrieved_at:%Y-%m-%d}."
        ),
        provenance=loaded.provenance(
            "census-trade-by-end-use",
            "Goods only, by full year. Census adds the newest in its yearly revision.",
        ),
    )
