from typing import Literal

from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance

Compared = Literal[
    "federal", "above", "equal", "below", "no state law", "special rates"
]
TipRule = Literal["full minimum before tips", "above federal", "same as federal"]

EFFECTIVE = (
    "The day the Division gives these rates for, which can be one to come. Those that "
    "did not change that day began earlier. None if its pages do not settle it."
)


class WageRow(BaseModel):
    place: str
    code: str
    rate: float | None = Field(
        description="Dollars per hour under the place's own law. None if it has no "
        "minimum wage law, or has special rates by industry."
    )
    applies_to: str | None = Field(
        description="Region or employers of this rate, if it is not for all."
    )
    compared_with_federal: Compared
    rate_with_federal: float | None = Field(
        description="Dollars per hour that an employer under both the state and the "
        "federal law must pay: the higher of the two. None where the federal rate "
        "does not apply."
    )


class PlaceNote(BaseModel):
    place: str
    notes: list[str] = Field(description="What the page says, overtime left out.")


class CurrentResult(BaseModel):
    federal_rate: float = Field(description="Dollars per hour.")
    rows: list[WageRow] = Field(
        description="The federal rate, then the places in the order asked. All states: "
        "the highest rate first. A place with several rates has a row for each."
    )
    notes: list[PlaceNote]
    effective_date: str | None = Field(description=EFFECTIVE)
    page_updated: str = Field(description="When the Division last updated its page.")
    citation: str
    warnings: list[str]
    provenance: list[Provenance]


class FederalChange(BaseModel):
    effective_date: str
    rate: float | None = Field(
        description="Dollars per hour for workers covered since the 1938 law, the "
        "headline rate. None if only the rate of other groups changed that day."
    )
    other_groups: str | None = Field(
        description="Rates of workers covered by later amendments, where different."
    )


class HistoryRow(BaseModel):
    place: str
    year: int
    lowest: float | None = Field(description="Dollars. None: no rate for that year.")
    highest: float | None = Field(
        description="The same as lowest, unless the page gives two rates or a range."
    )
    per: Literal["hour", "day", "week"] | None
    printed: str = Field(
        description="As on the page: '...' is no state minimum wage, 'NA' not "
        "available. Letters are explained in `codes`."
    )
    federal_rate: float = Field(description="Dollars per hour, the higher if two.")


class HistoryResult(BaseModel):
    federal_changes: list[FederalChange] = Field(description="Oldest first.")
    rows: list[HistoryRow] = Field(description="By place, newest year first.")
    codes: dict[str, str]
    page_updated: str | None = Field(description="Of the page with the states.")
    citation: str
    warnings: list[str]
    provenance: list[Provenance]


class TippedRow(BaseModel):
    place: str
    code: str
    applies_to: str | None = Field(description="Jobs, region or employers, if not all.")
    rule: TipRule = Field(description="How the cash wage compares with the federal.")
    cash_wage: float | None = Field(
        description="Least dollars per hour the employer pays before tips."
    )
    max_tip_credit: float | None = Field(
        description="Most dollars of tips that count toward the minimum. None if none."
    )
    combined_rate: float | None = Field(
        description="Dollars per hour that cash and tips must reach together."
    )
    tipped_means: str | None = Field(
        description="Monthly tips from which a worker counts as tipped."
    )


class TippedResult(BaseModel):
    rows: list[TippedRow] = Field(description="The federal rule, then the places.")
    notes: list[PlaceNote]
    effective_date: str | None = Field(description=EFFECTIVE)
    page_updated: str
    citation: str
    warnings: list[str]
    provenance: list[Provenance]
