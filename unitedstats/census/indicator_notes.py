"""What Census says must go with new home sales and business applications."""

from collections.abc import Iterable

# census.gov/construction/pdf/nrs_vs_existing.pdf and nrs_cancellations.pdf, read
# 2026-12-25.
NEW_HOMES_ONLY = (
    "These are new single-family houses built for sale, counted when a contract is "
    "signed or a deposit taken, even if it is cancelled later. Existing homes are not "
    "in them: the National Association of Realtors counts those, at closing."
)
# The release of 2026-12-23 (census.gov/construction/nrs/pdf/newressales.pdf).
SMALL_SAMPLE = (
    "RESSALES comes from a small sample. A change from one month to the next is often "
    "within its margin of error, which is in Census's release and not in this file. "
    "Census says a trend takes 4 months to show."
)
PRICES = (
    "RESSALES prices are not adjusted for season. They also move with the size and "
    "region of the houses sold, so a change is not that of the price of one house."
)
# The release of 2026-12-11 (census.gov/econ/bfs/pdf/bfs_current.pdf) and
# census.gov/econ/bfs/technicaldocumentation/methodology.html, read 2026-12-25.
NOT_A_BUSINESS_YET = (
    "An application for a tax number (EIN) is not a business that opened. Census calls "
    "a business formed when it first owes payroll tax, which the BF_ series count."
)
APPLICATIONS = (
    "BFS: BA_HBA (high propensity to become an employer) is part of BA_BA, and BA_WBA "
    "(planned wages) and BA_CBA (corporations) are parts of BA_HBA, so never add them. "
    "The adjusted figures are the month's own count, not an annual rate."
)
APPLICATIONS_REVISED = (
    "BFS has no sampling error, because it counts tax records. Census revises the "
    "adjusted figures of the two months before in each release, and those of the same "
    "month and the month before of the prior year. It revises all of them once a year."
)
NO_INTERNET_SALES = (
    "BFS: since January 2026, BA_HBA and BA_CBA leave out corporations in internet "
    "sales, for all years, so earlier reports show other figures."
)
FORMATIONS = (
    "BFS: a formation is dated in the month of the application, not in the month the "
    "business started to pay wages. BF_PBF series are projections of a model, and "
    "BF_SBF series join the real count and, for the newest years, the projection."
)
# census.gov/econ/bfs/, read 2026-12-25.
OUTAGE = (
    "BFS: the IRS closed its online application from December 30, 2025 to January 5, "
    "2026, which affects the figure of December 2025."
)


def notes(names: Iterable[str], start: int, end: int) -> list[str]:
    """What an answer with these indicators and years must say."""
    kinds: dict[str, set[str]] = {}
    for name in names:
        program, _, kind, _, _ = name.split("/")
        kinds.setdefault(program, set()).add(kind)
    found = []
    if sales := kinds.get("RESSALES"):
        found += [f"RESSALES: {NEW_HOMES_ONLY}", SMALL_SAMPLE]
        if sales & {"MEDIAN", "AVERAG"}:
            found.append(PRICES)
    if businesses := kinds.get("BFS"):
        found += [f"BFS: {NOT_A_BUSINESS_YET}", APPLICATIONS, APPLICATIONS_REVISED]
        if businesses & {"BA_HBA", "BA_CBA"}:
            found.append(NO_INTERNET_SALES)
        if any(kind.startswith("BF_") for kind in businesses):
            found.append(FORMATIONS)
        if start <= 2026 and end >= 2025:
            found.append(OUTAGE)
    return found


def measure(name: str) -> str | None:
    """What check_answer says of a series that is easily taken for another."""
    program, _, kind, _, _ = name.split("/")
    if program == "RESSALES":
        return NEW_HOMES_ONLY
    if program == "BFS":
        return NOT_A_BUSINESS_YET if kind.startswith("BA_") else FORMATIONS
    return None
