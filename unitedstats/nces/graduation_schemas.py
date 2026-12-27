from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance


class GraduationRate(BaseModel):
    place: str
    group: str
    school_year: str = Field(
        description="It starts in the fall and ends in the spring."
    )
    value: float | None = Field(
        description="Percent of students. A whole number is one rounded to protect "
        "privacy. Null if there is no figure: `bound` or `note` says why. Never zero."
    )
    published_as: int | None = Field(
        description="The whole number NCES prints. Report this one."
    )
    bound: str | None = Field(
        default=None,
        description="All that NCES tells of a small group, such as 'at least 90 "
        "percent'. Report it in these words, never as the figure itself.",
    )
    note: str | None = Field(
        default=None, description="Why there is no figure, or NCES's footnote to it."
    )


class GraduationResult(BaseModel):
    measure: str
    units: str
    newest_school_year: str = Field(description="The last one NCES has by state.")
    rows: list[GraduationRate] = Field(
        description="Place by place: all students, newest year first, then the groups."
    )
    citation: str
    warnings: list[str]
    provenance: Provenance


class GraduationStates(BaseModel):
    measure: str
    units: str
    group: str
    school_year: str
    newest_school_year: str
    nation: GraduationRate
    rows: list[GraduationRate] = Field(
        description="States and DC with a figure, highest first. Those with the same "
        "`published_as` are level."
    )
    without_figure: list[GraduationRate] = Field(
        description="States that are not in the order, and why. Name them."
    )
    others: list[GraduationRate] = Field(
        description="Not states, and not in the national rate."
    )
    citation: str
    warnings: list[str]
    provenance: Provenance
