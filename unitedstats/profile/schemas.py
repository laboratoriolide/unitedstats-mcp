from typing import Any, Literal

from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance

Verdict = Literal["above", "below", "no clear difference", "not compared"]


class Estimate(BaseModel):
    value: float
    margin_of_error: float | None = Field(
        default=None, description="At the figure's confidence_level."
    )
    low: float | None = Field(
        default=None, description="Of the interval, where the agency gives one."
    )
    high: float | None = None


class Figure(BaseModel):
    name: str
    label: str
    units: str
    period: str
    place: Estimate
    reference: Estimate | None = Field(
        description="The figure to set beside it, for the same period. Null if the "
        "agency has none."
    )
    reference_is: str | None = Field(
        description="What `reference` is for. Say it when it is not the United States."
    )
    confidence_level: int | None = Field(
        description="Of the margins or intervals, in percent. Null without them."
    )
    comparison: Verdict = Field(
        description="The place against the reference. Say that it is above or below "
        "only if this says so."
    )
    why: str = Field(description="What the comparison rests on, or why there is none.")
    notes: list[str]
    citation: str
    check: dict[str, Any] = Field(
        description="Pass these with the value and the period to check_answer."
    )
    tool: str = Field(description="It has more on this. reproduce_code takes it too.")
    arguments: dict[str, Any]


class Missing(BaseModel):
    label: str
    reason: str


class PlaceProfile(BaseModel):
    place: str
    level: Literal["state", "county"]
    geo_id: str
    figures: list[Figure]
    missing: list[Missing] = Field(
        description="Figures that could not be given now, and why. Tell the person."
    )
    elsewhere: list[str] = Field(description="What is not here, and where to get it.")
    warnings: list[str]
    provenance: list[Provenance] = Field(description="One for each file or request.")
