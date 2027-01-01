"""Small copies of Census's files of trade by product and of duties by country.

The rows of Ecuador in the spreadsheets were read in the published files on 2026-12-31.
The duties are made up: their layout is the one inside the zip, IMP_CTY.lay, written
here by hand so that a wrong position in the code fails.
"""

import io
import zipfile

from openpyxl import Workbook

HEADING = [
    *("CTY_CODE", "CTY_DESC", "END_USE", "COMM_DESC"),
    *(f"value_{year}" for year in range(16, 26)),
]
# fmt: off
IMPORTS = [
    ("0000", "World Total", "00000", "Green coffee", 4787497547, 5181512957, 4662323890, 4618632142, 4425063378, 5193464515, 7613611877, 5924707118, 6627928195, 10309844683),
    ("3310", "Ecuador", "00000", "Green coffee", 13854331, 9715213, 1658472, 1405099, 1599425, 2045241, 2434915, 1972510, 1387866, 4871574),
    ("3310", "Ecuador", "00010", "Cocoa beans", 166765214, 126122885, 123490338, 116214921, 183959563, 197263339, 170183078, 171132325, 418443117, 947777858),
    ("3310", "Ecuador", "00100", "Meat products", 0, 0, 0, 14076, 112579, 29060, 48611, 102298, 123752, 578800),
    ("3310", "Ecuador", "00120", "Fruits, frozen juices", 595877749, 453175585, 534939214, 514510369, 566074555, 598340948, 598187244, 709966779, 825134809, 878614420),
]
EXPORTS = [
    ("3310", "Ecuador", "00000", "Wheat", 51674772, 52095775, 59427560, 90131839, 94803431, 72395117, 112365080, 71281542, 87063273, 125126014),
    ("3310", "Ecuador", "00320", "Fruits,  frozen juices", 6625688, 14282402, 12342125, 14362178, 12619672, 9465116, 8500288, 11011089, 7683127, 9017473),
]
# fmt: on
# Code, name; value, dutiable value and duty of the month, then of the year so far.
DUTIES = [
    ("3310", "ECUADOR", (100, 80, 10), (2000, 1000, 125)),
    ("3010", "COLOMBIA", (100, 0, 0), (2000, 0, 0)),
]


def sheet(rows):
    book = Workbook()
    for row in [HEADING, *rows]:
        book.active.append(row)
    content = io.BytesIO()
    book.save(content)
    return content.getvalue()


def duties_zip(year, month, rows=DUTIES, length=580):
    """The file by country after a large one, as in the zip of a month."""
    lines = []
    for code, name, of_month, of_year in rows:
        text = ["0"] * length
        # The first position of each, counted from 1 as Census does.
        for start, value in (
            *((1, code), (5, f"{name:30}"), (35, f"{year}{month:02d}")),
            *zip((56, 71, 86), (f"{v:015d}" for v in of_month), strict=True),
            *zip((326, 341, 356), (f"{v:015d}" for v in of_year), strict=True),
        ):
            text[start - 1 : start - 1 + len(value)] = value
        lines.append("".join(text))
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
        # Random-like bytes, so that the list at the end is far from the start.
        noise = bytes(i * i % 251 for i in range(200_000))
        archive.writestr("IMP_DETL.TXT", noise, zipfile.ZIP_STORED)
        archive.writestr("IMP_CTY.TXT", "\r\n".join([*lines, ""]))
        archive.writestr("Documentation/IMP_CTY.lay", "a file with a like name")
    return content.getvalue()


def files():
    """By the path that the server asks for. There is no file for October 2026."""
    return {
        "/enduse/imports/enduse_imports.xlsx": sheet(IMPORTS),
        "/enduse/exports/enduse_exports.xlsx": sheet(EXPORTS),
        "/downloads/2026/Merch/im_m/IMDB2609.ZIP": duties_zip(2026, 9),
        "/downloads/2025/Merch/im_m/IMDB2512.ZIP": duties_zip(2025, 12),
    }
