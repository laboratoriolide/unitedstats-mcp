from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class SeriesInfo(BaseModel):
    series_name: str
    title: str
    units: str
    frequency: str
    seasonally_adjusted: bool | None = Field(
        description="Null for annual series, market interest rates and exchange rates."
    )
    first_period: str
    last_period: str


class SearchResult(BaseModel):
    matches: list[SeriesInfo]
    note: str


class Observation(BaseModel):
    period: str = Field(
        description="'2026-11', '2026-Q3' or '2026'. A daily or weekly rate has a date; a "
        "week is dated on its last day."
    )
    value: float


class SeriesData(SeriesInfo):
    observations: list[Observation] = Field(description="Newest first.")
    citation: str


class DataResult(BaseModel):
    series: list[SeriesData]
    warnings: list[str]
    provenance: Provenance


class WealthPoint(BaseModel):
    period: str = Field(description="'2026-Q3'.")
    level: int
    share: float


class WealthGroup(BaseModel):
    group: str
    combined: bool = Field(
        description="True if this server added up the Board's groups to make it."
    )
    households: int = Field(description="In the newest quarter returned.")
    minimum_wealth: int | None = Field(
        description="Only by wealth: the least net worth of a household in the group, "
        "in dollars, in the survey quarter `minimum_wealth_period`."
    )
    minimum_wealth_period: str | None
    observations: list[WealthPoint] = Field(description="Newest first.")


class WealthResult(BaseModel):
    by: str
    component: str = Field(description="What is divided, in the Board's words.")
    level_units: str
    share_units: str
    groups: list[WealthGroup]
    warnings: list[str]
    citation: str
    provenance: Provenance
