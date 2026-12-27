from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance
from unitedstats.fbi.constants import Crime, YearlyCrime

RATE = (
    "Offenses per 100,000 people. UnitedStats computes it from the two figures of the "
    "FBI, and rounds it as the FBI does."
)


class CrimeYear(BaseModel):
    year: int
    offenses: int | None = Field(
        description="Crimes known to police. The FBI estimates those of the agencies "
        "that did not report. Null if the FBI does not give it, which is not zero."
    )
    rate: float | None = Field(description=RATE)
    population: int | None
    not_comparable: bool = Field(
        default=False,
        description="The FBI says that this year cannot be compared with others, "
        "because too few agencies reported. Do not use it in a trend.",
    )


class AgencyNote(BaseModel):
    years: str = Field(description="The years above it is about, such as '2005-2012'.")
    text: str = Field(description="As the FBI wrote it.")


class YearlyCrimeResult(BaseModel):
    crime: YearlyCrime
    title: str
    place: str
    years: list[CrimeYear] = Field(description="The newest first.")
    fbi_notes: list[AgencyNote] = Field(
        description="What the FBI says about some of these years. Pass it on with them."
    )
    citation: str
    warnings: list[str]
    provenance: list[Provenance] = Field(description="One for each file.")


class CityCrime(BaseModel):
    year: int
    crime: YearlyCrime
    title: str
    offenses: int | None = Field(
        description="As the police of the city reported them, with nothing estimated. "
        "Null if the FBI does not give it, which is not zero."
    )
    rate: float | None = Field(description=RATE)
    population: int | None = Field(description="People the agency serves.")


class CityCrimeResult(BaseModel):
    city: str = Field(description="The city or its police, as the FBI names it.")
    state: str
    rows: list[CityCrime] = Field(description="The newest year first.")
    fbi_notes: list[AgencyNote] = Field(
        description="What the FBI says about these figures. Pass it on with them."
    )
    citation: str
    warnings: list[str]
    provenance: list[Provenance] = Field(description="One for each year's file.")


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
