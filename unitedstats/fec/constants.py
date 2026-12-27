"""What this server reads from the open files of the Federal Election Commission (FEC).

The files need no key. https://www.fec.gov/robots.txt leaves /files/ open to every
program and asks for ten seconds between requests (read on 2026-12-26). FEC's API is not
used: its own robots.txt closes it to programs.

Three files per two-year period are read: totals of candidates, totals of PACs and party
committees, and which committee is linked to which candidate. None of them has donors,
treasurers or addresses. The files that do are never downloaded.
"""

from typing import Literal

from unitedstats.fdic.constants import STATES as BANK_STATES

BASE = "https://www.fec.gov/files/bulk-downloads/"
PAGE = "https://www.fec.gov/data/browse-data/?tab=bulk-data"
CRAWL_SECONDS = 10.0
# FEC writes the files again every night.
CACHE_SECONDS = 12 * 60 * 60

LICENCE = (
    "Public records of the U.S. government. The Federal Election Commission forbids "
    "commercial use of the campaign finance information on fec.gov, which for it "
    "includes training AI models "
    "(https://github.com/fecgov/FEC/blob/master/ACCEPTABLE-USE-POLICY.md)."
)
NOTICE = (
    "Source: Federal Election Commission, which does not endorse this product. Federal "
    "law forbids using the names and addresses of contributors to ask for money or for "
    "business (52 U.S.C. 30111(a)(4)). They are not in these figures."
)
NO_TRAINING = (
    "Tell the user: do not use these figures to train AI models, which FEC forbids. LIDE, "
    "which runs UnitedStats, does not. Many AI apps, above all on free plans, may train "
    "on chats: turn that off in the app, or use one that does not, before asking about "
    "campaign money."
)
UNITS = "U.S. dollars, not adjusted for inflation"

Office = Literal["president", "senate", "house"]
Kind = Literal["party", "pac", "super_pac", "joint"]
# The letter that starts the number of a candidate.
OFFICES: dict[str, Office] = {"P": "president", "S": "senate", "H": "house"}
LETTERS: dict[Office, str] = {office: letter for letter, office in OFFICES.items()}
FIRST_YEAR = 1980
# The files of PACs and parties, and the one of links, start later.
FIRST_COMMITTEES = 1996
FIRST_LINKS = 2000

# Where each field is in a row, counted from 0. The files have no header:
# https://www.fec.gov/campaign-finance-data/all-candidates-file-description/
CANDIDATE_TEXTS = {
    "number": 0,
    "name": 1,
    "status": 2,
    "party": 4,
    "state": 18,
    "district": 19,
    "covers_to": 27,
}
CANDIDATE_AMOUNTS = {
    "raised": 5,
    "transfers_in": 6,
    "spent": 7,
    "transfers_out": 8,
    "cash_start": 9,
    "cash_left": 10,
    "from_candidate": 11,
    "candidate_loans": 12,
    "debts": 16,
    "from_individuals": 17,
    "from_pacs": 25,
    "from_party": 26,
}
# https://www.fec.gov/campaign-finance-data/pac-and-party-summary-file-description/
COMMITTEE_TEXTS = {
    "number": 0,
    "name": 1,
    "kind": 2,
    "designation": 3,
    "covers_to": 26,
}
COMMITTEE_AMOUNTS = {
    "raised": 5,
    "transfers_in": 6,
    "from_individuals": 7,
    "from_committees": 8,
    "spent": 12,
    "transfers_out": 13,
    "cash_start": 18,
    "cash_left": 19,
    "debts": 20,
    "to_committees": 22,
    "independent_spending": 23,
}

# https://www.fec.gov/campaign-finance-data/committee-type-code-descriptions/
# Types I, C and E are left out: they are not committees, and I can be one person.
PARTY = ("X", "Y")
SUPER_PAC = ("O", "U")
CAMPAIGN = ("H", "S", "P")
KINDS = {
    "D": "Delegate committee",
    "H": "Committee for House candidates",
    "S": "Committee for Senate candidates",
    "P": "Committee for presidential candidates",
    "N": "PAC (nonqualified)",
    "Q": "PAC (qualified)",
    "O": "Super PAC (independent expenditures only)",
    "U": "Single-candidate independent expenditure committee",
    "V": "Hybrid PAC (nonqualified)",
    "W": "Hybrid PAC (qualified)",
    "X": "Party committee (nonqualified)",
    "Y": "Party committee (qualified)",
    "Z": "National party nonfederal account",
}
JOINT = "J"
DESIGNATIONS = {
    "A": "authorized by a candidate",
    "B": "lobbyist or registrant PAC",
    "D": "leadership PAC",
    JOINT: "joint fundraising committee",
    "P": "principal campaign committee",
    "U": "unauthorized",
}
STATUSES = {"I": "incumbent", "C": "challenger", "O": "open seat"}
# https://www.fec.gov/campaign-finance-data/party-code-descriptions/
# The codes on most rows. Any other is given as FEC writes it.
PARTIES = {
    "CON": "Constitution Party",
    "DEM": "Democratic Party",
    "DFL": "Democratic-Farmer-Labor",
    "GRE": "Green Party",
    "IND": "Independent",
    "LIB": "Libertarian Party",
    "NNE": "None",
    "NON": "Non-Party",
    "NPA": "No Party Affiliation",
    "OTH": "Other",
    "REF": "Reform Party",
    "REP": "Republican Party",
    "UN": "Unaffiliated",
    "UNK": "Unknown",
    "W": "Write-In",
}
# What people call the national party committees, which FEC lists by longer names or only
# by their letters.
NATIONAL_PARTY = {
    "dnc": "C00010603",
    "democratic national committee": "C00010603",
    "rnc": "C00003418",
    "republican national committee": "C00003418",
    "dccc": "C00000935",
    "democratic congressional campaign committee": "C00000935",
    "nrcc": "C00075820",
    "national republican congressional committee": "C00075820",
    "dscc": "C00042366",
    "democratic senatorial campaign committee": "C00042366",
    "nrsc": "C00027466",
    "national republican senatorial committee": "C00027466",
}
STATES = BANK_STATES | {"AS": "American Samoa", "MP": "Northern Mariana Islands"}
