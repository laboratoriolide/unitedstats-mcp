from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class Observation(BaseModel):
    period: str = Field(
        description="Such as '2026-10', '2026-Q3' or '2025'. For a week, its day."
    )
    value: float | None = Field(
        description="Null where EIA has no figure or withholds it. It is not zero."
    )


class EnergySeries(BaseModel):
    place: str
    category: str | None = Field(
        description="The kind of customer, fuel, sector or oil. Null if there is one."
    )
    observations: list[Observation]


class EnergyResult(BaseModel):
    measure: str
    title: str
    units: str
    frequency: str
    series: list[EnergySeries]
    citation: str
    warnings: list[str]
    provenance: Provenance


class Route(BaseModel):
    route: str = Field(description="Pass it as `route` to see what it holds.")
    name: str
    description: str


class Choice(BaseModel):
    id: str
    name: str


class Column(BaseModel):
    id: str
    name: str
    units: str


class RouteResult(BaseModel):
    route: str
    name: str
    description: str
    routes: list[Route] = Field(description="The parts it is divided into.")
    columns: list[Column] = Field(description="The figures it has. Empty if divided.")
    facets: list[Choice] = Field(description="What its figures can be filtered by.")
    frequencies: list[str]
    first_period: str | None
    last_period: str | None
    page: str = Field(description="Where a person can see its figures, without a key.")
    warnings: list[str]
    provenance: Provenance
