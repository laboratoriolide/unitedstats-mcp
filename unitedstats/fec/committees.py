"""The money of party committees and PACs over two years."""

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.fec import files
from unitedstats.fec.candidates import (
    BROKEN,
    MAX_TOP,
    THROUGH,
    TRANSFERS,
    absent_warning,
)
from unitedstats.fec.constants import (
    DESIGNATIONS,
    FIRST_COMMITTEES,
    JOINT,
    KINDS,
    NATIONAL_PARTY,
    NO_TRAINING,
    PARTY,
    SUPER_PAC,
    UNITS,
    Kind,
)
from unitedstats.fec.files import COMMITTEE_ID, Committee, two_years
from unitedstats.fec.schemas import CommitteeMoney, CommitteeResult

PACS = ("N", "Q", "V", "W")
TITLES: dict[Kind, str] = {
    "party": "party committees",
    "pac": "PACs other than super PACs",
    "super_pac": "super PACs",
    "joint": "joint fundraising committees",
}
PASSED_ON = (
    "Do not add committees up. They pass money on to each other, and some collect gifts "
    "for others, so the same dollar can be in several totals."
)
PARTIES = (
    "Each row is one committee, not a whole party. FEC's list also has the committees of "
    "inaugurations and party conventions."
)
WAS_CAMPAIGN = (
    "A PAC may have been a candidate's campaign committee for part of the two years. FEC "
    "counts all its money of the period here."
)


def is_kind(row: Committee, kind: Kind) -> bool:
    if row.designation == JOINT:
        return kind == "joint"
    types = {"party": PARTY, "pac": PACS, "super_pac": SUPER_PAC, "joint": ()}
    return row.kind in types[kind]


def find_number(name: str) -> str | None:
    """'DNC' or 'C00010603' -> 'C00010603'."""
    text = " ".join(name.split())
    if COMMITTEE_ID.fullmatch(text.upper()):
        return text.upper()
    return NATIONAL_PARTY.get(text.lower())


def _named(rows: tuple[Committee, ...], name: str) -> list[Committee]:
    if number := find_number(name):
        return [row for row in rows if row.number == number]
    asked = files.words(name)
    if not 3 <= len(name.strip()) <= 100 or not asked:
        raise InvalidInput("Give the committee's name, or FEC's number: C00010603.")
    return [row for row in rows if asked <= files.words(row.name)]


def _money(row: Committee) -> CommitteeMoney:
    return CommitteeMoney(
        committee_id=row.number,
        name=row.name,
        kind=f"{KINDS[row.kind]}, {DESIGNATIONS.get(row.designation, 'other')}",
        raised=row.raised,
        spent=row.spent,
        cash_left=row.cash_left,
        debts=row.debts,
        from_individuals=row.from_individuals,
        from_committees=row.from_committees,
        to_committees=row.to_committees,
        independent_spending=row.independent_spending,
        transfers_in=row.transfers_in,
        transfers_out=row.transfers_out,
        covers_to=row.covers_to,
        adds_up=files.adds_up(row),
    )


async def get_committee_money(
    name: str | None = None,
    kind: Kind | None = None,
    year: int | None = None,
    top: int = 10,
) -> CommitteeResult:
    if (name is None) == (kind is None):
        raise InvalidInput("Give a `name` or a `kind`, and not both.")
    if not 1 <= top <= MAX_TOP:
        raise InvalidInput(f"`top` goes from 1 to {MAX_TOP}.")
    period = files.check_period(year, FIRST_COMMITTEES)
    table = await files.committees(period)
    if kind is not None:
        rows = [row for row in table.rows if is_kind(row, kind)]
        title = TITLES[kind]
    else:
        rows = _named(table.rows, name or "")
        title = "PAC and party summary file"
    if not rows:
        raise NotFound(
            f"FEC's file of PACs and party committees for {two_years(period)} has no "
            f"{TITLES[kind] if kind else repr((name or '')[:60])}. Try fewer words, or "
            "another `year`: names change. Campaign committees are not here: "
            "fec_get_candidate_money has them, by candidate."
        )
    rows.sort(key=lambda row: -(row.raised or 0))
    shown = rows[:top]
    warnings = [NO_TRAINING]
    if name is not None and len(rows) > 1:
        warnings.append(
            f"{len(rows)} committees match. Different groups can have similar names: "
            "check which one is meant, and pass its committee_id as `name`."
        )
    if any(row.raised is None for row in shown):
        warnings.append("A committee without figures sent no report: it is not zero.")
    if broken := [row.name for row in shown if files.adds_up(row) is False]:
        warnings.append(BROKEN.format(names="; ".join(broken)))
    if any(is_kind(row, "party") for row in shown):
        warnings.append(PARTIES)
    if any(is_kind(row, "pac") for row in shown):
        warnings.append(WAS_CAMPAIGN)
    warnings += [
        *absent_warning(table.absent),
        f"The figures cover the two years {two_years(period)} together.",
        THROUGH,
        TRANSFERS,
        PASSED_ON,
    ]
    return CommitteeResult(
        period=two_years(period),
        edition=table.edition.isoformat() if table.edition else None,
        total=len(rows),
        committees=[_money(row) for row in shown],
        units=UNITS,
        citation=table.citation(f"PAC and party summary file, {title}", period)
        if kind
        else table.citation(title, period),
        warnings=warnings,
        provenance=table.provenance,
    )
