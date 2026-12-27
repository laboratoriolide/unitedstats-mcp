"""Addresses, terms and measures of the College Scorecard, read on 2026-12-26.

The API needs a free key and allows 1,000 requests an hour. The department's data
dictionary, which says the students and year behind each measure, needs none.
collegescorecard.ed.gov/robots.txt refuses nothing.
"""

from typing import Literal, NamedTuple

from unitedstats.cms.constants import TERRITORIES
from unitedstats.ers.constants import STATES as FIFTY_AND_DC

KEY = "DATA_GOV_API_KEY"
SCHOOLS = "https://api.data.gov/ed/collegescorecard/v1/schools"
PAGE = "https://collegescorecard.ed.gov/data/api-documentation/"
DICTIONARY = "https://collegescorecard.ed.gov/files/CollegeScorecardDataDictionary.xlsx"
DICTIONARY_SHEET = "Most_Recent_Inst_Cohort_Map"
# https://www.ed.gov/about/ed-overview/required-notices/website-policies/
# copyright-status-notice
LICENCE = (
    "Public domain: the department lets anyone reproduce what is on its website "
    "without permission, except some photos."
)
AGENCY = "U.S. Department of Education, College Scorecard"
# The department updates it a few times a year.
CACHE_SECONDS = 24 * 60 * 60
PER_PAGE = 100
# No state has more than 300 colleges of one kind.
MAX_PAGES = 5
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
    """One field of the API."""

    field: str
    # Its name in the data dictionary, whose list of cohorts goes by it.
    variable: str
    # The field with the number of students behind the figure, if there is one.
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
        (Source("latest.student.size", "UGDS"),),
    ),
    "admission_rate": About(
        "Percent",
        "Undergraduate applicants who were admitted. Colleges with open admission "
        "report none.",
        (
            Source(
                "latest.admissions.admission_rate_suppressed.overall", "ADM_RATE_SUPP"
            ),
        ),
    ),
    "tuition_in_state": About(
        "Dollars per academic year",
        "Published tuition and fees before any aid, without housing or food, for "
        "residents of the state of a public college. Private colleges usually charge "
        "everyone the same.",
        (Source("latest.cost.tuition.in_state", "TUITIONFEE_IN"),),
    ),
    "tuition_out_of_state": About(
        "Dollars per academic year",
        "The same for students from other states.",
        (Source("latest.cost.tuition.out_of_state", "TUITIONFEE_OUT"),),
    ),
    "tuition_program": About(
        "Dollars",
        "Published tuition and fees of colleges that charge by program, not by "
        "academic year. Not comparable with yearly tuition.",
        (Source("latest.cost.tuition.program_year", "TUITIONFEE_PROG"),),
    ),
    "cost_of_attendance": About(
        "Dollars per year",
        "Tuition, fees, books, housing, food and other living costs, before any aid. "
        f"Average of {FIRST_TIME} who get federal aid.",
        (
            Source("latest.cost.attendance.academic_year", "COSTT4_A"),
            Source("latest.cost.attendance.program_year", "COSTT4_P"),
        ),
    ),
    "average_net_price": About(
        "Dollars per year",
        "The cost of attendance minus grants and scholarships. Average of "
        f"{FIRST_TIME} who get federal aid; at public colleges, only of those who pay "
        "in-state tuition. Not what a student without aid or from another state pays.",
        (
            Source("latest.cost.avg_net_price.public", "NPT4_PUB"),
            Source("latest.cost.avg_net_price.private", "NPT4_PRIV"),
        ),
    ),
    "graduation_rate": About(
        "Percent",
        f"{FIRST_TIME.capitalize()} who finished at the same college within 150 "
        "percent of the normal time: 6 years for a bachelor's degree, 3 for an "
        "associate's. It leaves out part-time and transfer students, and those who "
        "finish elsewhere count as not finishing. Its year is the one they started.",
        (
            Source(
                "latest.completion.completion_rate_4yr_150nt",
                "C150_4",
                "latest.completion.completion_cohort_4yr_150nt",
            ),
            Source(
                "latest.completion.completion_rate_less_than_4yr_150nt",
                "C150_L4",
                "latest.completion.completion_cohort_less_than_4yr_150nt",
            ),
        ),
    ),
    "award_rate_8_years": About(
        "Percent",
        "All entering undergraduates, part-time and transfer students included, who "
        "got a degree or certificate from the college within 8 years. Its year is the "
        "one they started.",
        (
            Source(
                "latest.completion.outcome_percentage.all_students.8yr.award",
                "OMAWDP8_ALL",
            ),
        ),
    ),
    "pell_grant_rate": About(
        "Percent",
        "Undergraduates with a federal Pell grant, which is for low incomes.",
        (Source("latest.aid.pell_grant_rate", "PCTPELL"),),
    ),
    "federal_loan_rate": About(
        "Percent",
        "Undergraduates who took a federal student loan that year.",
        (Source("latest.aid.federal_loan_rate", "PCTFLOAN"),),
    ),
    "median_debt_of_graduates": About(
        "Dollars",
        "Federal loans taken at the college by undergraduates who finished and had "
        "borrowed. It leaves out graduates without loans, private loans and Parent PLUS "
        "loans.",
        (
            Source(
                "latest.aid.median_debt_suppressed.completers.overall",
                "GRAD_DEBT_MDN_SUPP",
                "latest.aid.median_debt.number.completers",
            ),
        ),
        whole_university=True,
    ),
    "earnings_4_years_after_completing": About(
        "Dollars per year",
        "Median earnings of graduates who got federal aid, work and are not studying, "
        "4 years after finishing.",
        (
            Source(
                "latest.earnings.4_yrs_after_completion.median",
                "MD_EARN_WNE_4YR",
                "latest.earnings.4_yrs_after_completion.working_not_enrolled.overall_count",
            ),
        ),
        whole_university=True,
    ),
    "earnings_10_years_after_entry": About(
        "Dollars per year",
        "Median earnings of students who got federal aid, work and are not studying, "
        "10 years after they started, whether they finished or not.",
        (
            Source(
                "latest.earnings.10_yrs_after_entry.median",
                "MD_EARN_WNE_P10",
                "latest.earnings.10_yrs_after_entry.working_not_enrolled.overall",
            ),
        ),
        whole_university=True,
    ),
}
PROGRAM_TUITION = ABOUT["tuition_program"].sources[0].field
OPEN_ADMISSION = "school.open_admissions_policy"
SCHOOL_FIELDS = (
    "id",
    "ope6_id",
    "school.name",
    "school.alias",
    "school.city",
    "school.state",
    "school.main_campus",
    "school.branches",
    "school.ownership",
    "school.operating",
    "school.degrees_awarded.predominant",
    "school.degrees_awarded.highest",
    OPEN_ADMISSION,
)

NO_FIGURE = "Withheld for privacy, or not reported: not a zero."
# https://collegescorecard.ed.gov/files/GraduateStudentsEarningsErrata.pdf, 2026-10-15.
# It is about this group of students, and goes when the department measures the next.
ERRATUM_COHORT = "AY2017-18, AY2018-19"
ERRATUM = (
    "Earnings 4 years after completing include, by mistake, some graduate students of "
    "colleges that give graduate degrees. The department finds the effect small in most "
    "(https://collegescorecard.ed.gov/files/GraduateStudentsEarningsErrata.pdf)."
)
