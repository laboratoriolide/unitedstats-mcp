from typing import Literal

from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class LineInfo(BaseModel):
    line: int
    label: str
    units: str | None = Field(
        description="Null for state tables, whose figures come with their unit."
    )


class TableInfo(BaseModel):
    table: str
    title: str
    covers: Literal["nation", "states"]


class TableSearch(BaseModel):
    matches: list[TableInfo] = Field(description="Best match first.")
    lines: list[LineInfo] = Field(
        description="The lines of `table`, in its order. A line such as 'Goods' belongs "
        "to the heading above it."
    )
    note: str
    provenance: Provenance | None = Field(
        description="Null for a search, which reads a list of titles in this server."
    )


class Observation(BaseModel):
    period: str = Field(description="'2026-11', '2026-Q3' or '2026'.")
    value: float | None
    missing: str | None = Field(
        default=None, description="Why there is no value. It is not zero."
    )


class StateObservation(Observation):
    percent_change: float | None = Field(
        default=None,
        description="Change from the period before, computed by UnitedStats from BEA's "
        "values. It is not an annual rate.",
    )


class NationalSeries(BaseModel):
    line: int
    label: str
    units: str
    series_code: str
    observations: list[Observation] = Field(description="Newest first.")


class NationalResult(BaseModel):
    table: str
    title: str
    frequency: Literal["annual", "quarterly", "monthly"]
    last_revised: str | None = Field(
        description="BEA's date for the table. It tells which estimate this is."
    )
    series: list[NationalSeries]
    notes: list[str] = Field(description="BEA's own notes.")
    citation: str
    warnings: list[str]
    provenance: Provenance


class Area(BaseModel):
    area: str
    observations: list[StateObservation] = Field(description="Newest first.")


class StateResult(BaseModel):
    table: str
    title: str
    line: int
    label: str
    units: str
    last_updated: str | None = Field(description="In BEA's words.")
    areas: list[Area] = Field(
        description="In the order asked for. For all: the United States, then the states "
        "and the District of Columbia from the highest to the lowest newest value."
    )
    notes: list[str] = Field(description="BEA's own notes.")
    citation: str
    warnings: list[str]
    provenance: Provenance
