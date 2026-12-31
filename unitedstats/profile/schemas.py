from typing import Any, Literal

from pydantic import BaseModel, Field

from unitedstats.census.schemas import ProductTrade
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


class CountryFigure(BaseModel):
    name: str
    label: str
    units: str
    period: str
    months: str | None = Field(
        default=None, description="What the year covers, if it is not complete."
    )
    value: float
    margin_of_error: float | None = Field(
        default=None, description="At the 90 percent level. Null if it is not a survey."
    )
    notes: list[str]
    citation: str
    check: dict[str, Any] = Field(
        description="Pass these with the value and the period to check_answer."
    )
    tool: str = Field(description="It has more on this. reproduce_code takes it too.")
    arguments: dict[str, Any]


class CountryProducts(BaseModel):
    flow: Literal["imports", "exports"]
    period: str
    months: str | None
    products: list[ProductTrade] = Field(description="The largest, by value.")
    citation: str
    tool: str
    arguments: dict[str, Any]


class StatePeople(BaseModel):
    state: str
    people: int
    margin_of_error: float | None = Field(description="At the 90 percent level.")


class CountryStates(BaseModel):
    label: str
    period: str
    states: list[StatePeople] = Field(description="The largest estimates first.")
    note: str
    citation: str
    tool: str
    arguments: dict[str, Any]


class CountryProfile(BaseModel):
    country: str
    figures: list[CountryFigure] = Field(
        description="Trade in goods, duties on imports, and people in the United States."
    )
    products: list[CountryProducts]
    states: CountryStates | None = Field(description="Where the people live.")
    missing: list[Missing] = Field(
        description="What could not be given now, and why. Tell the person."
    )
    elsewhere: list[str] = Field(description="What is not here, and where to get it.")
    warnings: list[str]
    provenance: list[Provenance] = Field(description="One for each file or request.")
