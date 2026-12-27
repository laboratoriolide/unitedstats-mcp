from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class Observation(BaseModel):
    period: str = Field(description="Such as '2026-10' or '2025'. For a week, its day.")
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
    edition: str = Field(
        description="The day of EIA's file. Two days if the years are in two files."
    )
    preliminary_from: str | None = Field(
        description="From this period on, EIA calls its figures preliminary."
    )
    citation: str
    warnings: list[str]
    provenance: Provenance
