from typing import Any, Literal

from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance

Kind = Literal["line", "bar"]


class ChartResult(BaseModel):
    chart: Literal["line", "one panel for each series", "ranked bars"]
    figure: str = Field(description="Which figure of the answer is drawn.")
    other_figures: list[str] = Field(
        description="What else the answer has. Pass one as `figure` to draw it."
    )
    spec: dict[str, Any] = Field(
        description="The Vega-Lite chart, whole, with its data. Do not change it."
    )
    notes: list[str] = Field(description="What the chart leaves out or marks.")
    citations: list[str]
    warnings: list[str] = Field(description="Of the data tool. Give them too.")
    provenance: list[Provenance]
