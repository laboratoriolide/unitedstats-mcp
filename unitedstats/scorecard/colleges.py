"""Finds colleges, gives their figures, and compares those of a state."""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound, UpstreamError
from unitedstats.scorecard import constants, files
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
)
from unitedstats.scorecard.files import College
from unitedstats.scorecard.schemas import College as CollegeFacts
from unitedstats.scorecard.schemas import (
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
OTHER_NAME = (
    "Only another name of the college fits, and not every college lists its nicknames "
    "or initials. Check with the person that it is the one they mean."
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


def _missing(measure: Measure, college: College) -> str:
    if measure == "admission_rate" and college.open_admission:
        return "Open admission: it takes nearly everyone who applies, and reports none."
    withheld = any(s.variable in college.figures for s in ABOUT[measure].sources)
    return constants.WITHHELD if withheld else constants.NOT_REPORTED


def _notes(measure: Measure, college: College, students: int | None) -> str | None:
    notes = []
    if students is not None and students < FEW_STUDENTS:
        notes.append(f"Only {students} students: a few of them change it a lot.")
    if (
        measure in ("cost_of_attendance", "average_net_price")
        and constants.PROGRAM_TUITION in college.figures
    ):
        notes.append(BY_PROGRAM)
    if ABOUT[measure].whole_university and college.campuses > 1:
        notes.append(SHARED)
    return " ".join(notes) or None


def figure(measure: Measure, college: College, cohorts: Mapping[str, str]) -> Figure:
    for source in ABOUT[measure].sources:
        value = college.figures.get(source.variable)
        if value is None:
            continue
        students = college.figures.get(source.students)
        students = None if students is None else int(students)
        group = cohorts[source.variable]
        return Figure(
            measure=measure,
            value=round(100 * value, 2) if ABOUT[measure].unit == "Percent" else value,
            period=period_of(group),
            group=group,
            students=students,
            note=_notes(measure, college, students),
        )
    return Figure(
        measure=measure,
        value=None,
        period=None,
        group=None,
        note=_missing(measure, college),
    )


def _facts(college: College) -> CollegeFacts:
    return CollegeFacts(
        id=college.id,
        name=college.name,
        city=college.city,
        state=college.state,
        control=CONTROLS.get(college.control),
        main_degree=DEGREES.get(college.main_degree),
        highest_degree=HIGHEST.get(college.highest_degree),
        main_campus=college.main,
        campuses=college.campuses,
        operating=college.operating,
    )


def _info(measure: Measure) -> MeasureInfo:
    about = ABOUT[measure]
    return MeasureInfo(measure=measure, unit=about.unit, covers=about.covers)


def warnings_for(measures: Sequence[Measure]) -> list[str]:
    """What holds for the measures, whatever the college."""
    warnings = []
    if any(m.startswith("earnings_") for m in measures):
        warnings.append(EARNINGS)
    if "average_net_price" in measures:
        warnings.append(NET_PRICE)
    return warnings


def _erratum(
    measures: Sequence[Measure], colleges: Sequence[College], cohorts: Mapping[str, str]
) -> list[str]:
    """The department's own correction, while the figures are those it is about."""
    measure: Measure = "earnings_4_years_after_completing"
    group = cohorts[ABOUT[measure].sources[0].variable]
    graduate = any(HIGHEST.get(c.highest_degree) == "graduate" for c in colleges)
    applies = measure in measures and graduate and constants.ERRATUM_COHORT in group
    return [constants.ERRATUM] if applies else []


def state_code(text: str) -> str:
    asked = text.strip().lower()
    for name, code in STATES.items():
        if asked in (name.lower(), code.lower()):
            return code
    raise InvalidInput(f"There is no state {text[:80]!r}. Write it as Ohio or OH.")


def _plain(name: str) -> str:
    """'St. John's University' and 'Saint Johns University' -> 'st johns university'."""
    name = unicodedata.normalize("NFKD", name.lower().replace("&", " and "))
    name = re.sub(r"[^a-z0-9]+", " ", re.sub(r"[.'\u2019\u0300-\u036f]", "", name))
    return re.sub(r"\bsaint\b", "st", name).strip()


def _fit(wanted: str, college: College) -> int | None:
    """How well a name fits: 0 is best, None is not at all."""
    name = _plain(college.name)
    others = [_plain(other) for other in re.split(r"[,;|/]", college.alias)]
    if wanted == name or wanted in others:
        return 0
    if f" {wanted} " in f" {name} ":
        return 1
    words = set(wanted.split())
    if words <= set(name.split()):
        return 2
    return 3 if words <= {*name.split(), *" ".join(others).split()} else None


async def search_colleges(name: str, state: str | None) -> CollegesFound:
    wanted = _plain(name[:200])
    if len(wanted) < 3:
        raise InvalidInput("Give a name of at least 3 letters.")
    code = None if state is None else state_code(state)
    edition = await files.load()
    fits = [
        (fit, college)
        for college in edition.colleges.values()
        if code in (None, college.state) and (fit := _fit(wanted, college)) is not None
    ]
    if not fits:
        raise NotFound(
            f"No college has {name[:80]!r} in its name. Write the official name in "
            "full, such as 'Pennsylvania State University', or fewer of its words."
        )
    # Those with the name as it was written, if there are any. Then the open ones, and
    # the main campuses and largest colleges first.
    limit = max(1, min(fit for fit, _ in fits))
    ordered = sorted(
        ((fit, college) for fit, college in fits if fit <= limit),
        key=lambda one: (
            not one[1].operating,
            one[0],
            not one[1].main,
            -(one[1].figures.get("UGDS") or 0),
        ),
    )
    found = [college for _, college in ordered]
    warnings = [*edition.warnings]
    if len(found) > 1:
        warnings.append(ASK_WHICH)
    if len(found) > MAX_FOUND:
        warnings.append(
            f"These are {MAX_FOUND} of {len(found)}. Add a `state` or more of the name."
        )
    if not any(set(wanted.split()) <= set(_plain(c.name).split()) for c in found):
        warnings.append(OTHER_NAME)
    if any(college.campuses > 1 for college in found):
        warnings.append(
            "Campuses of one university are separate colleges here, each with its own "
            "costs and graduation rate, but debt and earnings are one figure for all."
        )
    if not all(college.operating for college in found[:MAX_FOUND]):
        warnings.append("Those with operating false have closed.")
    return CollegesFound(
        edition=edition.day,
        colleges=[
            FoundCollege(
                **_facts(college).model_dump(),
                also_known_as=" ".join(college.alias.split())[:200] or None,
            )
            for college in found[:MAX_FOUND]
        ],
        warnings=warnings,
        provenance=edition.provenance,
    )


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
    edition = await files.load()
    if absent := [str(i) for i in ids if i not in edition.colleges]:
        raise NotFound(
            f"There is no college with ID {', '.join(absent)}. "
            "scorecard_search_colleges gives the IDs."
        )
    found = [edition.colleges[i] for i in ids]
    warnings = [*edition.warnings, YEARS, *warnings_for(chosen)]
    warnings += _erratum(chosen, found, edition.cohorts)
    owners = {college.control for college in found}
    prices = {"tuition_in_state", "average_net_price"} & set(chosen)
    if prices and 1 in owners and len(owners) > 1:
        warnings.append(
            "At the public colleges, tuition_in_state and the average net price are "
            "for residents of their state. Someone from another state pays more: "
            "compare tuition_out_of_state."
        )
    return CollegesResult(
        edition=edition.day,
        colleges=[
            CollegeFigures(
                **_facts(college).model_dump(),
                figures=[figure(m, college, edition.cohorts) for m in chosen],
            )
            for college in found
        ],
        measures=[_info(m) for m in chosen],
        citation=edition.citation,
        warnings=warnings,
        provenance=edition.provenance,
    )


class Kind(NamedTuple):
    """The colleges that a comparison is about, in the codes of the file."""

    state: str
    main_degree: int
    control: int | None


def kind(state: str, degree: Degree, control: Control | None) -> Kind:
    return Kind(
        state_code(state),
        _number(DEGREES, degree),
        None if control is None else _number(CONTROLS, control),
    )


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
    asked = kind(state, degree, control)
    edition = await files.load()
    colleges = [
        college
        for college in edition.colleges.values()
        if college.operating
        and (college.state, college.main_degree) == (asked.state, asked.main_degree)
        and asked.control in (None, college.control)
    ]
    if not colleges:
        raise NotFound(f"There is no college of this kind in {asked.state}.")
    with_figure: list[tuple[College, Figure]] = []
    without: list[str] = []
    few: list[str] = []
    for college in colleges:
        found = figure(measure, college, edition.cohorts)
        if found.value is None:
            without.append(college.name)
        elif found.students is not None and found.students < FEW_STUDENTS:
            few.append(college.name)
        else:
            with_figure.append((college, found))
    sign = -1 if order == "highest" else 1
    with_figure.sort(key=lambda one: (sign * (one[1].value or 0), one[0].name))
    warnings = [*edition.warnings, NOT_A_RANKING, *warnings_for([measure])]
    warnings += _erratum([measure], colleges, edition.cohorts)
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
        edition=edition.day,
        state=asked.state,
        measure=_info(measure),
        group=groups,
        total=len(colleges),
        compared=len(with_figure),
        colleges=[
            StateRow(
                id=college.id,
                name=college.name,
                city=college.city,
                control=CONTROLS.get(college.control),
                value=f.value,
                period=f.period,
                students=f.students,
                note=f.note,
            )
            for college, f in with_figure[:limit]
            if f.value is not None and f.period is not None
        ],
        no_figure=sorted(without),
        few_students=sorted(few),
        citation=edition.citation,
        warnings=warnings,
        provenance=edition.provenance,
    )
