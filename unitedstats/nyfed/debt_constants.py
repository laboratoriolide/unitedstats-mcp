"""Names, units and warnings of the Quarterly Report on Household Debt and Credit.

The sheets and labels were read in the data files for the first three quarters of 2026,
and the warnings in the reports they name, on 2026-12-25.
"""

from typing import Literal, NamedTuple

SITE = "https://www.newyorkfed.org"
PAGE = f"{SITE}/microeconomics/hhdc"
# The part of that page that links to the newest report and its data file.
LINKS_PAGE = f"{SITE}/householdcredit/hhdc-iframe"
# The link has no ending; the archived copies of the file end in .xlsx.
FILE_LINK = r'href="([^"]*/HHD_C_Report_(\d{4})Q([1-4])[^"]*)"'
FIRST_YEAR = 2003
DEFAULT_QUARTERS = 5
CACHE_SECONDS = 6 * 60 * 60

HouseholdMeasure = Literal[
    "balance",
    "delinquent",
    "seriously_delinquent",
    "new_delinquent",
    "new_seriously_delinquent",
]
StateMeasure = Literal[
    "debt_per_person",
    "seriously_delinquent",
    "mortgage_seriously_delinquent",
    "new_delinquent",
    "new_seriously_delinquent",
]


class Measure(NamedTuple):
    # The title in the first cell of the sheet, without its asterisks. Sheets are named
    # after pages of the report, which can move.
    sheet: str
    units: str
    definition: str


STATUS_SHEET = "Total Balance by Delinquency Status"
SERIOUS_SHEET = "Percent of Balance 90+ Days Delinquent by Loan Type"
# The columns of STATUS_SHEET for late balances, then those 90 or more days late.
LATE = (
    "30 days late",
    "60 days late",
    "90 days late",
    "120+ days late",
    "severely derogatory",
)
SERIOUS = LATE[2:]

PERCENT = "Percent of balance"
FLOW = (
    " in the last four quarters, as a percent of the balance that was not. It is a flow: "
    "not the share that is late now."
)
HOUSEHOLD: dict[HouseholdMeasure, Measure] = {
    "balance": Measure(
        "Total Debt Balance and Its Composition",
        "Trillions of U.S. dollars",
        "What people owe at the end of the quarter, without accounts in bankruptcy.",
    ),
    "delinquent": Measure(
        STATUS_SHEET,
        PERCENT,
        "Share of the balance 30 or more days late, or severely derogatory (with a "
        "repossession, a foreclosure or a charge-off). Added up by UnitedStats from the "
        "report's categories. The file has it for all loans together only.",
    ),
    "seriously_delinquent": Measure(
        SERIOUS_SHEET,
        PERCENT,
        "Share of the balance 90 or more days late, or severely derogatory (with a "
        "repossession, a foreclosure or a charge-off). The share of all loans is added "
        "up by UnitedStats from the balance by delinquency status.",
    ),
    "new_delinquent": Measure(
        "New Delinquent Balances by Loan Type",
        PERCENT,
        f"Balance that became 30 or more days late{FLOW}",
    ),
    "new_seriously_delinquent": Measure(
        "New Seriously Delinquent Balances by Loan Type",
        PERCENT,
        f"Balance that became 90 or more days late{FLOW}",
    ),
}
FLOWS = ("new_delinquent", "new_seriously_delinquent")
BY_STATE: dict[StateMeasure, Measure] = {
    "debt_per_person": Measure(
        "Total Debt Balance per Capita by State",
        "Thousands of U.S. dollars per person with a credit report",
        "Total debt divided by the people who have a credit report, not by the whole "
        "population or by households.",
    ),
    "seriously_delinquent": Measure(
        "Percent of Balance 90+ Days Late by State",
        PERCENT,
        "Share of the balance of all loans 90 or more days late.",
    ),
    "mortgage_seriously_delinquent": Measure(
        "Percent of Mortgage Debt 90+ Days Late by State",
        "Percent of mortgage balance",
        "Share of the mortgage balance 90 or more days late.",
    ),
    "new_delinquent": Measure(
        "Quarterly Transition Rates into 30+ Days Late by State",
        PERCENT,
        f"Balance of all loans that became 30 or more days late{FLOW}",
    ),
    "new_seriously_delinquent": Measure(
        "Quarterly Transition Rates into 90+ Days Late by State",
        PERCENT,
        f"Balance of all loans that became 90 or more days late{FLOW}",
    ),
}

# What each sheet calls a column, in lower case -> its name in the result.
LOAN_COLUMNS = {
    "total": "total",
    "all": "total",
    "mortgage": "mortgage",
    "he revolving": "home_equity_line",
    "heloc": "home_equity_line",
    "auto loan": "auto_loan",
    "auto": "auto_loan",
    "credit card": "credit_card",
    "cc": "credit_card",
    "student loan": "student_loan",
    "other": "other",
}
LOANS = tuple(dict.fromkeys(LOAN_COLUMNS.values()))
NATION = "United States"
# The only states in the file. The sheets call the nation ALL or US.
STATES = {
    "AZ": "Arizona",
    "CA": "California",
    "FL": "Florida",
    "IL": "Illinois",
    "MI": "Michigan",
    "NJ": "New Jersey",
    "NV": "Nevada",
    "NY": "New York",
    "OH": "Ohio",
    "PA": "Pennsylvania",
    "TX": "Texas",
}
PLACES = STATES | {"US": NATION, "ALL": NATION}

# Data dictionary of the report for 2026-Q3.
SAMPLE = (
    "The figures come from a sample of credit reports. They leave out people without a "
    "credit report, medical and business debt, and accounts the lender stopped reporting. "
    "The New York Fed publishes no margin of error, and at times revises a past quarter."
)
NOMINAL = (
    "Balances are in dollars of each quarter, not adjusted for inflation: "
    "calc_real_values does that. The report mentions no seasonal adjustment, so compare "
    "with the same quarter of another year."
)
OTHER_SOURCE = (
    "The Federal Reserve Board's G.19 (frb_get_series) also has credit card, student and "
    "auto loans, from other sources and without mortgages. Its figures differ from these: "
    "name the source, and do not mix the two in a sum or a change."
)
# Student Loans section of the reports for 2020-Q2, 2024-Q3 and 2025-Q1.
PAUSED = (
    "Lenders did not report missed payments on federal student loans to the credit "
    "bureaus from 2020-Q2 to 2024-Q4, and those payments appear from 2025-Q1. So the "
    "delinquency of student loans, and of all loans together, is too low in those "
    "quarters. The jump in 2025-Q1 comes from the reporting: do not call it a sudden "
    "rise in people who stopped paying."
)
PAUSED_FROM, PAUSED_TO = "2020-Q2", "2025-Q1"
PAUSED_FLOWS = (
    "This measure adds up four quarters, so late payments that reappeared in 2025-Q1 "
    "keep it high until 2025-Q4, and its fall in 2026-Q1 is in part their leaving it."
)
PAUSED_FLOWS_TO = "2025-Q4"
# Reports for 2026-Q2 and 2026-Q3.
MORTGAGE_GAP = (
    "Mortgages in 2026-Q2 are too low, because some were not reported while they passed "
    "from one servicer to another. The report for 2026-Q3 says that about half of the "
    "$257 billion rise in mortgages that quarter is their return."
)
MORTGAGE_GAP_IN = ("2026-Q2", "2026-Q3")
EARLY_STUDENT_LOANS = (
    "Student loans may be undercounted, mostly in 2003 and 2004, because servicers were "
    "late to report them."
)
NO_EARLY_STUDENT_LOANS = (
    "New late payments on student loans start in 2004: the New York Fed leaves out "
    "earlier ones because they were reported unevenly."
)
STATE_NATION = (
    "The share 90+ days late that this sheet gives for the United States differs in some "
    "quarters from the report's main one. For the nation use nyfed_get_household_debt."
)
