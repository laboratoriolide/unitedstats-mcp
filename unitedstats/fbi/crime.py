"""Crimes reported to police, by month, with the population the reports cover.

The months are never added up. Added, those of the nation are 1.6 to 2.5 percent below
the FBI's own yearly figures since 2022 and 24 percent below in 2021. Those of Florida
are 19 percent below its estimate for 2025, and those of a city differ from its yearly
table too (Providence: 548 violent crimes against 536 in 2024).
"""

import math
import re

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.fbi.client import Answer, Figures, ask, figures, path_of, provenance
from unitedstats.fbi.constants import (
    AGENCY,
    DEFAULT_MONTHS,
    FIRST_YEAR,
    LOW_COVERAGE,
    OFFENSES,
    SITE,
    YEARLY,
    Crime,
)
from unitedstats.fbi.schemas import (
    Agency,
    AgencySearchResult,
    Month,
    ReportedCrimeResult,
)
from unitedstats.irs.constants import POSTAL, STATES

NATION = {"", "us", "usa", "united states", "national"}
ORI = re.compile(r"[A-Z]{2}[A-Z0-9]{7}")
MONTH = re.compile(r"20\d\d-(0[1-9]|1[0-2])")
MAX_AGENCIES = 25

REPORTED = (
    "These are crimes that police learned of and reported to the FBI. Many crimes are "
    "never reported to police: the survey of victims in the bjs_ tools counts those too, "
    "but has no homicide, state or city."
)
NO_SUMS = (
    "Do not add the months into a yearly figure. Agencies that did not report are "
    "missing from them, and the sums differ from the FBI's own yearly figures: for "
    "violent crime by -1.6 percent in the nation and -19 percent in Florida in 2025. If "
    f"the question is about a year, say that the FBI's figure is at {YEARLY}"
)
CHANGING = "The FBI updates every month as reports arrive, so the newest months can still rise."
NO_RANKING = (
    "The FBI advises against ranking or comparing places by these figures: density, "
    "age, income, visitors, and how each agency records crimes all change them."
)
SOLVED = (
    "A crime can be solved in a later month or year than it happened, so clearances and "
    "offenses of one month are not the same crimes. The share is computed from the "
    "reports. The FBI's yearly table can differ from it: for violent crime in 2025 it "
    "has 47.4 percent, against 47.2 here."
)
TRANSITION = (
    "2021 is the year agencies had to change to a new reporting system (NIBRS). Many "
    "did not report that year. The FBI says its national figures for 2021 are not "
    "comparable with other years."
)
HIERARCHY = (
    "When one incident has several crimes, the FBI counts only the most serious one, "
    "arson apart."
)
MURDER = (
    "Police decide what counts as murder, and the FBI leaves out justifiable and "
    "negligent killings. The CDC counts homicides from death certificates "
    "(cdc_get_death_rates), so the two differ."
)


def find_state(text: str) -> str:
    """'texas' or 'TX' -> 'TX'."""
    text = " ".join(text.replace(".", "").split())
    names = {name.lower(): code for name, code in POSTAL.items()}
    code = names.get(text.lower(), text.upper())
    if code not in STATES:
        raise InvalidInput(
            f"{text!r} is not a state. Write Texas or TX. For a city, find its police "
            "department with fbi_search_agencies and pass its code as `agency`."
        )
    return code


def find_place(state: str | None, agency: str | None) -> str:
    """The place as the API's addresses write it."""
    if agency is not None:
        if state is not None:
            raise InvalidInput("Give `state` or `agency`, not both.")
        ori = agency.strip().upper()
        if not ORI.fullmatch(ori):
            raise InvalidInput(
                f"{agency!r} is not the code of an agency. It has nine letters and "
                "digits, as in RI0040900: find it with fbi_search_agencies."
            )
        return f"agency/{ori}"
    if state is None or state.strip().lower() in NATION:
        return "national"
    return f"state/{find_state(state)}"


def check_months(start: str | None, end: str | None) -> None:
    for name, month in (("start", start), ("end", end)):
        if month is None:
            continue
        if not MONTH.fullmatch(month):
            raise InvalidInput(f"{name} is a month such as 2025-06, not {month!r}.")
        if int(month[:4]) < FIRST_YEAR:
            raise InvalidInput(
                f"The months here start in {FIRST_YEAR}-01. Before it, agencies that "
                "reported once a year had the whole year counted in December, all over "
                "the nation, so the months mislead. The FBI's own yearly figures since "
                f"1979 are at {YEARLY}"
            )
    if start and end and start > end:
        raise InvalidInput(f"start ({start}) is after end ({end}).")


def months_of(found: Figures) -> list[Month]:
    """Every month, the newest first."""
    rows = []
    for month, offenses in reversed(found.offenses.items()):
        covered, people = found.covered.get(month), found.population.get(month)
        # A university's police serve no residents, so it has no rate or coverage.
        coverage = 100 * covered / people if covered is not None and people else None
        rows.append(
            Month(
                month=month,
                offenses=offenses,
                rate=found.rates.get(month) if covered else None,
                clearances=found.clearances.get(month),
                covered_population=covered,
                coverage_percent=None if coverage is None else round(coverage, 1),
                low_coverage=offenses is None
                or (coverage is not None and coverage < LOW_COVERAGE),
            )
        )
    return mark_uneven_years(rows)


def mark_uneven_years(rows: list[Month]) -> list[Month]:
    """Marks the years whose December holds the yearly reports of some agencies.

    Florida had 29,959 violent crimes in December 2022 and about 2,800 in each other
    month. The margin leaves room for chance in small numbers, and November for crimes
    that were already rising.
    """
    counts = {r.month: r.offenses for r in rows if r.offenses is not None}
    uneven = set()
    for month, december in counts.items():
        year, number = month.split("-")
        others = [n for m, n in counts.items() if m[:4] == year and m != month]
        if number != "12" or not others:
            continue
        usual = max(sum(others) / len(others), counts.get(f"{year}-11", 0))
        if december > 1.1 * usual + 3 * math.sqrt(usual) + 3:
            uneven.add(year)
    return [r.model_copy(update={"uneven_year": r.month[:4] in uneven}) for r in rows]


def choose(rows: list[Month], start: str | None, end: str | None) -> list[Month]:
    """The months asked for, or the newest that most agencies have reported."""
    if end is None:
        # The newest months wait for reports. Without any good month, show them all.
        good = [row.month for row in rows if not row.low_coverage]
        end = good[0] if good and not (start and start > good[0]) else rows[0].month
    chosen = [r for r in rows if (start or "") <= r.month <= end]
    return chosen if start else chosen[:DEFAULT_MONTHS]


def share_solved(rows: list[Month]) -> float | None:
    """Null for the years that agencies reported in December, whose solved crimes are
    not known to be complete: Florida would have 27 percent in 2022 and 46 in 2025."""
    counted = [
        r
        for r in rows
        if not r.low_coverage and not r.uneven_year and r.clearances is not None
    ]
    offenses = sum(r.offenses or 0 for r in counted)
    if not offenses:
        return None
    return round(100 * sum(r.clearances or 0 for r in counted) / offenses, 1)


def _list(months: list[str]) -> str:
    """The first ones by name. `months` has the newest first."""
    shown = ", ".join(reversed(months[-6:]))
    return shown if len(months) <= 6 else f"{shown} and {len(months) - 6} more"


def warnings(
    crime: Crime, place: str, chosen: list[Month], newest: list[Month]
) -> list[str]:
    """What an answer has to say about `chosen`. `newest` are the months after them."""
    notes = [REPORTED, NO_SUMS]
    silent = [r.month for r in chosen if r.offenses is None]
    low = [r for r in chosen if r.low_coverage and r.offenses is not None]
    if silent:
        notes.append(f"No agency reported in {_list(silent)}. That is not zero crime.")
    if low:
        least = min(r.coverage_percent or 0 for r in low)
        notes.append(
            f"Agencies covering under {LOW_COVERAGE:.0f} percent of the population "
            f"reported in {_list([r.month for r in low])} (as little as {least:g} "
            "percent). The counts are too low for the whole place, and the rates "
            "describe only the people covered. Say so with the figure."
        )
    if uneven := sorted({r.month[:4] for r in chosen if r.uneven_year}):
        notes.append(
            f"The months of {', '.join(uneven)} mislead. December stands far above the "
            "others, as when agencies send the whole year in one report, which the FBI "
            "counts in December. So December is far too high and the other months too "
            "low, whatever their coverage. Do not report them as a trend, a peak or a "
            "typical month. UnitedStats inferred this from the figures."
        )
    if newest:
        notes.append(
            f"Left out: {_list([r.month for r in newest])}, with too few reports so far."
        )
    if any(r.month.startswith("2021") for r in chosen):
        notes.append(TRANSITION)
    notes += [CHANGING, SOLVED, NO_RANKING, HIERARCHY]
    if crime == "homicide":
        notes.append(MURDER)
    if place.startswith("agency/"):
        notes.append(
            "This is one police agency, not everything in the city or county: sheriffs, "
            "state police, transit and university police report apart."
        )
        if chosen and not any(r.covered_population for r in chosen):
            notes.append("The FBI gives this agency no population, so it has no rate.")
    return notes


async def read(crime: Crime, place: str) -> tuple[Answer, Figures]:
    answer = await ask(path_of(crime, place))
    found = figures(answer.body)
    if found is None or not found.offenses:
        raise NotFound(
            f"The FBI has no {OFFENSES[crime].title.lower()} figures for {place!r}. For "
            "an agency, check the code with fbi_search_agencies."
        )
    return answer, found


async def get_reported_crime(
    crime: Crime,
    state: str | None = None,
    agency: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ReportedCrimeResult:
    place = find_place(state, agency)
    check_months(start, end)
    answer, found = await read(crime, place)
    rows = months_of(found)
    chosen = choose(rows, start, end)
    if not chosen:
        raise NotFound(
            f"No months between {start} and {end}: the newest is {rows[0].month}."
        )
    newest = [r for r in rows if r.month > chosen[0].month] if end is None else []
    title = OFFENSES[crime].title
    updated = f", as updated on {found.updated}" if found.updated else ""
    return ReportedCrimeResult(
        crime=crime,
        title=title,
        place=found.place,
        months=chosen,
        share_solved=share_solved(chosen),
        updated=found.updated,
        citation=f"{AGENCY}, Crime Data Explorer: {title}, {found.place}, monthly "
        f"reports of police agencies{updated}. {SITE}",
        warnings=warnings(crime, place, chosen, newest),
        provenance=provenance(answer),
    )


async def search_agencies(state: str, name: str | None = None) -> AgencySearchResult:
    code = find_state(state)
    answer = await ask(f"agency/byStateAbbr/{code}")
    words = (name or "").lower().split()
    listed = {
        row["ori"]: row
        for rows in answer.body.values()
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict) and "ori" in row
    }
    # The name first, because a county's name is also in every agency inside it.
    by_name = [
        row
        for row in listed.values()
        if all(w in str(row.get("agency_name")).lower() for w in words)
    ]
    matches = by_name or [
        row
        for row in listed.values()
        if all(w in str(row.get("counties")).lower() for w in words)
    ]
    # Providence before East Providence, and a city's own police before the sheriff and
    # the universities in it.
    matches.sort(
        key=lambda r: (
            not str(r.get("agency_name")).lower().startswith(" ".join(words)),
            r.get("agency_type_name") != "City",
            r.get("agency_type_name") != "County",
            str(r.get("agency_name")),
        )
    )
    if not matches:
        raise NotFound(
            f"No agency in {STATES[code]} has {name!r} in its name or county. Try one "
            "word, or leave out `name`."
        )
    notes = [
        (
            "An agency on this list may not have reported every month. "
            "fbi_get_reported_crime shows which months it did."
        )
    ]
    if len(matches) > MAX_AGENCIES:
        notes.append(f"Only the first {MAX_AGENCIES} are listed. Give a longer `name`.")
    return AgencySearchResult(
        state=STATES[code],
        total=len(matches),
        agencies=[
            Agency(
                ori=row["ori"],
                name=row["agency_name"],
                kind=row.get("agency_type_name"),
                counties=row.get("counties"),
                nibrs_since=row.get("nibrs_start_date"),
            )
            for row in matches[:MAX_AGENCIES]
        ],
        warnings=notes,
        provenance=provenance(answer),
    )
