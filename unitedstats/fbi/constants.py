"""Addresses, terms and names of the FBI's files and Crime Data API, read on 2026-12-26.

The files are those of https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads. They
need no key. That site has no robots.txt: it answers 403 to any address it does not have.
The one of www.fbi.gov lets programs read everything open to the public, and the privacy
policy lets anyone distribute or copy the information.

The API's documentation is at https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/docApi. The key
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
# The page where the FBI offers its files.
DOWNLOADS = "https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads"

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

# The FBI estimates no yearly total for arson, because too few agencies report it.
YearlyCrime = Literal[
    "violent_crime",
    "homicide",
    "rape",
    "robbery",
    "aggravated_assault",
    "property_crime",
    "burglary",
    "larceny",
    "motor_vehicle_theft",
]

# Gives the current address of a file, or {} if there is no such file.
SIGNER = "https://cde.ucr.cjis.gov/LATEST/s3/signedurl"
# An Excel workbook, in spite of its name. {year} is the newest year it has.
ESTIMATES = "additional-datasets/srs/estimated_crimes_1979_{year}.csv"
# Table 1 of "Reported Crimes in the Nation", with the last 20 years.
NATION = (
    "rcn/CIUS_Table_1_Crime_in_the_United_States_by_Volume_and_Rate_per_100000_"
    "Inhabitants_{first}-{year}.xlsx"
)
# Its Table 8 has the cities.
CITIES = "cius/{year}/offenses-known-to-le-{year}.zip"
FIRST_ESTIMATE = 1979
# The table of cities had another form before.
FIRST_CITY_YEAR = 2022
MAX_CITY_YEARS = 4
# From this year on, rape counts by the definition of 2013.
REVISED_RAPE = 2013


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
