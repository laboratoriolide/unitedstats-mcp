from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class DifferenceTest(BaseModel):
    difference: float = Field(description="Second estimate minus the first.")
    margin_of_error: float = Field(
        description="Of the difference, at `confidence_level`."
    )
    percent_change: float | None = Field(
        description="Difference over the first estimate. Null if that is zero."
    )
    z_score: float
    confidence_level: int
    significant: bool
    conclusion: str
    formula: str
    notes: list[str]
    method: str


class ChangeInput(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=200,
        description="The place or item, such as 'Texas' or 'Eggs'.",
    )
    first: float | None = Field(
        default=None,
        description="The figure for `first_period`. Null if it is not published.",
    )
    last: float | None = Field(
        default=None,
        description="The figure for `last_period`. Null if it is not published.",
    )
    first_margin_of_error: float | None = Field(
        default=None,
        description="0 for an estimate the agency says has no sampling error.",
    )
    last_margin_of_error: float | None = None


class ChangedFigure(BaseModel):
    rank: int | None = Field(default=None, description="Tied figures share it.")
    tied: bool | None = Field(
        default=None, description="Whether another figure has the same rank."
    )
    name: str
    first: float | None
    first_margin_of_error: float | None
    last: float | None
    last_margin_of_error: float | None
    change: float | None = Field(
        default=None, description="Last minus first, in `change_unit`."
    )
    change_margin_of_error: float | None = Field(
        default=None, description="In `change_unit`, at `confidence_level`."
    )
    percent_change: float | None = Field(
        default=None, description="Null for rates in percent, or see `note`."
    )
    percent_change_margin_of_error: float | None = Field(
        default=None, description="At `confidence_level`."
    )
    annual_growth_percent: float | None = Field(
        default=None,
        description="Compound average per year. Under one year apart, an annual rate.",
    )
    significant: bool | None = Field(
        default=None, description="Null if there was nothing to test."
    )
    conclusion: str | None = Field(default=None, description="Of the test.")
    note: str | None = Field(default=None, description="Why something is missing.")


class ChangeResult(BaseModel):
    unit: str
    change_unit: str
    first_period: str | None
    last_period: str
    years: float | None = Field(
        description="From one period to the other. Null if they are not alike."
    )
    confidence_level: int
    ranked_by: str | None
    total: int = Field(description="How many figures were given.")
    figures: list[ChangedFigure]
    formula: str
    notes: list[str]
    warnings: list[str]
    method: str | None = Field(description="Of the significance test, if one was run.")


class AdjustedFigure(BaseModel):
    period: str
    published: float = Field(description="As the agency prints it, in `units`.")
    margin_of_error: float | None = Field(
        default=None, description="Of `published`, at the 90 percent level."
    )
    preliminary: bool = False
    price_index: float | None = Field(
        default=None, description="The index for `price_months`."
    )
    price_months: str | None = None
    real: float | None = Field(
        default=None, description="In dollars of `dollars_of`, in `units`."
    )
    real_margin_of_error: float | None = None
    population: int | None = None
    population_year: int | None = Field(
        default=None, description="The population is the one on July 1 of this year."
    )
    per_person: float | None = Field(default=None, description="In `per_person_units`.")


class PriceIndex(BaseModel):
    name: str
    series_id: str
    seasonally_adjusted: bool
    dollars_of: str = Field(description="The period whose prices the result is in.")
    value: float = Field(description="The index for that period.")


class Change(BaseModel):
    first: str
    last: str
    published_percent: float | None
    real_percent: float | None = None
    prices_percent: float | None = None
    per_person_percent: float | None = None


class AdjustedResult(BaseModel):
    source: str
    series_id: str
    title: str | None
    place: str | None
    units: str | None
    per_person_units: str | None = None
    population_vintage: int | None = Field(
        default=None, description="Pass it as `vintage` to reproduce_code."
    )
    price_index: PriceIndex | None = None
    figures: list[AdjustedFigure] = Field(description="Oldest first.")
    change: Change | None = Field(description="From the first figure to the last.")
    formula: str
    notes: list[str]
    warnings: list[str]
    citations: list[str] = Field(description="One for every input.")
    provenance: list[Provenance]


class SurveyEstimate(BaseModel):
    estimate: float
    margin_of_error: float | None = Field(
        description="At the 90 percent level. Null when an input has none."
    )


class SurveyInput(SurveyEstimate):
    variable: str
    label: str
    geography: str
    geo_id: str


class CombinedEstimate(BaseModel):
    dataset: str
    period: str
    total: SurveyEstimate = Field(description="The sum of `variables`.")
    divided_by: SurveyEstimate | None = Field(description="The sum of `of_variables`.")
    ratio: SurveyEstimate | None = Field(
        description="`total` over `divided_by`. Times 100 it is a percent."
    )
    confidence_level: int
    formula: str
    method: str
    inputs: list[SurveyInput]
    of_inputs: list[SurveyInput]
    notes: list[str]
    warnings: list[str]
    citations: list[str]
    provenance: list[Provenance]
