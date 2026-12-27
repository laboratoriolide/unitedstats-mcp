"""Reads FEC figures again for check_answer."""

from unitedstats.answer_check.periods import parts
from unitedstats.answer_check.reading import pick, read_each, split_id
from unitedstats.answer_check.schemas import (
    Reading,
    ReadObservation,
    ReadSeries,
    Wanted,
)
from unitedstats.core.errors import InvalidInput, NotFound, UpstreamUnavailable
from unitedstats.core.models import Provenance
from unitedstats.fec import files
from unitedstats.fec.constants import (
    CANDIDATE_AMOUNTS,
    COMMITTEE_AMOUNTS,
    FIRST_COMMITTEES,
    UNITS,
)
from unitedstats.fec.files import CANDIDATE_ID, COMMITTEE_ID, Candidate, Committee

# Each is a file, and FEC asks for ten seconds between requests.
MAX_PERIODS = 5
FORM = "'S6OH00163/raised' or 'C00010603/spent'"
NOTE = (
    "The answer must say that this covers two years, not a whole campaign, and name any "
    "PAC in linked_pacs that is new: the candidate's money can be there."
)


async def _read(series_id: str, wanted: Wanted) -> tuple[ReadSeries, list[Provenance]]:
    number, name = split_id(series_id, 2, FORM)
    number = number.upper()
    is_candidate = bool(CANDIDATE_ID.fullmatch(number))
    if not is_candidate and not COMMITTEE_ID.fullmatch(number):
        raise InvalidInput(
            f"{number[:20]!r} is not a number of FEC. The results have it, as "
            "candidate_id or committee_id."
        )
    amounts = CANDIDATE_AMOUNTS if is_candidate else COMMITTEE_AMOUNTS
    field = pick(name, amounts, "figure of FEC")
    first = files.FIRST_YEAR if is_candidate else FIRST_COMMITTEES
    ends = {parts(period).year for period in wanted.periods}
    if wanted.changes:
        ends |= {end - 2 for end in ends if end - 2 >= first}
    ends = {files.check_period(end, first) for end in ends}
    if len(ends) > MAX_PERIODS:
        raise UpstreamUnavailable(
            f"One check reads at most {MAX_PERIODS} periods of a series of FEC."
        )
    found: dict[str, ReadObservation] = {}
    provenance, title = [], number
    for end in sorted(ends):
        table: files.Table[Candidate] | files.Table[Committee] = (
            await files.candidates(end) if is_candidate else await files.committees(end)
        )
        provenance.append(table.provenance)
        for row in table.rows:
            if row.number == number and getattr(row, field) is not None:
                over = (row.covers_to or "") >= f"{end}-12-31"
                partial = None if over else f"reports up to {row.covers_to}"
                found[files.two_years(end)] = ReadObservation(
                    getattr(row, field), partial=partial
                )
                title = f"{row.name}: {field}"
    if not found:
        raise NotFound(f"FEC's files of those two years have no {field} of {number}.")
    note = NOTE if is_candidate else None
    return ReadSeries(found, units=UNITS, title=title, note=note), provenance


async def read_series(wanted: dict[str, Wanted]) -> Reading:
    return await read_each(wanted, _read)
