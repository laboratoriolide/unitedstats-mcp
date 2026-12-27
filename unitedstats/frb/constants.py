"""Addresses, terms and headline series of the Board's statistical releases.

The Board publishes each release as one zipped XML file, with no key. It is retiring
its Data Download Program on July 1, 2027 and names these files as a replacement
(https://www.federalreserve.gov/feeds/g19.html, read 2026-12-24).
"""

from datetime import time
from typing import Literal, NamedTuple

ReleaseId = Literal["G17", "G19", "H15", "H6", "H10"]


class Release(NamedTuple):
    title: str
    url: str
    page: str
    # Eastern time, federalreserve.gov/newsevents/2026-december.htm and, for H.15, its
    # own page. Read 2026-12-25.
    time: time


RELEASES: dict[ReleaseId, Release] = {
    "G17": Release(
        "G.17 Industrial Production and Capacity Utilization",
        "https://www.federalreserve.gov/releases/g17/data/FRB_g17_xml.zip",
        "https://www.federalreserve.gov/releases/g17/current/",
        time(9, 15),
    ),
    "G19": Release(
        "G.19 Consumer Credit",
        "https://www.federalreserve.gov/releases/g19/data/FRB_g19_xml.zip",
        "https://www.federalreserve.gov/releases/g19/current/",
        time(15),
    ),
    "H15": Release(
        "H.15 Selected Interest Rates",
        "https://www.federalreserve.gov/releases/h15/data/FRB_h15_xml.zip",
        "https://www.federalreserve.gov/releases/h15/",
        time(16, 15),
    ),
    # Both read 2026-12-25: the times are on their pages.
    "H6": Release(
        "H.6 Money Stock Measures",
        "https://www.federalreserve.gov/releases/h6/data/FRB_h6_xml.zip",
        "https://www.federalreserve.gov/releases/h6/current/default.htm",
        time(13),
    ),
    "H10": Release(
        "H.10 Foreign Exchange Rates",
        "https://www.federalreserve.gov/releases/h10/data/FRB_h10_xml.zip",
        "https://www.federalreserve.gov/releases/h10/current/",
        time(16, 15),
    ),
}

AGENCY = "Board of Governors of the Federal Reserve System"
# federalreserve.gov/disclaimer.htm, read 2026-12-24. The site has no robots.txt.
LICENCE = (
    "Public domain. Cite the Board as the source "
    "(https://www.federalreserve.gov/disclaimer.htm)."
)

DEFAULT_YEARS = 3
# The first year of the longest series in the releases.
FIRST_YEAR = 1919
MAX_SERIES = 25
MAX_OBSERVATIONS = 3_000
MAX_MATCHES = 20

# Each G.17 name starts with what it measures, which its own description leaves out.
G17_MEASURES = {
    "IP": "Industrial production",
    "CAP": "Industrial capacity",
    "CAPUTL": "Capacity utilization",
    "GVIP": "Gross value of products",
    "RIW": "Relative importance in industrial production",
    "MVA": "Motor vehicles",
    "DIFF": "Industrial production",
}

# How H.15 names start: federal funds, commercial paper, prime rate, discount rate,
# Treasury bills and Treasury yields. G.19 has other names that start with RI.
H15_NAMES = ("RIFSPFF", "RIFSPP", "RIFSPBLP", "RIFSRP", "RIFSGF", "RIFLGF")

# How H.10 names start: U.S. dollars per unit of a currency, units of a currency per
# U.S. dollar, and the dollar indexes. V0 marks the old indexes, which ended in 2019.
DOLLARS_PER_UNIT = "RXI$US_N."
OLD_INDEX = "V0.JRXWTF"
H10_NAMES = ("RXI", "JRXWTF", OLD_INDEX)
# And H.6 names, except MVA, which is in G.17.
H6_NAMES = ("M", "RES")

# KW is electric power use, which ended in 2005. "discontinued" holds the H.15 rates
# that ended by 2016. Some belong to others (Moody's, Freddie Mac, Bond Buyer), so the
# Board's public domain notice does not cover them.
# The last one is M3 and its parts, which ended in 2006.
SKIPPED_DATASETS = frozenset({"KW", "discontinued", "H6M3_DISCONTINUED"})
# Two-week averages, which only the federal funds rate has, and the weeks of H.6, which
# are not adjusted since 2021.
SKIPPED_FREQUENCIES = frozenset({"67", "17"})

# Headline series -> everyday words their descriptions leave out.
HEADLINES = {
    "IP.B50001.S": "industrial output factory g17",
    "IP.B00004.S": "factory output g17",
    "IP.G21.S": "oil gas coal output g17",
    "IP.G2211A2.S": "utility power output g17",
    "CAPUTL.B50001.S": "capacity use slack g17",
    "CAPUTL.B00004.S": "factory capacity use slack g17",
    "MVA.TOTASS.S": "car truck auto production built g17",
    "DTCTL.M": "household debt outstanding g19",
    "DTCTLR.M": "credit card debt outstanding g19",
    "DTCTLN.M": "auto student loan debt outstanding g19",
    "DTCTL_@%A_BA.M": "household debt growth g19",
    "DTCTLR_@%A_BA.M": "credit card debt growth g19",
    "DTCTLN_@%A_BA.M": "auto student loan debt growth g19",
    "DTCTLNS_N.M": "student debt g19",
    "DTCTLNV_N.M": "car auto loan debt g19",
    "RIFSPBCICCI_N.M": "credit card apr g19",
    "RIFSPBCICC_N.M": "credit card apr g19",
    "RIFLPBCIANM60_N.M": "car auto loan rate g19",
    "RIFLPBCIPLM24_N.M": "personal loan rate g19",
    "RIFLGFCY10_N.B": "treasury bond note interest rate h15",
    "RIFLGFCY02_N.B": "treasury bond note interest rate h15",
    "RIFLGFCY30_N.B": "treasury bond interest rate h15",
    "RIFLGFCM03_N.B": "treasury bill interest rate h15",
    "RIFLGFCY10_XII_N.B": "treasury bond real tips interest rate h15",
    "RIFLGFCY10_N.M": "treasury bond note interest rate h15",
    "RIFSPBLP_N.D": "bank interest h15",
    "RIFSRP_F02_N.D": "discount window interest fed h15",
    "RIFSPFF_N.M": "fed funds interest rate h15",
    "M2.M": "money supply stock h6",
    "M1.M": "money supply stock h6",
    "M2_N.M": "money supply stock h6",
    "M1_N.M": "money supply stock h6",
    "MCU.M": "cash money in circulation h6",
    "RESMO14A_N.M": "money supply h6",
    "JRXWTFB_N.B": "strength value of the dollar trade weighted h10",
    "JRXWTFB_N.M": "strength value of the dollar trade weighted h10",
    "RXI$US_N.B.EU": "currency dollar h10",
    "RXI$US_N.B.UK": "british sterling currency dollar h10",
    "RXI_N.B.JA": "japanese currency dollar h10",
    "RXI_N.B.CA": "canadian currency dollar h10",
    "RXI_N.B.MX": "mexican currency dollar h10",
    "RXI_N.B.CH": "chinese renminbi currency dollar h10",
}
