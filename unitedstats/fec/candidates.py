"""The money of candidates over two years: one of them, or a race."""

from typing import NamedTuple

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.fec import files
from unitedstats.fec.constants import (
    CAMPAIGN,
    DESIGNATIONS,
    FIRST_COMMITTEES,
    FIRST_LINKS,
    JOINT,
    KINDS,
    LETTERS,
    NO_TRAINING,
    OFFICES,
    PARTIES,
    PARTY,
    STATES,
    STATUSES,
    UNITS,
    Office,
)
from unitedstats.fec.files import CANDIDATE_ID, Candidate, Committee, Link, two_years
from unitedstats.fec.schemas import CandidateMoney, CandidateResult, LinkedPac

MAX_TOP = 50
MAX_LINKED = 15
TWO_YEARS = (
    "The figures cover two years, {period}, and not a whole campaign: one for president "
    "lasts four years and one for the Senate six."
)
THROUGH = (
    "They are what the committees reported up to `covers_to`, a day that differs between "
    "rows, and FEC changes them when a report is amended."
)
TRANSFERS = (
    "Transfers between committees can count the same money twice. If transfers_in and "
    "transfers_out both have a value, FEC says to take each off its total."
)
OUTSIDE = (
    "Spending by super PACs and other outside groups for or against a candidate is not "
    "in the candidate's figures."
)
BROKEN = (
    "The figures of {names} do not add up (adds_up is false): a report, or the cash "
    "given for the start, may have a mistake. FEC publishes what is filed without "
    "correcting it. Say so when you give or rank these figures."
)


class Scope(NamedTuple):
    """The candidates asked for, apart from the name."""

    office: Office | None
    state: str | None
    district: str | None

    def holds(self, number: str, state: str, district: str) -> bool:
        return (
            (self.office is None or number[0] == LETTERS[self.office])
            and self.state in (None, state)
            and self.district in (None, district)
        )

    def holds_number(self, number: str) -> bool:
        # The number of a candidate for Congress has the state and the district.
        return self.holds(number, number[2:4], number[4:6])

    def elections(self, period: int) -> tuple[int, ...]:
        """The years of the elections that a race of these two years is about."""
        if self.office == "president":
            return (period + period % 4,)
        # Special elections can be in odd years.
        return (period - 1, period)


def check_state(state: str) -> str:
    """'Ohio' or 'oh' -> 'OH'."""
    text = " ".join(state.split())
    codes = {name.lower(): code for code, name in STATES.items()}
    code = codes.get(text.lower(), text.upper())
    if code not in STATES:
        raise InvalidInput(f"Not a state: {text[:40]!r}. Write it as Ohio or OH.")
    return code


def check_scope(
    candidate: str | None,
    office: Office | None,
    state: str | None,
    district: int | None,
) -> Scope:
    if candidate is None and office is None:
        raise InvalidInput("Give a `candidate`, or an `office` for a race.")
    if office == "president" and (state is not None or district is not None):
        raise InvalidInput(
            "FEC's totals for president are for the whole country: leave out `state` "
            "and `district`."
        )
    if district is not None and (office != "house" or state is None):
        raise InvalidInput("A `district` needs the office 'house' and its `state`.")
    if district is not None and not 0 <= district <= 99:
        raise InvalidInput("`district` is a number, or 0 for a state with one seat.")
    return Scope(
        office,
        check_state(state) if state else None,
        None if district is None else f"{district:02}",
    )


def _named(rows: list[Candidate], candidate: str) -> tuple[list[Candidate], bool]:
    """The rows with that name or number, and whether every word was found."""
    if CANDIDATE_ID.fullmatch(candidate.strip().upper()):
        number = candidate.strip().upper()
        return [row for row in rows if row.number == number], True
    asked = files.words(candidate)
    if not 2 <= len(candidate.strip()) <= 80 or not asked:
        raise InvalidInput("Give the candidate's name, or FEC's number: S6OH00163.")
    if exact := [row for row in rows if asked <= files.words(row.name)]:
        return exact, True
    # FEC has legal names: "Tim Scott" is "SCOTT, TIMOTHY E.".
    last = files.words(candidate.split()[-1])
    family = [row for row in rows if last and last <= files.words(row.name)]
    begun = [
        row
        for row in family
        if all(
            any(word.startswith(short) for word in files.words(row.name))
            for short in asked
        )
    ]
    # But "Joe Smith" can be "SMITH, JOSEPH", which only shares the last one.
    return (begun, True) if begun else (family, False)


def _outside_campaign(row: Committee) -> bool:
    """A PAC, whoever runs it: no party, campaign or joint fundraising committee."""
    return row.kind not in (*PARTY, *CAMPAIGN) and row.designation != JOINT


async def _linked(
    links: list[Link], names: dict[str, str], period: int
) -> list[LinkedPac]:
    """The PACs among the committees that FEC links to candidates."""
    if not links:
        return []
    pacs = {
        row.number: row
        for row in (await files.committees(period)).rows
        if _outside_campaign(row) and (row.raised or row.spent)
    }
    found = dict.fromkeys(
        (link.candidate, link.committee) for link in links if link.committee in pacs
    )
    if not found:
        return []
    known = None
    if period - 2 >= FIRST_COMMITTEES:
        before = await files.committees(period - 2)
        known = {row.number for row in before.rows if _outside_campaign(row)}
    linked = [
        LinkedPac(
            candidate_id=number,
            candidate=names.get(number),
            committee_id=pac.number,
            committee=pac.name,
            kind=f"{KINDS[pac.kind]}, {DESIGNATIONS.get(pac.designation, 'other')}",
            raised=pac.raised,
            spent=pac.spent,
            cash_left=pac.cash_left,
            covers_to=pac.covers_to,
            pac_before=None if known is None else pac.number in known,
        )
        for number, committee in found
        for pac in [pacs[committee]]
    ]
    return sorted(linked, key=lambda one: (bool(one.pac_before), -(one.raised or 0)))


def _linked_warnings(linked: list[LinkedPac]) -> list[str]:
    if not linked:
        return []
    warnings = [
        (
            "FEC links the PACs in `linked_pacs` to these candidates, and their money is "
            "not in the candidates' figures. When a campaign's own committee becomes a "
            "PAC, FEC moves its money of the whole two years there. Where pac_before is "
            "false that may be so: give both figures, and do not rank candidates without "
            "them. The files do not say when a committee changed, nor whose it was "
            "before."
        )
    ]
    if len(linked) > MAX_LINKED:
        warnings.append(
            f"`linked_pacs` has {MAX_LINKED} of {len(linked)}, those new in these two "
            "years first. Ask for one state or candidate to see the others."
        )
    return warnings


def _shared(rows: list[Candidate], links: list[Link]) -> list[str]:
    """Candidates with the same campaign committee, such as two of one ticket, or one
    person who ran for two offices."""
    names = {row.number: row.name for row in rows}
    owners: dict[object, dict[str, None]] = {}
    for link in links:
        if link.candidate in names and link.designation in ("P", "A"):
            owners.setdefault(link.committee, {})[link.candidate] = None
    # FEC does not link every number to its committee, but the same money shows it.
    for row in rows:
        if row.raised:
            money = (row.raised, row.spent, row.cash_left)
            owners.setdefault(money, {})[row.number] = None
    groups = dict.fromkeys(tuple(own) for own in owners.values() if len(own) > 1)
    return [
        f"{' and '.join(f'{names[one]} ({one})' for one in group)} have the same "
        "campaign committee, so its money is in both rows. Do not add them up."
        for group in groups
    ]


def _money(row: Candidate, elections: dict[str, int]) -> CandidateMoney:
    office = OFFICES[row.number[0]]
    return CandidateMoney(
        candidate_id=row.number,
        name=row.name,
        office=office,
        state=None if office == "president" else row.state,
        district=row.district if office == "house" else None,
        party=PARTIES.get(row.party, row.party or None),
        status=STATUSES.get(row.status),
        running_in=elections.get(row.number),
        raised=row.raised,
        spent=row.spent,
        cash_left=row.cash_left,
        debts=row.debts,
        from_individuals=row.from_individuals,
        from_pacs=row.from_pacs,
        from_party=row.from_party,
        from_candidate=row.from_candidate,
        candidate_loans=row.candidate_loans,
        transfers_in=row.transfers_in,
        transfers_out=row.transfers_out,
        covers_to=row.covers_to,
        adds_up=files.adds_up(row),
    )


def absent_warning(absent: tuple[str, ...]) -> list[str]:
    names = [name for name in absent if name != "cash_start"]
    return [f"FEC's file of this period does not have {', '.join(names)}."] * bool(
        names
    )


async def get_candidate_money(
    candidate: str | None = None,
    office: Office | None = None,
    state: str | None = None,
    district: int | None = None,
    year: int | None = None,
    top: int = 10,
) -> CandidateResult:
    if not 1 <= top <= MAX_TOP:
        raise InvalidInput(f"`top` goes from 1 to {MAX_TOP}.")
    scope = check_scope(candidate, office, state, district)
    period = files.check_period(year)
    table = await files.candidates(period)
    links = list((await files.links(period)).rows) if period >= FIRST_LINKS else []
    elections: dict[str, int] = {}
    for link in links:
        elections[link.candidate] = max(
            link.election, elections.get(link.candidate, link.election)
        )
    names = {row.number: row.name for row in table.rows}
    rows = [r for r in table.rows if scope.holds(r.number, r.state, r.district)]
    warnings = [NO_TRAINING]
    if candidate is not None:
        rows, whole = _named(rows, candidate)
        if not rows:
            raise NotFound(
                f"FEC has no totals of a candidate {candidate[:60]!r} for "
                f"{two_years(period)} here. Try the last name alone or another `year`. "
                "If the campaign's committee became a PAC, its money can be under that "
                "PAC's name, in fec_get_committee_money."
            )
        if not whole:
            warnings.append(
                "No name has all those words: these share the last one. FEC lists people "
                "by their legal name."
            )
        if len(rows) > 1:
            warnings.append(
                f"{len(rows)} rows match. People can share a name, and one person has "
                "another number for each office: check office, state and party."
            )
    else:
        years = {link: set[int]() for link in elections}
        for link in links:
            years[link.candidate].add(link.election)
        race = set(scope.elections(period))
        running = [r for r in rows if not years.get(r.number) or years[r.number] & race]
        if left_out := len(rows) - len(running):
            warnings.append(
                "People with money in these two years who were running in another year "
                f"are left out: {left_out}. Ask for one by name."
            )
        rows = running
        # Some candidates have no row, because all their money moved to a PAC.
        extra = {
            link.candidate
            for link in links
            if link.candidate not in names
            and link.election in race
            and scope.holds_number(link.candidate)
        }
    rows.sort(key=lambda row: -(row.raised or 0))
    shown = rows[:top]
    about = {r.number for r in shown} if candidate else {r.number for r in rows} | extra
    linked = await _linked(
        [one for one in links if one.candidate in about], names, period
    )
    if not rows and not linked:
        raise NotFound(
            f"FEC's file has no candidate of this race for {two_years(period)}. A state "
            "elects a senator in two of every three periods."
        )
    broken = [row.name for row in shown if files.adds_up(row) is False]
    warnings += [
        *_linked_warnings(linked),
        *([BROKEN.format(names="; ".join(broken))] if broken else []),
        *_shared(shown, links),
        *absent_warning(table.absent),
    ]
    if period < FIRST_LINKS:
        warnings.append(
            f"Before {FIRST_LINKS} FEC does not say who was running that year, nor which "
            "PACs were linked to a candidate."
        )
    warnings += [
        TWO_YEARS.format(period=two_years(period)),
        THROUGH,
        TRANSFERS,
        OUTSIDE,
    ]
    return CandidateResult(
        period=two_years(period),
        edition=table.edition.isoformat() if table.edition else None,
        total=len(rows),
        candidates=[_money(row, elections) for row in shown],
        linked_pacs=linked[:MAX_LINKED],
        units=UNITS,
        citation=table.citation("all candidates file", period),
        warnings=warnings,
        provenance=table.provenance,
    )
