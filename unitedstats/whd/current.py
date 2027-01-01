"""The minimum wages in force, from the Division's page for the states."""

import re
from datetime import date, timedelta
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, UpstreamError, UpstreamUnavailable
from unitedstats.core.shared import together
from unitedstats.whd.constants import (
    AGENCY,
    ALL_STATES,
    NATION,
    PLACES,
    SAMOA_PAGE,
    STATE_PAGE,
    TABLE_PAGE,
)
from unitedstats.whd.pages import (
    DOLLARS,
    Page,
    Rate,
    broken,
    check_places,
    clean,
    day,
    load,
    place_named,
    provenance,
    read_rates,
)
from unitedstats.whd.schemas import Compared, CurrentResult, PlaceNote, WageRow

LEGAL = (
    "This is the legal minimum, in current dollars, not what people earn. It is "
    "information, not legal advice: for official information the Division refers to "
    "the state's labor office."
)
LOCAL = (
    "Cities and counties with a higher minimum, such as Seattle or Denver, are not "
    "here. Nor are the lower rates for young workers, students and trainees."
)
COVERED = (
    "The federal minimum applies to most workers in every state. An employer under "
    "both laws pays the higher rate, `rate_with_federal`, whatever the state's says."
)
TIPS = "Tipped workers can have a lower cash wage: see whd_get_tipped_wages."
RATE = re.compile(r"Basic Minimum Rate \(per hour\): ?(.+)")
FEDERAL = re.compile(r"federal minimum wage of \$(\d+\.\d\d)", re.IGNORECASE)
# What the page says of overtime is not about the minimum.
OVERTIME = re.compile(r"premium|time and one-half", re.IGNORECASE)
OF_THE_WAGE = re.compile(
    r"minimum (?:wage|rate)|wage rate|exclude|exempt", re.IGNORECASE
)
YEARLY = re.compile(r"adjusted annually|updated annually|scheduled to", re.IGNORECASE)
# A line that says which employers the next rate is for. The page marks these lines with
# the class "applicable", but also some others.
GROUP = re.compile(
    r"(?:Applicable to|Business(?:es)?|Employers|All other employers)\b(?!.*\b(?:must|may)\b)"
)
# The page's id for a place, where it is not the postal code.
SECTIONS = {"wdc": "DC"}
# Days before a usual date of change when a reader must be told of it.
SOON = 60
# The Division puts the new rates on its pages up to this many days before they start.
AHEAD = 31


class State(NamedTuple):
    rates: list[Rate]
    special: bool
    notes: list[str]


class Current(NamedTuple):
    page: Page
    federal: float
    places: dict[str, State]
    effective: str = ""  # the day these rates are for, if the other table agrees


def _of_the_wage(text: str) -> bool:
    return (
        bool(OF_THE_WAGE.search(text))
        and not OVERTIME.search(text)
        and not text.startswith("Employers subject to the Fair Labor")
    )


def parse(page: Page) -> Current:
    codes = {code: name for name, code in PLACES.items()}
    places: dict[str, State] = {}
    said: dict[str, bool] = {}  # whether the page says the place has no law
    group: dict[str, str] = {}  # the employers that the next rate is for
    for block in page.blocks:
        name = codes.get(SECTIONS.get(block.section, block.section.upper()))
        if not name:
            continue
        if block.tag != "p":
            if place_named(block.text) != name or name in places:
                raise broken(page.url, f"{block.text!r} is in the place of {name}")
            places[name] = State([], False, [])
            continue
        if name not in places:
            raise broken(page.url, f"{name} has no heading")
        state = places[name]
        if match := RATE.fullmatch(block.text):
            found = read_rates(page.url, name, match[1])
            if applies := group.pop(name, None):
                found = [Rate(r.rate, r.applies_to or applies) for r in found]
            state.rates.extend(found)
        elif "Basic Minimum" in block.text:
            raise broken(page.url, f"the rate of {name} reads {block.text!r}")
        elif block.kind == "applicable" or GROUP.match(block.text):
            _without_rate(page, name, state, group.get(name))
            group[name] = block.text.rstrip(":")
        elif block.text == "No state minimum wage law.":
            said[name] = True
        elif "special minimum wage rates" in block.text:
            places[name] = state._replace(special=True)
        elif _of_the_wage(block.text):
            state.notes.append(block.text)
    check_places(page.url, set(places), set(PLACES))
    for name, state in places.items():
        if bool(state.rates) + state.special + said.get(name, False) != 1:
            raise broken(page.url, f"it has no single rate for {name}")
        _without_rate(page, name, state, group.get(name))
        if len(state.rates) > 1 and not all(rate.applies_to for rate in state.rates):
            raise broken(page.url, f"it does not say who each rate of {name} is for")
    federal = {m for b in page.blocks for m in FEDERAL.findall(b.text)}
    if len(federal) != 1:
        raise broken(page.url, "it does not say one federal rate")
    return Current(page, float(federal.pop()), places)


def _without_rate(page: Page, name: str, state: State, text: str | None) -> None:
    """What to do with a line marked as a group of employers that no rate follows."""
    if text and GROUP.match(text):
        raise broken(page.url, f"{name} has no rate for the group {text!r}")
    if text and _of_the_wage(text):
        state.notes.append(text)


def disagreements(current: Current, table: Page) -> list[str]:
    """Places whose rates differ in the Division's other table of the same rates."""
    if len(table.tables) != 1 or [c.span for c in table.tables[0].rows[0]] != [1] * 3:
        raise broken(table.url, "it does not have one table of three columns")
    head, *rows, _ = table.tables[0].rows
    differs = []
    if DOLLARS.findall(head[1].text) != [f"{current.federal:.2f}"]:
        differs.append(NATION)
    codes = {code: name for name, code in PLACES.items()}
    found = set()
    for row in rows:
        for column, cell in enumerate(row):
            if not cell.text:
                continue
            code, _, text = cell.text.partition(" ")
            if code not in codes:
                raise broken(table.url, f"{cell.text!r} is not a place")
            name = codes[code]
            state = current.places[name]
            found.add(name)
            listed = {float(rate) for rate in DOLLARS.findall(text)}
            own = {rate.rate for rate in state.rates}
            noted = {float(r) for n in state.notes for r in DOLLARS.findall(n)}
            top = max(own, default=0.0)
            if column == 0:
                same = bool(own) and max(listed, default=0) == top
                same = same and listed <= own | noted
            else:
                same = top == current.federal if column == 1 else top < current.federal
            if not same:
                differs.append(name)
    check_places(table.url, found, set(PLACES))
    return differs


def resolve(places: list[str]) -> list[str]:
    names: list[str] = []
    for place in places:
        if clean(place).lower() == ALL_STATES:
            names += PLACES
        elif name := place_named(place):
            names.append(name)
        else:
            raise InvalidInput(
                f"{place!r} is not in the Division's list. Give a state or territory, "
                f"by name or postal code, {NATION!r} or {ALL_STATES!r}. Cities and "
                "counties with a minimum of their own are not covered."
            )
    return list(dict.fromkeys(names))


def timing(page: Page, effective: str) -> str:
    """The day the rates are for, and whether January 1 or July 1 makes them old."""
    updated, read = page.updated, day(page)
    text = f"The Division updated this page on {updated}; it was read on {read}."
    if effective > f"{read}":
        return (
            f"{text} It already has the rates for {effective}, which is still to come. "
            "Give that date with them. Those that change that day are not in force yet, "
            "and the page no longer has the ones they replace."
        )
    if effective:
        text += (
            f" The rates are those in force on {effective}. One that did not change that "
            "day began earlier."
        )
    changes = [date(y, m, 1) for y in (read.year, read.year + 1) for m in (1, 7)]
    changes = [d for d in changes if effective < f"{d}"]
    passed = [d for d in changes if updated[:7] < f"{d:%Y-%m}" and d <= read]
    coming = [d for d in changes if 0 < (d - read).days <= SOON]
    if passed:
        text += (
            f" Many states change their rate on January 1 and some on July 1, and the "
            f"page is older than {passed[-1]}: these rates can be out of date. Say so."
        )
    elif coming and not effective and _may_be_ahead(updated, coming[0]):
        text += (
            f" It does not say whether these are already the rates of {coming[0]}. Say "
            "so, and check with the state."
        )
    elif coming:
        text += (
            f" Rates change on {coming[0]} in "
            + ("many states" if coming[0].month == 1 else "a few places")
            + ". Do not give these as the rates from that day on, and tell the user."
        )
    return text


def _may_be_ahead(updated: str, change: date) -> bool:
    """Whether a page updated then can have the rates of a later day of change."""
    return f"{change - timedelta(days=AHEAD):%Y-%m}" <= updated[:7] < f"{change:%Y-%m}"


def _compare(rate: float, federal: float) -> Compared:
    if rate == federal:
        return "equal"
    return "above" if rate > federal else "below"


def rows_of(name: str, current: Current) -> list[WageRow]:
    federal = current.federal
    if name == NATION:
        return [
            WageRow(
                place=NATION,
                code="US",
                rate=federal,
                applies_to=None,
                compared_with_federal="federal",
                rate_with_federal=federal,
            )
        ]
    state = current.places[name]
    if not state.rates:
        # The federal rate is not the one of American Samoa.
        return [
            WageRow(
                place=name,
                code=PLACES[name],
                rate=None,
                applies_to=None,
                compared_with_federal=(
                    "special rates" if state.special else "no state law"
                ),
                rate_with_federal=None if state.special else federal,
            )
        ]
    return [
        WageRow(
            place=name,
            code=PLACES[name],
            rate=rate,
            applies_to=group,
            compared_with_federal=_compare(rate, federal),
            rate_with_federal=(
                None
                if "not covered by the Fair" in (group or "")
                else max(rate, federal)
            ),
        )
        for rate, group in state.rates
    ]


async def read() -> tuple[Current, list[str], Page | None]:
    """The rates, warnings from comparing them, and the page they were compared with."""

    async def table() -> Page | None:
        try:
            return await load(TABLE_PAGE)
        except (UpstreamError, UpstreamUnavailable):
            return None

    page, other = await together([lambda: load(STATE_PAGE), table])
    assert page is not None
    current = parse(page)
    if other is None:
        return (
            current,
            ["The Division's other table could not be read to compare."],
            None,
        )
    try:
        differs = disagreements(current, other)
    except UpstreamError:
        return (
            current,
            ["The Division's other table has a new layout: not compared."],
            None,
        )
    if differs:
        text = (
            f"The Division's two pages disagree on {', '.join(differs)}: {STATE_PAGE} "
            f"(used here, {page.updated}) and {TABLE_PAGE} ({other.updated}). Say so, "
            "and check with the state."
        )
        return current, [text], other
    return current._replace(effective=other.effective), [], other


async def get_current(places: list[str] | None) -> CurrentResult:
    names = resolve(places or [NATION])
    current, warnings, other = await read()
    everywhere = set(PLACES) <= set(names)
    names = [NATION, *(n for n in names if n != NATION)]
    rows = [row for name in names[1:] for row in rows_of(name, current)]
    if everywhere:
        rows.sort(key=lambda r: (-(r.rate_with_federal or r.rate or 0), r.place))
    notes = [
        PlaceNote(place=name, notes=current.places[name].notes)
        for name in names[1:]
        if current.places[name].notes
    ]
    page = current.page
    warnings = [timing(page, current.effective), *warnings, LEGAL]
    if rows:
        warnings.append(COVERED)
    yearly = [n.place for n in notes if any(YEARLY.search(t) for t in n.notes)]
    if yearly:
        warnings.append(
            f"The page's notes mention yearly or coming changes for: {', '.join(yearly)}. "
            "Others change too, so do not call this list complete."
        )
    if any(row.compared_with_federal == "special rates" for row in rows):
        warnings.append(f"American Samoa has rates by industry: see {SAMOA_PAGE}.")
    return CurrentResult(
        federal_rate=current.federal,
        rows=[*rows_of(NATION, current), *rows],
        notes=notes,
        effective_date=current.effective or None,
        page_updated=page.updated,
        citation=cite("State Minimum Wage Laws", page),
        warnings=[*warnings, LOCAL, TIPS],
        provenance=[provenance(p) for p in (page, other) if p],
    )


def cite(title: str, page: Page) -> str:
    updated = f", updated {page.updated}" if page.updated else ""
    return f"{AGENCY}, {title}{updated}, {page.url}, retrieved {day(page)}."
