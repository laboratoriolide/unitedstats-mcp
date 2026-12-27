from pydantic import BaseModel, Field

from unitedstats.core.models import Provenance
from unitedstats.fec.constants import Office

ADDS_UP = (
    "False if the cash at the start, plus raised, minus spent, is more than 5% away from "
    "cash_left: one of them has a mistake, or a report is missing."
)
THROUGH = "Last day of the latest report counted."


class _Money(BaseModel):
    raised: float | None = Field(description="Total receipts, loans included.")
    spent: float | None = Field(description="Total disbursements.")
    cash_left: float | None = Field(description="On the day in `covers_to`.")
    debts: float | None = Field(description="Owed on that day.")
    from_individuals: float | None = Field(
        description="A total. This server never gives who the donors are."
    )
    transfers_in: float | None = Field(
        description="From affiliated committees. Part of `raised`."
    )
    transfers_out: float | None = Field(
        description="To affiliated committees. Part of `spent`."
    )
    covers_to: str | None = Field(description=THROUGH)
    adds_up: bool | None = Field(description=ADDS_UP)


class CandidateMoney(_Money):
    candidate_id: str
    name: str
    office: Office
    state: str | None
    district: str | None
    party: str | None
    status: str | None = Field(description="Incumbent, challenger or open seat.")
    running_in: int | None = Field(description="Year of the election of the campaign.")
    from_pacs: float | None = Field(description="From PACs and other committees.")
    from_party: float | None = Field(description="From party committees.")
    from_candidate: float | None = Field(description="The candidate's own gifts.")
    candidate_loans: float | None = Field(description="Lent by the candidate.")


class LinkedPac(BaseModel):
    """A PAC that FEC links to a candidate. Its money is not in the candidate's row."""

    candidate_id: str
    candidate: str | None = Field(description="Null if the candidate has no row.")
    committee_id: str
    committee: str
    kind: str
    raised: float | None
    spent: float | None
    cash_left: float | None
    covers_to: str | None = Field(description=THROUGH)
    pac_before: bool | None = Field(
        description="Whether it was a PAC in the two years before too. False: it is new "
        "or was the campaign's own committee, whose money FEC then moved here."
    )


class _Result(BaseModel):
    period: str = Field(description="The two years, such as '2023-2024'.")
    edition: str | None = Field(description="Day FEC wrote the file of these figures.")
    total: int = Field(description="Rows that match, of which the answer has some.")
    units: str
    citation: str
    warnings: list[str]
    provenance: Provenance


class CandidateResult(_Result):
    candidates: list[CandidateMoney] = Field(description="Most raised first.")
    linked_pacs: list[LinkedPac]


class CommitteeMoney(_Money):
    committee_id: str
    name: str
    kind: str = Field(description="FEC's type and designation of the committee.")
    from_committees: float | None = Field(description="From PACs and other committees.")
    to_committees: float | None = Field(
        description="Given to candidates and other committees."
    )
    independent_spending: float | None = Field(
        description="Spent for or against candidates, apart from their campaigns."
    )


class CommitteeResult(_Result):
    committees: list[CommitteeMoney] = Field(description="Most raised first.")
