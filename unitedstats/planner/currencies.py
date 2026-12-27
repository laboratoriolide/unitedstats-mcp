"""Finds the currencies a question names and their exchange rates in the H.10 release."""

import re
from collections.abc import Callable

EURO_AREA = (
    "Austria|Belgium|Bulgaria|Croatia|Cyprus|Estonia|Finland|France|Germany|Greece"
    "|Ireland|Italy|Latvia|Lithuania|Luxembourg|Malta|Netherlands|Portugal|Slovakia"
    "|Slovenia|Spain"
)
# Series, with * for how often -> the currency in lowercase, and its countries.
RATES = {
    "RXI$US_N.*.EU": (r"\beuros?\b|\beuro ?(?:area|zone)\b", EURO_AREA),
    "RXI$US_N.*.UK": (r"\b(?:british|uk) pounds?\b|\bsterling\b", "United Kingdom"),
    "RXI$US_N.*.AL": (r"\baustralian dollars?\b", "Australia"),
    "RXI$US_N.*.NZ": (r"\bnew zealand dollars?\b", "New Zealand"),
    "RXI_N.*.JA": (r"\byen\b", "Japan"),
    "RXI_N.*.CA": (r"\bcanadian dollars?\b", "Canada"),
    "RXI_N.*.MX": (r"\bpesos?\b", "Mexico"),
    "RXI_N.*.CH": (r"\b(?:yuan|renminbi)\b", "China"),
    "RXI_N.*.BZ": (r"\bbrazilian reai?[ls]s?\b", "Brazil"),
    "RXI_N.*.IN": (r"\bindian rupees?\b", "India"),
    "RXI_N.*.KO": (r"\bkorean won\b", "South Korea"),
    "RXI_N.*.SZ": (r"\bswiss francs?\b", "Switzerland"),
    "RXI_N.*.SD": (r"\bswedish kron(?:a|or)\b", "Sweden"),
    "RXI_N.*.NO": (r"\bnorwegian kron(?:e|er)\b", "Norway"),
    "RXI_N.*.DN": (r"\bdanish kron(?:e|er)\b", "Denmark"),
    "RXI_N.*.SF": (r"\brand\b", "South Africa"),
    "RXI_N.*.SI": (r"\bsingapore dollars?\b", "Singapore"),
    "RXI_N.*.HK": (r"\bhong kong dollars?\b", "Hong Kong"),
    "RXI_N.*.TA": (r"\btaiwan(?:ese)? dollars?\b", "Taiwan"),
    "RXI_N.*.TH": (r"\bbaht\b", "Thailand"),
    "RXI_N.*.MA": (r"\bringgit\b", "Malaysia"),
    "RXI_N.*.SL": (r"\bsri lankan? rupees?\b", "Sri Lanka"),
    "RXI_N.*.VE": (r"\bbol[ií]var(?:e?s)?\b", "Venezuela"),
}
BROAD_INDEX = "JRXWTFB_N.*"
# Without a currency in the question: the dollar index, the euro and the yen.
USUAL = [BROAD_INDEX, "RXI$US_N.*.EU", "RXI_N.*.JA"]
# Common ones that H.10 leaves out.
ABSENT = re.compile(
    r"\b(?:argentin\w+|colombian?|chilean?|cuban?|dominican|philippine|uruguayan?) "
    r"pesos?\b|\brubles?\b|\bliras?\b|\bzlot(?:y|ys)\b|\bforints?\b|\bshekels?\b"
    r"|\briyals?\b|\bdirhams?\b|\bbitcoins?\b"
)


def named(
    question: str, countries: Callable[[str], list[str] | None]
) -> tuple[list[str], list[str]]:
    """The series of the question, and the currencies or countries that have none."""
    text = question.lower()
    absent = [match[0] for match in ABSENT.finditer(text)]
    text = ABSENT.sub(" ", text)
    places = [] if absent else countries(question) or []
    if places and "Mexico" not in places:
        # "How many pesos is a dollar in Chile?" is not about the Mexican one.
        text = re.sub(r"(?<!mexican )\bpesos?\b", " ", text)
    found = [
        series
        for series, (words, homes) in RATES.items()
        if re.search(words, text) or set(homes.split("|")) & set(places)
    ]
    known = {home for _, homes in RATES.values() for home in homes.split("|")}
    absent += [place for place in places if place not in known]
    if re.search(r"\bindex\b|\bstrong|\bweak", text):
        found.insert(0, BROAD_INDEX)
    return found, absent
