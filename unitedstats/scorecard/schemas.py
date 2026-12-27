from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance
from unitedstats.scorecard.constants import Measure


class College(BaseModel):
    id: int = Field(description="The college's ID (UNITID), which the tools take.")
    name: str
    city: str
    state: str
    control: str | None
    main_degree: str | None = Field(
        description="The kind of undergraduate award it gives most."
    )
    highest_degree: str | None
    main_campus: bool
    campuses: int | None = Field(description="Of the whole university, this included.")
    operating: bool


class FoundCollege(College):
    also_known_as: str | None


class Figure(BaseModel):
    measure: Measure
    value: float | None
    period: str | None = Field(
        description="As check_answer takes it. For a rate of students who finished, "
        "the year they started; for earnings, the years they were measured."
    )
    group: str | None = Field(
        description="The students and years behind it, as the department writes them. "
        "DCY is when colleges reported it, CY a calendar year, AY an academic year."
    )
    students: int | None = Field(
        default=None, description="How many students it rests on, where given."
    )
    note: str | None = None


class CollegeFigures(College):
    figures: list[Figure]


class MeasureInfo(BaseModel):
    measure: Measure
    unit: str
    covers: str


class CollegesFound(BaseModel):
    edition: str = Field(description="The day the department published the file.")
    colleges: list[FoundCollege]
    warnings: list[str]
    provenance: Provenance


class CollegesResult(BaseModel):
    edition: str = Field(description="The day the department published the file.")
    colleges: list[CollegeFigures]
    measures: list[MeasureInfo]
    citation: str
    warnings: list[str]
    provenance: Provenance


class StateRow(BaseModel):
    id: int
    name: str
    city: str
    control: str | None
    value: float
    period: str
    students: int | None = None
    note: str | None = None


class StateResult(BaseModel):
    edition: str = Field(description="The day the department published the file.")
    state: str
    measure: MeasureInfo
    group: list[str] = Field(
        description="The students and years behind the figures, as the department "
        "writes them."
    )
    total: int = Field(description="Colleges of this kind in the state.")
    compared: int = Field(description="Those with a figure on enough students.")
    colleges: list[StateRow]
    no_figure: list[str] = Field(
        description="Colleges whose figure is withheld or not reported."
    )
    few_students: list[str] = Field(
        description="Left out because the figure rests on fewer than 30 students."
    )
    citation: str
    warnings: list[str]
    provenance: Provenance
