"""The newest edition seen by a person, for servers that the department's page refuses.

On 2026-12-26 collegescorecard.ed.gov answered HTTP 403 to GitHub's cloud machines, while
the data file is on another address of the department. When that happens, the tools read
this edition and say so. After a new edition, scripts/live_check_scorecard.py fails on a
computer that the page answers: copy the address and the definitions again.
"""

SEEN = "2026-12-26"
URL = (
    "https://ed-public-download.scorecard.network/downloads/"
    "Most-Recent-Cohorts-Institution_11022026.zip"
)
# The students and years behind each column, as the data dictionary words them.
_FALL = "Fall 2024, reported in IPEDS DCY2024-25"
_TUITION = "AcadYr 2025-26, reported in IPEDS DCY2025-26"
_COST = "AcadYr 2024-25, reported in IPEDS DCY2025-26"
_COHORT = "(differs by institutional calendar), reported in IPEDS DCY2025-26"
_EARNED = "pooled cohort measured in CY2022, CY2023, inflation adjusted to 2024 dollars"
COHORTS = {
    "UGDS": _FALL,
    "ADM_RATE_SUPP": _FALL,
    "TUITIONFEE_IN": _TUITION,
    "TUITIONFEE_OUT": _TUITION,
    "TUITIONFEE_PROG": _TUITION,
    "COSTT4_A": _COST,
    "COSTT4_P": _COST,
    "NPT4_PUB": _COST,
    "NPT4_PRIV": _COST,
    "C150_4": f"Fall 2019 or AcadYr 2019-20 cohort {_COHORT}",
    "C150_L4": f"Fall 2022 or AcadYr 2022-23 cohort {_COHORT}",
    "OMAWDP8_ALL": "AY 2017-18 cohort, reported in IPEDS DCY2025-26",
    "PCTPELL": _COST,
    "PCTFLOAN": _COST,
    "GRAD_DEBT_MDN_SUPP": "NSLDS FY2024, FY2025 pooled cohorts",
    "MD_EARN_WNE_4YR": f"Treasury AY2017-18, AY2018-19 {_EARNED}",
    "MD_EARN_WNE_P10": f"Treasury AY2011-12, AY2012-13 {_EARNED}",
}
WARNING = (
    "The College Scorecard page refused this server, so this is the edition that was the "
    f"newest on {SEEN}. A newer one may be out: see https://collegescorecard.ed.gov/data/."
)
