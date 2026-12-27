from fastmcp.tools import tool

from unitedstats.nces import graduation, scores
from unitedstats.nces.constants import Grade, Measure, Subject
from unitedstats.nces.graduation_schemas import GraduationResult, GraduationStates
from unitedstats.nces.graduation_table import Group
from unitedstats.nces.schemas import ScoresResult, StatesResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def nces_get_test_scores(
    subject: Subject,
    grade: Grade,
    places: list[str] | None = None,
    measure: Measure = "average_score",
    start_year: int | None = None,
    end_year: int | None = None,
    compare_year: int | None = None,
) -> ScoresResult:
    """Get school test scores in reading or mathematics over the years, from NAEP.

    NAEP, "the Nation's Report Card", tests samples of students in grades 4, 8 and 12
    since the 1990s. `places` takes up to 5 states, "United States" (the default) or
    "National public"; grade 12 has the nation only. `measure` is the average score or
    the percent of students below Basic, at or above Basic, at or above Proficient, or
    at Advanced. `changes` says if the last year differs significantly from
    `compare_year`, by default the test before it.
    Keywords: test scores, student achievement, math scores, reading scores, learning
    loss, how well students read, schools, education, NCES, proficiency.
    """
    return await scores.get_scores(
        subject, grade, places, measure, start_year, end_year, compare_year
    )


@tool(annotations=READ_ONLY)
async def nces_compare_states(
    subject: Subject,
    grade: Grade,
    measure: Measure = "average_score",
    year: int | None = None,
    compare_with: str | None = None,
    change_since: int | None = None,
) -> StatesResult:
    """Compare the school test scores of all states in one year, from NAEP.

    Reading or mathematics in grade 4 or 8, by average score or percent of students at
    an achievement level; the newest test by default. Each state is tested against the
    nation's public schools, or against the state in `compare_with`: higher, lower or
    not significantly different. `change_since`, such as 2019, adds which states rose or
    fell since then.
    Keywords: best schools by state, states with the highest test scores, state ranking,
    Nation's Report Card, student achievement by state, math, reading.
    """
    return await scores.compare_states(
        subject, grade, measure, year, compare_with, change_since
    )


@tool(annotations=READ_ONLY)
async def nces_get_graduation_rates(
    places: list[str] | None = None,
    by_group: bool = False,
    start: str | None = None,
    end: str | None = None,
) -> GraduationResult:
    """Get high school graduation rates by school year since 2011-12, from NCES.

    The percent of public school students who finish high school with a regular diploma
    within 4 years (the adjusted cohort graduation rate, ACGR). `places` takes up to 5
    states, "Puerto Rico", "Bureau of Indian Education" or "United States" (the
    default). `by_group` adds race and ethnicity, students with disabilities, English
    learners, economically disadvantaged, homeless and foster care, for the last two
    years of the table. `start` and `end` are school years, such as "2021-22".
    Not college graduation, dropout rates, districts or single schools.
    Keywords: high school graduation rate, graduate, finish high school on time,
    diploma, ACGR, education, schools, graduation gap.
    """
    return await graduation.get_rates(places, by_group, start, end)


@tool(annotations=READ_ONLY)
async def nces_compare_graduation_rates(
    group: Group = "all_students", school_year: str | None = None
) -> GraduationStates:
    """Compare the high school graduation rates of all states in one school year.

    The adjusted cohort graduation rate (ACGR) of public schools, highest first, with
    the national rate. States whose figure is missing or hidden for privacy are listed
    apart. `group` is all students or one student group, such as "black",
    "english_learners" or "economically_disadvantaged", which the table has for its last
    two years. `school_year` is written "2021-22"; the newest by default.
    Keywords: high school graduation rate by state, highest and lowest graduation rate,
    state ranking, diploma, ACGR.
    """
    return await graduation.compare_states(group, school_year)
