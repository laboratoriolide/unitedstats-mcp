"""Addresses, terms and limits of the weekly claims, read on 2026-12-25.

No key is needed. Both sites refuse some program names with HTTP 403, and accept the
name of this server.
"""

from datetime import date, time

from unitedstats.ers.constants import ALL_STATES, NATION
from unitedstats.ers.constants import STATES as FIFTY_AND_DC

__all__ = ["ALL_STATES", "NATION"]

RELEASE = "https://www.dol.gov/ui/data.pdf"
REPORTS = "https://oui.doleta.gov/unemploy/csv/ar539.csv"
# The page "ETA 539" says what each column of REPORTS is.
DATA_MAP = "https://oui.doleta.gov/dmstree/handbooks/402/402_4/4024c6/4024c6.pdf"
AGENCY = "U.S. Department of Labor, Employment and Training Administration"
# dol.gov/general/aboutdol/copyright forbids a use that implies any affiliation or
# endorsement by the department, and asks for no wording of its own.
LICENCE = (
    "Public domain: may be used, reproduced and distributed without permission. Credit "
    "the U.S. Department of Labor (https://www.dol.gov/general/aboutdol/copyright)."
)
NOTICE = (
    "UnitedStats is not affiliated with or endorsed by the U.S. Department of Labor."
)
# On Thursdays, or on another working day in a week with a holiday.
RELEASE_TIME = time(8, 30)

STATES = FIFTY_AND_DC | {"Puerto Rico": "PR", "Virgin Islands": "VI"}
# A few states have older weeks. All 53 places start here.
FIRST_STATE_WEEK = date(1986, 2, 15)

DEFAULT_WEEKS = 13
# With many places: the newest week has only initial claims, and the third has the rate.
FEW_PLACES = 3
MANY_PLACES_WEEKS = 3
# About 90 KB, under the limit of an answer.
MAX_ROWS = 450
