"""High school graduation rates over the years, and the states side by side."""

import re

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.nces import graduation_table
from unitedstats.nces.constants import MAX_PLACES
from unitedstats.nces.graduation_schemas import (
    GraduationRate,
    GraduationResult,
    GraduationStates,
)
from unitedstats.nces.graduation_table import (
    AGENCY,
    GROUPS,
    NATION,
    OTHERS,
    PLACES,
    STATES,
    TABLE,
    Group,
    Rate,
    Table,
    page_url,
)

MEASURE = "Public high school 4-year adjusted cohort graduation rate (ACGR)"
UNITS = "Percent of students"
DEFINITION = (
    "This is the adjusted cohort graduation rate (ACGR): the percent of public school "
    "students who got a regular diploma within 4 years of starting 9th grade. It leaves "
    "out private schools, those who took longer, and equivalency certificates (GED)."
)
OTHER_MEASURES = (
    "Do not mix it with other measures: the averaged freshman graduation rate, the "
    "dropout rate, and the share of young people or adults who completed high school."
)
RULES_WARNING = (
    "Each state sets its own requirements for a diploma and decides whom it counts in a "
    "group, so part of a gap between states can come from their rules."
)
ROUNDING_WARNING = (
    "`value` has one decimal or none, depending on how the state's figure was rounded. "
    "Do not report a difference smaller than one point as a real one."
)
BOUND_WARNING = (
    "Where `bound` is given, NCES hides the exact figure of a small group. Report the "
    "bound in words, and do not rank, average or subtract it."
)
DIPLOMA_WARNING = (
    "Until 2016-17 only regular diplomas counted. Since 2017-18 the rate also has "
    "alternate diplomas for students with the most significant cognitive disabilities."
)
PANDEMIC_WARNING = (
    "Some states changed their requirements for a diploma in 2019-20 and 2020-21 "
    "because of the pandemic, so those years may not be comparable with others."
)
PANDEMIC_YEARS = {"2019-20", "2020-21"}
RACE_WARNING = "The race groups leave out Hispanic students, who can be of any race."
RACES = {
    "american_indian_alaska_native",
    "asian_pacific_islander",
    "asian",
    "pacific_islander",
    "black",
    "white",
    "two_or_more_races",
}
# This many figures alike in two years, or more, and one year looks copied.
ALIKE, ALIKE_SHARE = 6, 0.8


def check_place(name: str) -> str:
    """'TX' or 'texas' -> 'Texas'."""
    key = name.strip().casefold()
    if key in ("us", "usa", "u.s.", "nation", "national"):
        return NATION
    for place, code in PLACES.items():
        if key in (place.casefold(), code.casefold()):
            return place
    raise InvalidInput(
        f"{name!r} is not a place with graduation rates here. Use a state, '{NATION}', "
        "'Puerto Rico' or 'Bureau of Indian Education'. School districts, schools, "
        "cities and counties are not covered."
    )


def check_places(places: list[str] | None) -> list[str]:
    names = list(dict.fromkeys(check_place(place) for place in places or [NATION]))
    if len(names) > MAX_PLACES:
        raise InvalidInput(
            f"Give up to {MAX_PLACES} places. nces_compare_graduation_rates has every "
            "state in one call."
        )
    return names


def check_school_year(text: str | None) -> str | None:
    """'2021-22' or '2021-2022' -> '2021-22'. One year alone could be either of two."""
    if text is None:
        return None
    found = re.fullmatch(r"((?:19|20)\d\d)[-/\N{EN DASH}](?:\d\d)?(\d\d)", text.strip())
    if not found or (int(found[1]) + 1) % 100 != int(found[2]):
        raise InvalidInput(
            f"{text!r} is not a school year. Write both of its years, as in '2021-22', "
            "which is the one of the class of 2022."
        )
    return f"{found[1]}-{found[2]}"


def check_range(start: str | None, end: str | None) -> tuple[str | None, str | None]:
    first, last = check_school_year(start), check_school_year(end)
    if first and last and first > last:
        raise InvalidInput(f"{first} is after {last}.")
    return first, last


def in_words(group: Group) -> str:
    return group.replace("_", " ")


def _row(place: str, group: Group, year: str, rate: Rate) -> GraduationRate:
    return GraduationRate(
        place=place,
        group=group,
        school_year=year,
        value=rate.value,
        # NCES rounds a half up.
        published_as=None if rate.value is None else int(rate.value + 0.5),
        bound=rate.bound,
        note=" ".join(rate.notes) or None,
    )


def cite(table: Table) -> str:
    return (
        f"{AGENCY}, Digest of Education Statistics {table.edition}, table {TABLE}, "
        f"{page_url(table.edition)}, retrieved {table.retrieved_at:%Y-%m-%d}."
    )


def _newest_warning(table: Table) -> str:
    prepared = f" in a table prepared in {table.prepared}" if table.prepared else ""
    return (
        f"{table.years('all_students')[-1]} is the newest school year NCES has for the "
        f"states{prepared}. States publish later years themselves, by their own rules."
    )


def _warnings(table: Table, rows: list[GraduationRate]) -> list[str]:
    """What the rows call for, and the footnotes of their places and groups."""
    warnings = [DEFINITION, OTHER_MEASURES, _newest_warning(table), ROUNDING_WARNING]
    years = {row.school_year for row in rows}
    if min(years) < "2017-18" <= max(years):
        warnings.append(DIPLOMA_WARNING)
    if years & PANDEMIC_YEARS:
        warnings.append(PANDEMIC_WARNING)
    if {row.place for row in rows} - {NATION}:
        warnings.append(RULES_WARNING)
    if any(row.bound for row in rows):
        warnings.append(BOUND_WARNING)
    groups = {row.group for row in rows}
    if groups & RACES:
        warnings.append(RACE_WARNING)
    shown = [c for c in table.columns if c.group in groups and c.school_year in years]
    warnings += dict.fromkeys(note for c in shown for note in c.footnotes)
    for place in dict.fromkeys(row.place for row in rows):
        warnings += [f"{place}: {note}" for note in table.place_notes.get(place, ())]
    return warnings


def repeated(table: Table, place: str) -> str | None:
    """A warning if the last two years of a place have the same figures.

    In the 2023 edition that is so for Maine and Hawaii.
    """
    first, last = table.years("black")[-2:]
    pairs = [
        (table.rates[place, group, first].value, table.rates[place, group, last].value)
        for group in GROUPS
        if (place, group, first) in table.rates
    ]
    known = [(a, b) for a, b in pairs if a is not None and b is not None]
    if len(known) < ALIKE or sum(a == b for a, b in known) < ALIKE_SHARE * len(known):
        return None
    return (
        f"{place} has the same figures for {first} and {last} in almost every group, as "
        "if one year had been given twice. Do not say that its rate did not change."
    )


async def get_rates(
    places: list[str] | None = None,
    by_group: bool = False,
    start: str | None = None,
    end: str | None = None,
) -> GraduationResult:
    names = check_places(places)
    first, last = check_range(start, end)
    table, provenance = await graduation_table.load()
    names = [name for name in names if (name, *_newest(table)) in table.rates]
    rows, warnings = [], []
    for place in names:
        for group in GROUPS if by_group else GROUPS[:1]:
            rows += [
                _row(place, group, year, table.rates[place, group, year])
                for year in reversed(table.years(group))
                if (first or "") <= year <= (last or "9999")
            ]
        if warning := repeated(table, place):
            warnings.append(warning)
    if not rows:
        years = table.years("all_students")
        raise NotFound(
            f"NCES has these rates for {years[0]} to {years[-1]}, and nothing for the "
            "places and school years asked for."
        )
    if by_group and {row.group for row in rows} == {"all_students"}:
        warnings.append(
            f"The table has student groups for {' and '.join(table.years('black'))} "
            "only, so these rows are all students."
        )
    return GraduationResult(
        measure=MEASURE,
        units=UNITS,
        newest_school_year=table.years("all_students")[-1],
        rows=rows,
        citation=cite(table),
        warnings=[*warnings, *_warnings(table, rows)],
        provenance=provenance,
    )


def _newest(table: Table) -> tuple[Group, str]:
    return "all_students", table.years("all_students")[-1]


async def compare_states(
    group: Group = "all_students", school_year: str | None = None
) -> GraduationStates:
    asked = check_school_year(school_year)
    table, provenance = await graduation_table.load()
    years = table.years(group)
    year = asked or years[-1]
    if year not in years:
        raise NotFound(
            f"The table has no figures of {in_words(group)} for {year}. It has: "
            f"{', '.join(years)}."
        )
    rows = {
        place: _row(place, group, year, table.rates[place, group, year])
        for place in PLACES
        if (place, group, year) in table.rates
    }
    states = [rows[place] for place in STATES]
    ranked = [row for row in states if row.value is not None]
    ranked.sort(key=lambda row: -(row.value or 0))
    return GraduationStates(
        measure=MEASURE,
        units=UNITS,
        group=group,
        school_year=year,
        newest_school_year=table.years("all_students")[-1],
        nation=rows[NATION],
        rows=ranked,
        without_figure=[row for row in states if row.value is None],
        others=[rows[place] for place in OTHERS if place in rows],
        citation=cite(table),
        warnings=_warnings(table, list(rows.values())),
        provenance=provenance,
    )
