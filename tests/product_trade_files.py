"""Small zips laid out as Census documents its files of trade by product.

The rows are made up. The positions are those of the layouts on census.gov, written here
by hand and not taken from the code, so that a wrong position there fails.
"""

import io
import zipfile

COUNTRIES = [("3310", "ECUADOR"), ("3010", "COLOMBIA"), ("5800", "KOREA, SOUTH")]
GROUPS = [
    ("03", "FISH AND CRUSTACEANS"),
    ("0306", "CRUSTACEANS, LIVE, FRESH OR FROZEN"),
    ("030617", "OTHER SHRIMPS AND PRAWNS, FROZEN"),
    ("08", "EDIBLE FRUIT AND NUTS"),
    ("0803", "BANANAS, INCLUDING PLANTAINS"),
    ("080390", "BANANAS, FRESH OR DRIED"),
]
PRODUCTS = [
    ("0306170004", "SHRIMP, FROZEN, COUNT SIZE UNDER 33"),
    ("0803900025", "BANANAS, FRESH, ORGANIC"),
]
# Product, country, district, value, dutiable value, duty: of the year so far.
IMPORTS = [
    ("0306170004", "3310", "10", 600, 600, 60),
    ("0306170004", "3310", "27", 400, 400, 40),
    ("0803900025", "3310", "10", 1000, 250, 25),
    ("0803900025", "3010", "10", 9999, 0, 0),
]
EXPORTS = [("0803900025", "3310", "10", 7), ("0306170004", "5800", "10", 9)]


def _line(length, fields):
    """`fields` holds the first position of each value, counted from 1 as Census does."""
    text = [" "] * length
    for start, value in fields:
        text[start - 1 : start - 1 + len(value)] = value
    return "".join(text)


def _zip(files):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, lines in files.items():
            text = "".join(f"{line}\r\n" for line in lines)
            archive.writestr(name, text.encode("latin-1"))
    return content.getvalue()


def _shared():
    return {
        "COUNTRY.TXT": [_line(61, [(1, c), (12, name)]) for c, name in COUNTRIES],
        "HSDESC.TXT": [_line(206, [(1, c), (7, name)]) for c, name in GROUPS],
        "CONCORD.TXT": [_line(235, [(1, c), (11, name)]) for c, name in PRODUCTS],
    }


def imports_zip(year, month, rows=IMPORTS, length=688):
    lines = [
        _line(
            length,
            [
                *((1, product), (11, country), (17, district), (19, district)),
                *((23, f"{year}"), (27, f"{month:02d}")),
                # The figures of the month come first, and are not the ones wanted.
                *((start, "0" * 14 + "1") for start in (74, 89, 104)),
                *((404, f"{value:015d}"), (419, f"{dutiable:015d}")),
                (434, f"{duty:015d}"),
            ],
        )
        for product, country, district, value, dutiable, duty in rows
    ]
    return _zip(_shared() | {"IMP_DETL.TXT": lines})


def exports_zip(year, month):
    lines = [
        _line(
            323,
            [
                *((1, "1"), (2, product), (12, country), (16, district)),
                *((18, f"{year}"), (22, f"{month:02d}")),
                *((69, "0" * 14 + "1"), (219, f"{value:015d}")),
            ],
        )
        for product, country, district, value in EXPORTS
    ]
    return _zip(_shared() | {"EXP_DETL.TXT": lines})


def page(folder, prefix, months):
    """The part of the page that matters: a link to the file of each month."""
    links = "".join(
        f'<a href="/trade/downloads/{y}/Merch/{folder}/{prefix}{y % 100}{m:02d}.ZIP">'
        "ZIP</a>"
        for y, m in months
    )
    return f"<!DOCTYPE html><html><body>{links}</body></html>".encode()


def files():
    """By the path that the server asks for."""
    months = [(2024, 11), (2024, 12), (2025, 1), (2025, 12)]
    served = {
        "/IMDB.html": page("im_m", "IMDB", months),
        "/EXDB.html": page("ex_m", "EXDB", [*months, (2026, 2)]),
    }
    for year in (2024, 2025):
        name = f"/files/{year}/Merch"
        served[f"{name}/im_m/IMDB{year % 100}12.ZIP"] = imports_zip(year, 12)
        served[f"{name}/ex_m/EXDB{year % 100}12.ZIP"] = exports_zip(year, 12)
    served["/files/2026/Merch/ex_m/EXDB2602.ZIP"] = exports_zip(2026, 2)
    return served
