"""Finds colleges, gives their figures, and compares those of a state."""

import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.scorecard import client, constants
from unitedstats.scorecard.client import Reply, Row
from unitedstats.scorecard.constants import (
    ABOUT,
    CONTROLS,
    DEGREES,
    FEW_STUDENTS,
    HIGHEST,
    STATES,
    Control,
    Degree,
    Measure,
    Order,
    Source,
)
from unitedstats.scorecard.schemas import (
    College,
    CollegeFigures,
    CollegesFound,
    CollegesResult,
    Figure,
    FoundCollege,
    MeasureInfo,
    StateResult,
    StateRow,
)

MAX_FOUND = 25
MAX_LISTED = 100

ASK_WHICH = (
    "Several colleges fit. Ask the person which one they mean, with its city and "
    "state. Do not guess."
)
YEARS = (
    "Each figure has its own year and group of students: give them with it, and do not "
    "describe figures of different years as one year."
)
EARNINGS = (
    "Earnings cover only people who got federal grants or loans, and depend on what "
    "they studied, where they live and who they were before. They do not measure what "
    "the college adds."
)
NET_PRICE = (
    "The net price is an average. What one family pays depends on its income: the "
    "college's own net price calculator estimates it."
)
SHARED = "One figure for the whole university, all its campuses together."
BY_PROGRAM = (
    "For the college's largest program; the whole program if it is under a year."
)
NOT_A_RANKING = (
    "The order goes by one figure and is not a ranking of quality. Colleges differ in "
    "whom they admit, what they teach and what their students can afford. Say so, and "
    "say how many colleges were left out for lack of a figure."
)


def period_of(cohort: str) -> str:
    """The years in the department's own words, as check_answer writes them."""
    # Earnings: two calendar years, whatever the years the students started.
    if found := re.search(r"measured in CY(\d{4}), CY(\d{4})", cohort):
        return f"{found[1]}-{found[2]}"
    if found := re.match(r"NSLDS FY(\d{4}), FY(\d{4})", cohort):
        return f"{found[1]}-{found[2]}"
    if found := re.match(r"Fall (\d{4})\b", cohort):
        return found[1]
    if found := re.match(r"(?:AcadYr|AY) (\d{4})-(\d\d)\b", cohort):
        return f"{found[1]}-{int(found[1]) + 1}"
    raise UpstreamError(f"The data dictionary has a year in a new form: {cohort!r}.")


def _source(measure: Measure, row: Row) -> Source | None:
    """The field that holds the figure of this college."""
    return next(
        (s for s in ABOUT[measure].sources if row.get(s.field) is not None), None
    )


def _missing(measure: Measure, row: Row) -> str:
    if measure == "admission_rate" and row.get(constants.OPEN_ADMISSION) == 1:
        return "Open admission: it takes nearly everyone who applies, and reports none."
    return constants.NO_FIGURE


def _notes(measure: Measure, row: Row, students: int | None) -> str | None:
    notes = []
    if students is not None and students < FEW_STUDENTS:
        notes.append(f"Only {students} students: a few of them change it a lot.")
    if measure in ("cost_of_attendance", "average_net_price") and row.get(
        constants.PROGRAM_TUITION
    ):
        notes.append(BY_PROGRAM)
    if ABOUT[measure].whole_university and (row.get("school.branches") or 1) > 1:
        notes.append(SHARED)
    return " ".join(notes) or None


def figure(measure: Measure, row: Row, cohorts: Mapping[str, str]) -> Figure:
    source = _source(measure, row)
    if source is None:
        return Figure(
            measure=measure,
            value=None,
            period=None,
            group=None,
            note=_missing(measure, row),
        )
    try:
        value = float(row[source.field])
        students = row.get(source.students) if source.students else None
        students = None if students is None else int(students)
    except (TypeError, ValueError) as exc:
        raise UpstreamError(f"{source.field} of {row['id']} is not a number.") from exc
    if ABOUT[measure].unit == "Percent":
        value = round(100 * value, 2)
    group = cohorts[source.variable]
    return Figure(
        measure=measure,
        value=value,
        period=period_of(group),
        group=group,
        students=students,
        note=_notes(measure, row, students),
    )


def _college(row: Row) -> College:
    return College(
        id=row["id"],
        name=row["school.name"],
        city=row["school.city"],
        state=row["school.state"],
        control=CONTROLS.get(row["school.ownership"]),
        main_degree=DEGREES.get(row["school.degrees_awarded.predominant"]),
        highest_degree=HIGHEST.get(row["school.degrees_awarded.highest"]),
        main_campus=row["school.main_campus"] == 1,
        campuses=row["school.branches"],
        operating=row["school.operating"] == 1,
    )


def _info(measure: Measure) -> MeasureInfo:
    about = ABOUT[measure]
    return MeasureInfo(measure=measure, unit=about.unit, covers=about.covers)


def cite(reply: Reply) -> str:
    return (
        f"{constants.AGENCY}, most recent data, {reply.url}, retrieved "
        f"{reply.retrieved_at:%Y-%m-%d}."
    )


def warnings_for(measures: Sequence[Measure]) -> list[str]:
    """What holds for the measures, whatever the college."""
    warnings = []
    if any(m.startswith("earnings_") for m in measures):
        warnings.append(EARNINGS)
    if "average_net_price" in measures:
        warnings.append(NET_PRICE)
    return warnings


def _erratum(
    measures: Sequence[Measure], rows: Sequence[Row], cohorts: Mapping[str, str]
) -> list[str]:
    """The department's own correction, while the figures are those it is about."""
    measure: Measure = "earnings_4_years_after_completing"
    group = cohorts[ABOUT[measure].sources[0].variable]
    graduate = any(row["school.degrees_awarded.highest"] == 4 for row in rows)
    applies = measure in measures and graduate and constants.ERRATUM_COHORT in group
    return [constants.ERRATUM] if applies else []


def state_code(text: str) -> str:
    asked = text.strip().lower()
    for name, code in STATES.items():
        if asked in (name.lower(), code.lower()):
            return code
    raise InvalidInput(f"There is no state {text[:80]!r}. Write it as Ohio or OH.")


def search_query(name: str, state: str | None) -> dict[str, str]:
    # A comma makes a list of names, which the API fails to search.
    words = " ".join(re.sub(r"[^\w.'&-]", " ", name).split())
    if not 3 <= len(words) <= 100:
        raise InvalidInput("Give a name of 3 to 100 characters.")
    query = {"school.name": words}
    return query if state is None else {**query, "school.state": state_code(state)}


async def search_colleges(name: str, state: str | None) -> CollegesFound:
    reply = await client.fetch(search_query(name, state))
    if not reply.rows:
        raise NotFound(
            f"No college has {name[:80]!r} in its name. Write the official name in "
            "full, without a nickname or initials, such as 'Pennsylvania State "
            "University', or fewer of its words."
        )
    # The main campus first, then the largest number of campuses.
    rows = sorted(
        reply.rows,
        key=lambda r: (
            r["school.main_campus"] != 1,
            -(r.get(ABOUT["undergraduates"].sources[0].field) or 0),
        ),
    )
    warnings = [ASK_WHICH] if len(rows) > 1 else []
    if len(rows) > MAX_FOUND:
        warnings.append(
            f"These are {MAX_FOUND} of {len(rows)}. Add a `state` or more of the name."
        )
    if any((row["school.branches"] or 1) > 1 for row in rows):
        warnings.append(
            "Campuses of one university are separate colleges here, each with its own "
            "costs and graduation rate, but debt and earnings are one figure for all."
        )
    if any(row["school.operating"] != 1 for row in rows[:MAX_FOUND]):
        warnings.append("Those with operating false have closed.")
    return CollegesFound(
        colleges=[
            FoundCollege(**_college(row).model_dump(), also_known_as=_alias(row))
            for row in rows[:MAX_FOUND]
        ],
        warnings=warnings,
        provenance=reply.provenance,
    )


def _alias(row: Row) -> str | None:
    alias = " ".join((row["school.alias"] or "").split())
    return alias[:200] or None


def check_ids(ids: Sequence[int]) -> list[int]:
    unique = list(dict.fromkeys(ids))
    if not 1 <= len(unique) <= constants.MAX_COLLEGES:
        raise InvalidInput(f"Give 1 to {constants.MAX_COLLEGES} college IDs.")
    if not all(100_000 <= i <= 99_999_999 for i in unique):
        raise InvalidInput(
            "College IDs have 6 to 8 digits. scorecard_search_colleges gives them."
        )
    return unique


def check_measures(measures: Sequence[Measure] | None) -> list[Measure]:
    return list(dict.fromkeys(measures or ABOUT))


async def get_colleges(
    ids: Sequence[int], measures: Sequence[Measure] | None
) -> CollegesResult:
    ids, chosen = check_ids(ids), check_measures(measures)
    reply = await client.fetch_ids(ids)
    by_id = {row["id"]: row for row in reply.rows}
    if absent := [str(i) for i in ids if i not in by_id]:
        raise NotFound(
            f"There is no college with ID {', '.join(absent)}. "
            "scorecard_search_colleges gives the IDs."
        )
    cohorts = await client.cohorts()
    rows = [by_id[i] for i in ids]
    warnings = [YEARS, *warnings_for(chosen), *_erratum(chosen, rows, cohorts)]
    owners = {row["school.ownership"] for row in rows}
    prices = {"tuition_in_state", "average_net_price"} & set(chosen)
    if prices and 1 in owners and len(owners) > 1:
        warnings.append(
            "At the public colleges, tuition_in_state and the average net price are "
            "for residents of their state. Someone from another state pays more: "
            "compare tuition_out_of_state."
        )
    return CollegesResult(
        colleges=[
            CollegeFigures(
                **_college(row).model_dump(),
                figures=[figure(m, row, cohorts) for m in chosen],
            )
            for row in rows
        ],
        measures=[_info(m) for m in chosen],
        citation=cite(reply),
        warnings=warnings,
        provenance=reply.provenance,
    )


class Comparison(NamedTuple):
    query: dict[str, str]
    code: str


def compare_query(state: str, degree: Degree, control: Control | None) -> Comparison:
    code = state_code(state)
    query = {
        "school.state": code,
        "school.degrees_awarded.predominant": str(_number(DEGREES, degree)),
        "school.operating": "1",
    }
    if control is not None:
        query["school.ownership"] = str(_number(CONTROLS, control))
    return Comparison(query, code)


def _number(names: Mapping[int, str], name: str) -> int:
    return next(number for number, known in names.items() if known == name)


async def compare_state(
    state: str,
    measure: Measure,
    degree: Degree,
    control: Control | None,
    order: Order,
    limit: int,
) -> StateResult:
    if not 1 <= limit <= MAX_LISTED:
        raise InvalidInput(f"`limit` goes from 1 to {MAX_LISTED}.")
    query, code = compare_query(state, degree, control)
    reply = await client.fetch(query)
    if not reply.rows:
        raise NotFound(f"There is no college of this kind in {code}.")
    cohorts = await client.cohorts()
    with_figure: list[tuple[Row, Figure]] = []
    without: list[str] = []
    few: list[str] = []
    for row in reply.rows:
        found = figure(measure, row, cohorts)
        if found.value is None:
            without.append(row["school.name"])
        elif found.students is not None and found.students < FEW_STUDENTS:
            few.append(row["school.name"])
        else:
            with_figure.append((row, found))
    sign = -1 if order == "highest" else 1
    with_figure.sort(
        key=lambda one: (sign * (one[1].value or 0), one[0]["school.name"])
    )
    warnings = [NOT_A_RANKING, *warnings_for([measure])]
    warnings += _erratum([measure], reply.rows, cohorts)
    groups = sorted({f.group for _, f in with_figure if f.group})
    if len(groups) > 1:
        warnings.append(
            "Colleges that give 2-year degrees and those that give 4-year ones count "
            "students who started in different years."
        )
    if ABOUT[measure].whole_university:
        warnings.append(
            "Campuses of one university have the same figure, for all of them together."
        )
    if len(with_figure) > limit:
        warnings.append(f"These are {limit} of the {len(with_figure)} with a figure.")
    return StateResult(
        state=code,
        measure=_info(measure),
        group=groups,
        total=len(reply.rows),
        compared=len(with_figure),
        colleges=[
            StateRow(
                id=row["id"],
                name=row["school.name"],
                city=row["school.city"],
                control=CONTROLS.get(row["school.ownership"]),
                value=f.value,
                period=f.period,
                students=f.students,
                note=f.note,
            )
            for row, f in with_figure[:limit]
            if f.value is not None and f.period is not None
        ],
        no_figure=sorted(without),
        few_students=sorted(few),
        citation=cite(reply),
        warnings=warnings,
        provenance=reply.provenance,
    )
