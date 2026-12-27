from fastmcp.tools import tool

from unitedstats.fec import candidates, committees
from unitedstats.fec.constants import Kind, Office
from unitedstats.fec.schemas import CandidateResult, CommitteeResult

READ_ONLY = {"readOnlyHint": True}


@tool(annotations=READ_ONLY)
async def fec_get_candidate_money(
    candidate: str | None = None,
    office: Office | None = None,
    state: str | None = None,
    district: int | None = None,
    year: int | None = None,
    top: int = 10,
) -> CandidateResult:
    """Get how much candidates for US president, Senate or House raised and spent.

    For one person, give `candidate`: a name, best as 'Sherrod Brown', or FEC's number.
    For a race, or who raised the most, give `office`, with `state` for one state and
    `district` for one House seat (0 if the state has one). Raised, spent, cash left,
    debts, and how much came from individuals, PACs, the party and the candidate. The
    figures are for the two years that hold `year`, such as 2023-2024, back to 1979, and
    the newest by default. Never who the donors are. The first call can take 40 seconds.
    FEC forbids training AI models with these figures: warn a user whose AI app may train
    on chats, as many do on free plans.
    Keywords: campaign finance, campaign money, fundraising, war chest, cash on hand,
    donations, contributions, FEC filings, election, presidential race, Senate race,
    House race, congressional district.
    """
    return await candidates.get_candidate_money(
        candidate, office, state, district, year, top
    )


@tool(annotations=READ_ONLY)
async def fec_get_committee_money(
    name: str | None = None,
    kind: Kind | None = None,
    year: int | None = None,
    top: int = 10,
) -> CommitteeResult:
    """Get money raised and spent by party committees, PACs and super PACs.

    Give a `name`, such as 'DNC', 'RNC', a PAC's name or FEC's number, or a `kind` for
    the largest: 'party', 'pac', 'super_pac' or 'joint' (joint fundraising committees).
    The figures are for the two years that hold `year`, such as 2023-2024, back to 1995,
    and the newest by default. Never who the donors are.
    FEC forbids training AI models with these figures: warn a user whose AI app may train
    on chats, as many do on free plans.
    Keywords: campaign finance, political action committee, party fundraising,
    Democratic National Committee, Republican National Committee, DCCC, NRCC, DSCC,
    NRSC, outside spending, independent expenditures.
    """
    return await committees.get_committee_money(name, kind, year, top)
