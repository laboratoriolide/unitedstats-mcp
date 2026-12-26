from fastmcp.tools import tool

from unitedstats.nyfed import debt
from unitedstats.nyfed.debt_constants import HouseholdMeasure, StateMeasure
from unitedstats.nyfed.debt_schemas import HouseholdDebtResult, StateDebtResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def nyfed_get_household_debt(
    measure: HouseholdMeasure = "balance",
    start: str | None = None,
    end: str | None = None,
) -> HouseholdDebtResult:
    """Get U.S. household debt and delinquency by quarter since 2003, by kind of loan.

    From the New York Fed's Quarterly Report on Household Debt and Credit, which reads
    credit reports: mortgages, home equity lines, auto loans, credit cards, student
    loans and other. `balance` is what people owe. `seriously_delinquent` is the share
    of it 90+ days late now, and `delinquent` the share 30+ days late, for all loans
    together. `new_delinquent` and `new_seriously_delinquent` are what became late in
    the last four quarters. Quarters are like '2026-Q3'; without them you get the
    newest five.
    Keywords: total household debt, mortgage debt, HELOC, credit card debt, student
    debt, car loans, missed payments, past due, default, behind on payments.
    """
    return await debt.get_household_debt(measure, start, end)


@tool(annotations=READ_ONLY)
async def nyfed_get_state_debt(
    measure: StateMeasure = "debt_per_person",
    states: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> StateDebtResult:
    """Get household debt per person and delinquency in eleven states, by quarter.

    From the same New York Fed report. It has only Arizona, California, Florida,
    Illinois, Michigan, Nevada, New Jersey, New York, Ohio, Pennsylvania and Texas, with
    the United States to compare, and all loans together, except for
    `mortgage_seriously_delinquent`. Debt is per person with a credit report. Without
    `states` you get all of them, for the newest quarter.
    Keywords: household debt by state, missed payments, past due, mortgage delinquency.
    """
    return await debt.get_state_debt(measure, states, start, end)
