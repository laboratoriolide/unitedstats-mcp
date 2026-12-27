from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance

WEEK = "The Saturday the week ends on, such as '2026-12-12'."
ADVANCE = "Columns with an advance figure, which the next release revises."


class NationWeek(BaseModel):
    """A week of the nation, seasonally adjusted."""

    week_ending: str = Field(description=WEEK)
    initial_claims: int = Field(description="New claims filed in the week.")
    initial_claims_4_week_average: int
    insured_unemployment: int | None = Field(
        description="Weeks of benefits claimed. The news calls it continuing claims. "
        "Null in the newest week: it comes out a week after the initial claims."
    )
    insured_unemployment_4_week_average: int | None
    insured_unemployment_rate: float | None = Field(
        description="Insured unemployment as a percent of covered jobs."
    )
    advance: list[str] = Field(description=ADVANCE)


class NationUnadjusted(BaseModel):
    """A week of the nation, not seasonally adjusted."""

    week_ending: str = Field(description=WEEK)
    initial_claims: int | None
    insured_unemployment: int | None
    insured_unemployment_rate: float | None


class StateClaims(BaseModel):
    """A week of a state, not seasonally adjusted."""

    state: str
    week_ending: str = Field(description=WEEK)
    initial_claims: int | None
    insured_unemployment: int | None
    insured_unemployment_rate: float | None = Field(
        description="Percent of covered jobs. Not published for an advance figure."
    )
    advance: list[str] = Field(description=ADVANCE)
    estimated: list[str] = Field(
        description="Columns that the release marks as an estimate by the state or DOL."
    )


class WeeklyClaimsResult(BaseModel):
    release_date: str | None = Field(
        description="Date of the news release that was read. None if it could not be."
    )
    newest_week: str = Field(description="The newest week in the release or the file.")
    nation: list[NationWeek] = Field(
        description="Seasonally adjusted, newest first. Empty when states are asked for."
    )
    nation_unadjusted: list[NationUnadjusted] = Field(
        description="The few weeks that the release gives without seasonal adjustment. "
        "Never put them in one series with `nation`."
    )
    states: list[StateClaims] = Field(
        description="Not seasonally adjusted. Newest first; within a week, most initial "
        "claims first, or in the order of rank_by."
    )
    citation: str
    warnings: list[str]
    provenance: list[Provenance]
