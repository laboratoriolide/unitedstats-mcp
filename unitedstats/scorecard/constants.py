"""Addresses, terms and measures of the College Scorecard, read on 2026-12-26.

The department publishes its newest figures in an open file, linked on PAGE, whose name
has the date of the edition. Its data dictionary says the students and year behind each
measure. collegescorecard.ed.gov/robots.txt refuses nothing, and
ed-public-download.scorecard.network has none.
"""

from typing import Literal, NamedTuple

from unitedstats.cms.constants import TERRITORIES
from unitedstats.ers.constants import STATES as FIFTY_AND_DC

PAGE = "https://collegescorecard.ed.gov/data/"
# The month, the day and the year: Most-Recent-Cohorts-Institution_11022026.zip.
LINK = (
    r"https://ed-public-download\.scorecard\.network/downloads/"
    r"Most-Recent-Cohorts-Institution_(\d\d)(\d\d)(\d{4})\.zip"
)
DICTIONARY = "https://collegescorecard.ed.gov/files/CollegeScorecardDataDictionary.xlsx"
DICTIONARY_SHEET = "Most_Recent_Inst_Cohort_Map"
# The department's entry on https://catalog.data.gov/dataset/college-scorecard names
# opendefinition.org/licenses/cc-by, which asks for the source to be named.
LICENCE = (
    "Creative Commons Attribution (CC BY), as the department lists it on "
    "https://catalog.data.gov/dataset/college-scorecard."
)
NOTICE = "Source: U.S. Department of Education, College Scorecard."
AGENCY = "U.S. Department of Education, College Scorecard"
# A new edition comes a few times a year.
CACHE_SECONDS = 24 * 60 * 60
MAX_COLLEGES = 10
# The department itself withholds many rates of fewer students than this.
FEW_STUDENTS = 30

STATES = FIFTY_AND_DC | TERRITORIES

Measure = Literal[
    "undergraduates",
    "admission_rate",
    "tuition_in_state",
    "tuition_out_of_state",
    "tuition_program",
    "cost_of_attendance",
    "average_net_price",
    "graduation_rate",
    "award_rate_8_years",
    "pell_grant_rate",
    "federal_loan_rate",
    "median_debt_of_graduates",
    "earnings_4_years_after_completing",
    "earnings_10_years_after_entry",
]
Degree = Literal["certificate", "associate", "bachelor", "graduate_only"]
Control = Literal["public", "private_nonprofit", "private_for_profit"]
Order = Literal["highest", "lowest"]

DEGREES: dict[int, str] = {
    0: "not classified",
    1: "certificate",
    2: "associate",
    3: "bachelor",
    4: "graduate_only",
}
HIGHEST: dict[int, str] = {
    0: "none",
    1: "certificate",
    2: "associate",
    3: "bachelor",
    4: "graduate",
}
CONTROLS: dict[int, str] = {
    1: "public",
    2: "private_nonprofit",
    3: "private_for_profit",
}


class Source(NamedTuple):
    """One column of the file."""

    variable: str
    # The column with the number of students behind the figure, if there is one.
    students: str = ""


class About(NamedTuple):
    unit: str
    covers: str
    # A college has a figure in one of these at most.
    sources: tuple[Source, ...]
    # Counted for the whole university, with all its campuses.
    whole_university: bool = False


FIRST_TIME = "full-time students in college for the first time"
ABOUT: dict[Measure, About] = {
    "undergraduates": About(
        "Students",
        "Undergraduates seeking a degree or certificate, in the fall.",
        (Source("UGDS"),),
    ),
    "admission_rate": About(
        "Percent",
        "Undergraduate applicants who were admitted. Colleges with open admission "
        "report none.",
        (Source("ADM_RATE_SUPP"),),
    ),
    "tuition_in_state": About(
        "Dollars per academic year",
        "Published tuition and fees before any aid, without housing or food, for "
        "residents of the state of a public college. Private colleges usually charge "
        "everyone the same.",
        (Source("TUITIONFEE_IN"),),
    ),
    "tuition_out_of_state": About(
        "Dollars per academic year",
        "The same for students from other states.",
        (Source("TUITIONFEE_OUT"),),
    ),
    "tuition_program": About(
        "Dollars",
        "Published tuition and fees of colleges that charge by program, not by "
        "academic year. Not comparable with yearly tuition.",
        (Source("TUITIONFEE_PROG"),),
    ),
    "cost_of_attendance": About(
        "Dollars per year",
        "Tuition, fees, books, housing, food and other living costs, before any aid. "
        f"Average of {FIRST_TIME} who get federal aid.",
        (
            Source("COSTT4_A"),
            Source("COSTT4_P"),
        ),
    ),
    "average_net_price": About(
        "Dollars per year",
        "The cost of attendance minus grants and scholarships. Average of "
        f"{FIRST_TIME} who get federal aid; at public colleges, only of those who pay "
        "in-state tuition. Not what a student without aid or from another state pays.",
        (
            Source("NPT4_PUB"),
            Source("NPT4_PRIV"),
        ),
    ),
    "graduation_rate": About(
        "Percent",
        f"{FIRST_TIME.capitalize()} who finished at the same college within 150 "
        "percent of the normal time: 6 years for a bachelor's degree, 3 for an "
        "associate's. It leaves out part-time and transfer students, and those who "
        "finish elsewhere count as not finishing. Its year is the one they started.",
        (
            Source("C150_4", "D150_4"),
            Source("C150_L4", "D150_L4"),
        ),
    ),
    "award_rate_8_years": About(
        "Percent",
        "All entering undergraduates, part-time and transfer students included, who "
        "got a degree or certificate from the college within 8 years. Its year is the "
        "one they started.",
        (Source("OMAWDP8_ALL"),),
    ),
    "pell_grant_rate": About(
        "Percent",
        "Undergraduates with a federal Pell grant, which is for low incomes.",
        (Source("PCTPELL"),),
    ),
    "federal_loan_rate": About(
        "Percent",
        "Undergraduates who took a federal student loan that year.",
        (Source("PCTFLOAN"),),
    ),
    "median_debt_of_graduates": About(
        "Dollars",
        "Federal loans taken at the college by undergraduates who finished and had "
        "borrowed. It leaves out graduates without loans, private loans and Parent PLUS "
        "loans.",
        (Source("GRAD_DEBT_MDN_SUPP", "GRAD_DEBT_N"),),
        whole_university=True,
    ),
    "earnings_4_years_after_completing": About(
        "Dollars per year",
        "Median earnings of graduates who got federal aid, work and are not studying, "
        "4 years after finishing.",
        (Source("MD_EARN_WNE_4YR", "COUNT_WNE_4YR"),),
        whole_university=True,
    ),
    "earnings_10_years_after_entry": About(
        "Dollars per year",
        "Median earnings of students who got federal aid, work and are not studying, "
        "10 years after they started, whether they finished or not.",
        (Source("MD_EARN_WNE_P10", "COUNT_WNE_P10"),),
        whole_university=True,
    ),
}
PROGRAM_TUITION = "TUITIONFEE_PROG"
VARIABLES = tuple(
    dict.fromkeys(
        column
        for about in ABOUT.values()
        for source in about.sources
        for column in source
        if column
    )
)

WITHHELD = "Withheld for privacy, because it is about few students: not a zero."
NOT_REPORTED = "Not reported, or not applicable to this college: not a zero."
# https://collegescorecard.ed.gov/files/GraduateStudentsEarningsErrata.pdf, 2026-10-15.
# It is about this group of students, and goes when the department measures the next.
ERRATUM_COHORT = "AY2017-18, AY2018-19"
ERRATUM = (
    "Earnings 4 years after completing include, by mistake, some graduate students of "
    "colleges that give graduate degrees. The department finds the effect small in most "
    "(https://collegescorecard.ed.gov/files/GraduateStudentsEarningsErrata.pdf)."
)
