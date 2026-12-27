from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class HouseholdDebtRow(BaseModel):
    """One quarter. Null where the New York Fed publishes no figure."""

    period: str = Field(description="Quarter, such as '2026-Q3'.")
    total: float | None
    mortgage: float | None = Field(
        default=None, description="First mortgages and home equity installment loans."
    )
    home_equity_line: float | None = Field(
        default=None, description="Home equity lines of credit (HELOC)."
    )
    auto_loan: float | None = Field(default=None, description="With leases.")
    credit_card: float | None = Field(default=None, description="Bank cards.")
    student_loan: float | None = Field(
        default=None, description="Federal and private ones."
    )
    other: float | None = Field(
        default=None, description="Store cards, personal and other consumer loans."
    )


class HouseholdDebtResult(BaseModel):
    measure: str
    units: str
    definition: str
    rows: list[HouseholdDebtRow] = Field(description="Newest first.")
    citation: str
    warnings: list[str]
    provenance: Provenance


class StateDebtRow(BaseModel):
    period: str
    state: str
    value: float | None


class StateDebtResult(BaseModel):
    measure: str
    units: str
    definition: str
    rows: list[StateDebtRow] = Field(
        description="Newest first; within a quarter, the highest value first."
    )
    citation: str
    warnings: list[str]
    provenance: Provenance
