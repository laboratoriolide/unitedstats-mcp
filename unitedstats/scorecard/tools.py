from fastmcp.tools import tool

from unitedstats.scorecard import colleges
from unitedstats.scorecard.constants import Control, Degree, Measure, Order
from unitedstats.scorecard.schemas import CollegesFound, CollegesResult, StateResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def scorecard_search_colleges(
    name: str, state: str | None = None
) -> CollegesFound:
    """Find a US college or university by name, with the ID that the other tools take.

    Write the official name, such as 'University of California Berkeley': only some
    colleges list their initials. `state` (OH or Ohio) narrows it. Many have nearly the
    same name, and a university can have several campuses: if more than one fits, ask the
    person which one they mean.
    Keywords: college, university, community college, trade school, campus, UNITID.
    """
    return await colleges.search_colleges(name, state)


@tool(annotations=READ_ONLY)
async def scorecard_get_colleges(
    ids: list[int], measures: list[Measure] | None = None
) -> CollegesResult:
    """Get what a college costs, whom it admits, and how its students do after.

    For 1 to 10 colleges side by side, by ID from scorecard_search_colleges: tuition in
    and out of state, cost of attendance, average net price after grants, admission
    rate, graduation rate, number of undergraduates, students with Pell grants and
    federal loans, median debt of graduates, and earnings years later. Leave out
    `measures` for all of them. Each figure has its own year and group of students.
    Keywords: college cost, university tuition, acceptance rate, student loans, salary
    after college, compare colleges, College Scorecard, Department of Education.
    """
    return await colleges.get_colleges(ids, measures)


@tool(annotations=READ_ONLY)
async def scorecard_compare_state(
    state: str,
    measure: Measure,
    degree: Degree = "bachelor",
    control: Control | None = None,
    order: Order = "highest",
    limit: int = 25,
) -> StateResult:
    """Compare the colleges of one state on one measure, such as the graduation rate.

    It covers the open colleges that mostly give one kind of undergraduate award
    (`degree`), because others are not comparable. 'associate' has most community
    colleges, and 'certificate' has some of them and the trade schools. `control` keeps
    public or private ones. It says which colleges have no figure. The order is not a
    ranking of quality, and there is no list for the whole country.
    Keywords: cheapest colleges, best colleges in a state, highest graduation rate,
    lowest tuition, community colleges, colleges in Texas.
    """
    return await colleges.compare_state(state, measure, degree, control, order, limit)
