"""Pages, terms and names of the Wage and Hour Division, read on 2026-12-25.

No key is needed, and robots.txt allows the pages. dol.gov refuses some program names
but accepts this server's own, in core/http.py.
"""

from unitedstats.ers.constants import NATION
from unitedstats.ers.constants import STATES as STATES_AND_DC

SITE = "https://www.dol.gov/agencies/whd"
STATE_PAGE = f"{SITE}/minimum-wage/state"
TABLE_PAGE = f"{SITE}/mw-consolidated"
TIPPED_PAGE = f"{SITE}/state/minimum-wage/tipped"
HISTORY_PAGE = f"{SITE}/state/minimum-wage/history"
FEDERAL_PAGE = f"{SITE}/minimum-wage/history/chart"
SAMOA_PAGE = f"{SITE}/state/minimum-wage/american-samoa"

AGENCY = "U.S. Department of Labor, Wage and Hour Division"
LICENCE = (
    "Public domain. The Department of Labor may be credited as the source, and its "
    "endorsement must not be implied "
    "(https://www.dol.gov/general/aboutdol/copyright)."
)
NOTICE = (
    "UnitedStats is not affiliated with or endorsed by the U.S. Department of Labor. "
    "The minimum wages are information only, not legal advice: for official "
    "information, the Department refers to each state's labor office."
)
CACHE_SECONDS = 6 * 60 * 60

ALL_STATES = "all states"
TERRITORIES = {
    "American Samoa": "AS",
    "Guam": "GU",
    "Northern Mariana Islands": "CNMI",
    "Puerto Rico": "PR",
    "Virgin Islands": "VI",
}
PLACES = STATES_AND_DC | TERRITORIES
# The history leaves these two out.
NOT_IN_HISTORY = frozenset({"American Samoa", "Northern Mariana Islands"})
OTHER_NAMES = {
    "us": NATION, "usa": NATION, "u.s.": NATION, "federal": NATION,
    "u.s. virgin islands": "Virgin Islands", "mp": "Northern Mariana Islands",
    "commonwealth of the northern mariana islands": "Northern Mariana Islands",
    "federal (flsa)": NATION, "washington, dc": "District of Columbia",
    "washington, d.c.": "District of Columbia", "d.c.": "District of Columbia",
    # Two cities whose rates are on the page of the states.
    "new york city": "New York", "nyc": "New York", "portland": "Oregon",
}  # fmt: skip

# With more places than this, a history starts at its newest year.
FEW_PLACES = 3
MAX_ROWS = 450

# Cells with a stray character, read as what they plainly say.
TYPING_ERRORS = {"4..65(g,,j)": "4.65(g,j)", "1.25`": "1.25"}
# Cells that cannot be right, by place, year and what the page prints. They are not
# returned while they say this. Florida had no minimum of its own before 2006, and
# Georgia's was $1.25 in 1980 and $3.25 in 1988.
WRONG_CELLS = {("Florida", 1981): "$12.00", ("Georgia", 1981): "$5.15"}
# The chart's row for this day is below the one of a year before. The Division's own
# account of the law, at /minimum-wage/history, has $1.45.
WRONG_FEDERAL = ("1970-02-01", "Nonfarm - $1.00")
