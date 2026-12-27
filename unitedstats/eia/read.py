"""Reads EIA's workbooks, and keeps only the figures that the tool offers.

Each reader gives the figures by `Measure.key` and period, and raises an error if the
file is not laid out, or not in the unit, as it was when this was written.
"""

import io
import re
from collections.abc import Collection, Iterator
from datetime import datetime
from typing import Any, NamedTuple

import xlrd
from openpyxl import Workbook, load_workbook

from unitedstats.core.errors import UpstreamError
from unitedstats.eia.constants import CUSTOMERS, FUELS, Frequency

type Figures = dict[str, dict[str, float | None]]

FORMATS: dict[Frequency, str] = {
    "daily": "%Y-%m-%d",
    "weekly": "%Y-%m-%d",
    "monthly": "%Y-%m",
    "annual": "%Y",
}
# Every kind of producer together.
PRODUCERS = "total electric power industry"
# 'US-Total' in one row and 'US-TOTAL' in another.
NATION = re.compile(r"US-TOTAL", re.IGNORECASE)
SHEET_YEARS = re.compile(r"(\d{4})(?:[-_](\d{4}))?[-_]", re.ASCII)
RELEASED = re.compile(r"Release date: *(\w+ \d+, \d{4})", re.IGNORECASE)


class Contents(NamedTuple):
    figures: Figures
    # The day that the file says it came out.
    released: str | None = None
    # The first period that EIA calls preliminary.
    preliminary_from: str | None = None


def _changed(what: str) -> UpstreamError:
    return UpstreamError(f"EIA's file has changed: {what}. This tool cannot read it.")


def _number(value: Any) -> float | None:
    """Missing figures are blank, or text such as '.' or 'NA'. They are not zero."""
    return float(value) if isinstance(value, (int, float)) else None


def _book(content: bytes) -> Workbook:
    return load_workbook(io.BytesIO(content), read_only=True, data_only=True)


def _rows(book: Workbook, name: str) -> Iterator[tuple[Any, ...]]:
    if name not in book.sheetnames:
        raise _changed(f"it has no sheet {name!r}")
    return book[name].iter_rows(values_only=True)


def read_series(
    content: bytes, frequency: Frequency, keys: Collection[str], unit: str
) -> Contents:
    """A sheet for each group of series, with their codes, titles, and a row a date."""
    figures: Figures = {}
    with xlrd.open_workbook(file_contents=content, on_demand=True) as book:
        cover = book.sheet_by_index(0)
        texts = [
            str(cell) for row in cover.get_rows() for cell in (c.value for c in row)
        ]
        released = None
        if "Release Date:" in texts:
            day = texts[texts.index("Release Date:") + 1]
            released = f"{datetime.strptime(day, '%m/%d/%Y'):%Y-%m-%d}"
        for index in range(1, book.nsheets):
            sheet = book.sheet_by_index(index)
            codes = sheet.row_values(1) if sheet.nrows > 3 else []
            columns = [i for i, code in enumerate(codes) if code in keys]
            for column in columns:
                title = " ".join(str(sheet.cell_value(2, column)).split())
                if not title.endswith(unit):
                    raise _changed(f"{title!r} is not in {unit}")
            if columns:
                dates = [
                    xlrd.xldate_as_datetime(float(day), book.datemode).strftime(
                        FORMATS[frequency]
                    )
                    for day in sheet.col_values(0, 3)
                ]
            for column in columns:
                values = map(_number, sheet.col_values(column, 3))
                figures[str(codes[column])] = dict(zip(dates, values, strict=True))
            book.unload_sheet(index)
    if not figures:
        raise _changed("it has none of the series")
    return Contents(figures, released)


def read_sales(content: bytes, frequency: Frequency) -> Contents:
    """Prices and sales, with four columns for each kind of customer."""
    book = _book(content)
    if frequency == "annual":
        sheets = ["Total Electric Industry"]
    else:
        # The nation is in a sheet of its own.
        states = next((n for n in book.sheetnames if n.startswith("Monthly")), "")
        sheets = [states, "US-YTD"]
    figures: Figures = {}
    preliminary = []
    for name in sheets:
        rows = _rows(book, name)
        columns = {}
        kind = ""
        heads = zip(next(rows), next(rows), next(rows), strict=True)
        labels: dict[str, int] = {}
        for i, (customers, column, unit) in enumerate(heads):
            kind = str(customers or kind)
            wanted = {"Price": "Cents/kWh", "Sales": "Megawatthours"}
            if column in wanted and kind in {c.code for c in CUSTOMERS.values()}:
                if unit != wanted[column]:
                    raise _changed(f"{column} is in {unit!r}")
                columns[i] = f"{kind}/{column}"
            elif not column:
                labels[str(unit).lower()] = i
        if len(columns) < 2 * len(CUSTOMERS) or "year" not in labels:
            raise _changed(f"the columns of {name!r}")
        for row in rows:
            # The last row is a note.
            if not isinstance(row[labels["year"]], int):
                continue
            period = str(row[labels["year"]])
            if frequency == "monthly":
                month = row[labels["month"]]
                # The nation has the year so far too, with a dot for its month.
                if not isinstance(month, int):
                    continue
                period += f"-{month:02d}"
                if row[labels["data status"]] == "Preliminary":
                    preliminary.append(period)
            place = row[labels["state"]] if "state" in labels else "US"
            for i, key in columns.items():
                figures.setdefault(f"{place}/{key}", {})[period] = _number(row[i])
    return Contents(figures, None, min(preliminary, default=None))


def read_generation(content: bytes, year: int | None) -> Contents:
    """Net generation of one year by month, or of every year if there is none."""
    book = _book(content)
    names = book.sheetnames[:1]
    if year:
        names = [
            name
            for name in book.sheetnames
            if (match := SHEET_YEARS.match(name))
            and int(match[1]) <= year <= int(match[2] or match[1])
        ]
    figures: Figures = {}
    fuels = {fuel.code for fuel in FUELS.values()}
    columns: list[str] = []
    for name in names:
        for row in _rows(book, name):
            if row[0] == "YEAR":
                columns = [" ".join(str(cell or "").split()) for cell in row]
                if "GENERATION (Megawatthours)" not in columns:
                    raise _changed("the columns of generation")
            if not isinstance(row[0], int) or (year and row[0] != year):
                continue
            if not columns:
                raise _changed("generation has no names of columns")
            cells = dict(zip(columns, row, strict=True))
            if cells["TYPE OF PRODUCER"].strip().lower() != PRODUCERS:
                continue
            place = NATION.sub("US", cells["STATE"])
            fuel = cells["ENERGY SOURCE"].strip()
            if fuel not in fuels:
                raise _changed(f"it has a source of energy called {fuel!r}")
            period = f"{row[0]}-{cells['MONTH']:02d}" if year else str(row[0])
            value = _number(cells["GENERATION (Megawatthours)"])
            figures.setdefault(f"{place}/{fuel}", {})[period] = value
    early = any("prelim" in name.lower() for name in names)
    return Contents(figures, None, f"{year}-01" if early else None)


def read_emissions(content: bytes, keys: Collection[str], unit: str) -> Contents:
    """A sheet for each source or sector, with a row a state and a column a year."""
    book = _book(content)
    cover = [str(cell) for row in _rows(book, "Contents") for cell in row if cell]
    released = next((m[1] for text in cover if (m := RELEASED.search(text))), None)
    figures: Figures = {}
    for name in book.sheetnames:
        if not any(key.endswith(f"/{name}") for key in keys):
            continue
        rows = _rows(book, name)
        title = str(next(rows)[0])
        if unit not in title:
            raise _changed(f"{title!r} is not in {unit}")
        next(rows)
        years = next(rows)
        for row in rows:
            if (key := f"{row[0]}/{name}") in keys:
                figures[key] = {
                    str(year): _number(value)
                    for year, value in zip(years[1:], row[1:], strict=True)
                    if isinstance(year, int)
                }
    if not figures:
        raise _changed("it has none of the sheets")
    day = f"{datetime.strptime(released, '%B %d, %Y'):%Y-%m-%d}" if released else None
    return Contents(figures, day)
