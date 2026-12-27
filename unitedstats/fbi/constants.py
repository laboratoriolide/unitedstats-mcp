"""Addresses, terms and names of the FBI's Crime Data API, read on 2026-12-26.

Its documentation is at https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/docApi. The key
comes from api.data.gov, goes in a header, and allows 1,000 requests an hour.
"""

from typing import Literal, NamedTuple

KEY = "DATA_GOV_API_KEY"
API = "https://api.usa.gov/crime/fbi/cde"
SITE = "https://cde.ucr.cjis.gov/"
AGENCY = "Federal Bureau of Investigation"
# https://www.fbi.gov/privacy-policy
LICENCE = (
    "Public information, which may be distributed or copied "
    "(https://www.fbi.gov/privacy-policy)."
)
NOTICE = (
    "The FBI does not guarantee that this information is accurate, complete or up to "
    "date. UnitedStats is not approved, endorsed or authorized by the FBI."
)
CACHE_SECONDS = 6 * 60 * 60
# The FBI's own yearly figures, made in another way, with those of 2025.
YEARLY = "https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads"

# Before it, agencies that reported once a year had all of it counted in December, so the
# nation's December had about twice the violent crime of other months. It is also the
# year the FBI changed how agencies report (NIBRS).
FIRST_YEAR = 2021
DEFAULT_MONTHS = 24
# Months whose agencies cover a smaller part of the population are marked. The FBI asks
# as much of its use-of-force data before it speaks of the nation. Agencies covered 74 to
# 80 percent of the nation in 2021, and 93 to 97 percent from 2022 on.
LOW_COVERAGE = 80.0

Crime = Literal[
    "violent_crime",
    "homicide",
    "rape",
    "robbery",
    "aggravated_assault",
    "property_crime",
    "burglary",
    "larceny",
    "motor_vehicle_theft",
    "arson",
]


class Offense(NamedTuple):
    code: str
    title: str


OFFENSES: dict[Crime, Offense] = {
    "violent_crime": Offense("V", "Violent crime"),
    "homicide": Offense("HOM", "Murder and nonnegligent manslaughter"),
    "rape": Offense("RPE", "Rape"),
    "robbery": Offense("ROB", "Robbery"),
    "aggravated_assault": Offense("ASS", "Aggravated assault"),
    "property_crime": Offense("P", "Property crime"),
    "burglary": Offense("BUR", "Burglary"),
    "larceny": Offense("LAR", "Larceny-theft"),
    "motor_vehicle_theft": Offense("MVT", "Motor vehicle theft"),
    "arson": Offense("ARS", "Arson"),
}
