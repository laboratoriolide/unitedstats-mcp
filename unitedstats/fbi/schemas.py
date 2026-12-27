from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance
from unitedstats.fbi.constants import Crime


class Month(BaseModel):
    month: str
    offenses: int | None = Field(
        description="Offenses reported to police. Null if no agency sent a report, "
        "which is not zero."
    )
    rate: float | None = Field(
        description="Per 100,000 people covered, for this month alone, as the FBI "
        "gives it."
    )
    clearances: int | None = Field(
        description="Offenses solved in the month: by an arrest, or by exceptional "
        "means such as the death of the offender."
    )
    covered_population: int | None = Field(
        description="People served by the agencies that reported this month."
    )
    coverage_percent: float | None = Field(
        description="covered_population as a percent of the people of the place."
    )
    low_coverage: bool = Field(
        description="Many agencies did not report, or not yet. Do not present the count "
        "as the crime of the whole place, or compare it with other months."
    )
    uneven_year: bool = Field(
        default=False,
        description="December of this year stands so far above the other months that "
        "some agencies seem to have sent the whole year as one report, which the FBI "
        "counts in December. Every month of the year misleads: December is far too "
        "high, the others too low, and coverage_percent does not show it.",
    )


class ReportedCrimeResult(BaseModel):
    crime: Crime
    title: str
    place: str = Field(description="As the FBI names it.")
    months: list[Month] = Field(description="The newest first.")
    share_solved: float | None = Field(
        description="Clearances as a percent of offenses, over all the months above "
        "without low_coverage or uneven_year. UnitedStats computes it. Null if there "
        "are none."
    )
    updated: str | None = Field(description="When the FBI last updated the data.")
    citation: str
    warnings: list[str]
    provenance: Provenance


class Agency(BaseModel):
    ori: str = Field(description="The code to pass as `agency`.")
    name: str
    kind: str | None = Field(description="City, County, State Police, University...")
    counties: str | None
    nibrs_since: str | None = Field(
        description="When it began to report in the system the FBI uses since 2021. "
        "Null if it had not."
    )


class AgencySearchResult(BaseModel):
    state: str
    total: int = Field(description="Agencies that match, listed or not.")
    agencies: list[Agency]
    warnings: list[str]
    provenance: Provenance
