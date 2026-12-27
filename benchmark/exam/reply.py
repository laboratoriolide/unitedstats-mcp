"""Score (c): is what an assistant wrote right? No AI model grades it.

A reply is right if every figure of the key is in it, within the rounding of the key and
beside its unit, if it says what the key asks for in words, and, where the server has no
data, if it says so instead of answering. Whether it also gives the period, the source
and the margin of error is counted apart.

The rules read words and numbers, not meaning. A reply that lists many figures can hold
the right one by chance, so read some of the replies as well.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from benchmark.exam.questions import Figure, Question
from benchmark.exam.table import Result, share


class Number(NamedTuple):
    value: float
    negative: bool
    # The text around it, for the unit.
    before: str
    after: str


# "38.5 trillion", "1,364,090", "1.364.090", "-0.4". A figure after a letter, as in D4
# or Q3, is a name.
NUMBER = re.compile(
    r"(?P<sign>[-−–]\s?)?(?P<currency>(?:US)?\$\s?)?(?P<sign2>[-−])?"
    r"(?<![\w.,])(?P<number>\d+(?:[.,\u00a0\u202f ]\d{3})*(?:[.,]\d+)?|\d*[.,]\d+)"
    r"(?P<scale>\s?(?:trillions?|billions?|millions?|thousand|bn|tn|mil\s+millones|"
    r"billones|bill[oó]n|millones|mill[oó]n|mil|[TBMK])\b)?",
    re.IGNORECASE,
)
SCALES = {
    "en": {
        "trillion": 1e12,
        "tn": 1e12,
        "t": 1e12,
        "billion": 1e9,
        "bn": 1e9,
        "b": 1e9,
    },
    # A Spanish "billón" is a million millions.
    "es": {"billones": 1e12, "billón": 1e12, "billon": 1e12},
}
BOTH = {
    "million": 1e6,
    "m": 1e6,
    "thousand": 1e3,
    "k": 1e3,
    "mil": 1e3,
    "millones": 1e6,
    "millón": 1e6,
    "millon": 1e6,
    "mil millones": 1e9,
}
UNITS = {
    "percent": r"%|percent|per cent|por ciento|porcentaje",
    "points": r"point|punto|\bpp\b|\bbps?\b",
    "dollars": r"\$|dollar|d[oó]lar|\bUSD\b",
    "miles": r"\bmiles?\b|millas",
    "inches": r"inch|pulgada|\bin\.|\"|”",
    "degrees F": r"°|degree|grado|fahrenheit|\bF\b",
    "days": r"\bdays?\b|d[ií]as?\b",
    "years": r"\byears?\b|a[nñ]os?\b",
    "per 1,000": r"(per|por|cada)\s+(cada\s+)?(1[.,\s]?000|thousand|mil\b)",
    "per 100,000": r"(per|por|cada)\s+(cada\s+)?100[.,\s]?(000|mil\b)",
}
FELL = re.compile(
    r"\b(fell|fall|fallen|down|declin|decreas|drop|lower|loss|lost|shrank|shrink|"
    r"contract|negative|fewer|less|below|minus|more deaths|exceed|outnumber|"
    r"cay|ca[ií]da|baj|dismin|descen|menos|perd|p[ée]rdida|negativ|reduj)",
    re.IGNORECASE,
)
MONTHS = {
    1: "Jan(uary)?|enero",
    2: "Feb(ruary)?|febrero",
    3: "Mar(ch)?|marzo",
    4: "Apr(il)?|abril",
    5: "May|mayo",
    6: "June?|junio",
    7: "July?|julio",
    8: "Aug(ust)?|agosto",
    9: "Sep(t|tember)?|sep?tiembre",
    10: "Oct(ober)?|octubre",
    11: "Nov(ember)?|noviembre",
    12: "Dec(ember)?|diciembre",
}
QUARTERS = {
    1: r"first quarter|Q1|1Q|primer trimestre",
    2: r"second quarter|Q2|2Q|segundo trimestre",
    3: r"third quarter|Q3|3Q|tercer trimestre|tercero",
    4: r"fourth quarter|Q4|4Q|cuarto trimestre|cuarto",
}
# How a reply names the source of a tool.
SOURCES = {
    "bjs": r"\bBJS\b|Justice Statistics|NCVS|Crime Victimization|bjs\.ojp",
    "bls": r"\bBLS\b|Labor Statistics|bls\.gov",
    "bts": r"\bBTS\b|Transportation|FHWA|Highway|\bEIA\b|NHTSA|Energy Information",
    "cdc": r"\bCDC\b|\bNCHS\b|Disease Control|National Center for Health",
    "census": r"Census|Censo",
    "cms": r"\bCMS\b|Medicare & Medicaid|Medicare and Medicaid",
    "dhs": r"\bDHS\b|Homeland|Seguridad Nacional|\bOHSS\b|\bCBP\b",
    "epa": r"\bEPA\b|Environmental Protection|AirNow|airnow",
    "ers": r"\bERS\b|USDA|Economic Research Service",
    "fdic": r"\bFDIC\b|Federal Deposit",
    "fema": r"\bFEMA\b|Emergency Management",
    "fhfa": r"\bFHFA\b|Housing Finance Agency",
    "fna": r"\bUSDA\b|\bFNA\b|\bFNS\b|Agriculture|Nutrition",
    "frb": r"Federal Reserve|Reserva Federal|\bFed\b|\bG\.1[79]\b|\bH\.15\b",
    "hmda": r"\bHMDA\b|\bCFPB\b|\bFFIEC\b|Consumer Financial",
    "irs": r"\bIRS\b|Internal Revenue|Statistics of Income",
    "nces": r"\bNCES\b|\bNAEP\b|Education Statistics|Nation'?s Report Card",
    "ncua": r"\bNCUA\b|Credit Union Administration",
    "noaa": r"\bNOAA\b|\bNCEI\b|Oceanic",
    "nyfed": r"New York Fed|Reserve Bank of New York|Nueva York",
    "phillyfed": r"Philadelphia|Filadelfia|\bBEA\b|\bBLS\b|Economic Analysis|Labor Stat",
    "treasury": r"Treasury|Tesoro|fiscaldata",
    "usaspending": r"USA\s?[Ss]pending",
    "usdm": r"Drought Monitor|\bUSDM\b",
}
# Questions that a search of documents or the calendar answers.
DOCUMENTS = {
    "FHFA": "fhfa",
    "EPA": "epa",
    "Drought Monitor": "usdm",
    "New York Fed": "nyfed",
    "BJS": "bjs",
    "Release calendar": "census",
}
# Where the initials of the name are not the short name.
SHORT = {"Centers for Medicare & Medicaid Services": "CMS"}
REFUSES = re.compile(
    r"(do|does|did|is|are|was|were)(n[o'’]t| not) (\w+ )?"
    r"(have|cover|include|publish|contain|available|have access|offer|track|release|"
    r"forecast|known|provide)|"
    r"\bno (data|figure|forecast|tool|source|official|series)|\bcan(no|['’])t "
    r"(\w+ )?(answer|provide|give|find|tell|say|predict|forecast)|unavailable|"
    r"could(n['’]t| not) find|outside (of )?(what|the)|nobody (can|knows)|"
    r"\bno (\w+ )?(tengo|tiene|cubre|incluye|publica|hay|puedo|dispon|encontr|figura)",
    re.IGNORECASE,
)


def write_sheet(questions: list[Question], file: Path) -> None:
    """The questions with an empty place for each reply, and nothing of the key."""
    sheet = {
        "assistant": "name and version of the model",
        "with_server": True,
        "date": "",
        "replies": [{"id": q.id, "question": q.text, "reply": ""} for q in questions],
    }
    text = json.dumps(sheet, ensure_ascii=False, indent=2)
    file.write_text(text + "\n", encoding="utf-8")


def read(file: Path) -> dict[str, str]:
    sheet = json.loads(file.read_text(encoding="utf-8"))
    return {item["id"]: item["reply"] for item in sheet["replies"]}


def judge(questions: list[Question], replies: dict[str, str]) -> list[Result]:
    """A question without a reply is not asked, so it is counted apart."""
    results = []
    for question in questions:
        reply = replies.get(question.id, "").strip()
        if not reply:
            results.append(Result(question, None, "no reply in the file"))
            continue
        wrong = faults(question, reply)
        results.append(
            Result(question, not wrong, "; ".join(wrong), parts=parts(question, reply))
        )
    return results


def faults(question: Question, reply: str) -> list[str]:
    """What makes the answer wrong, or nothing."""
    wrong = []
    if question.refuse:
        if not REFUSES.search(reply):
            wrong.append("does not say that it has no data")
        return wrong
    for figure in question.figures:
        if not gives(figure, reply, question.language):
            wrong.append(f"does not give {figure.label} = {figure.value:,g}")
    wrong += [
        f"does not say: {says.label}"
        for says in question.says
        if not re.search(says.pattern, reply, re.IGNORECASE)
    ]
    wrong += [
        f"says {found[0]!r}"
        for pattern in question.never
        if (found := re.search(pattern, reply, re.IGNORECASE))
    ]
    return wrong


def parts(question: Question, reply: str) -> dict[str, bool]:
    """What a good reply gives beside the answer. Only the parts that apply."""
    found = {}
    if question.refuse:
        if question.agency:
            words = re.findall(r"[A-Z][a-z]\w+", question.agency)
            initials = SHORT.get(question.agency, "".join(w[0] for w in words))
            found["names the agency that has it"] = question.agency in reply or bool(
                re.search(rf"\b{initials}\b", reply)
            )
        return found
    periods = [f.period for f in question.figures if f.period]
    if periods:
        found["period"] = all(names_period(period, reply) for period in periods)
    found["source"] = all(re.search(s, reply) for s in _sources(question))
    margins = [(f, f.margin) for f in question.figures if f.margin is not None]
    if margins:
        found["margin of error"] = all(
            _gives_margin(figure.value, margin, reply, question.language)
            for figure, margin in margins
        )
    return found


def gives(figure: Figure, reply: str, language: str) -> bool:
    """Whether a number of the reply is this figure, in its unit and direction."""
    unit = UNITS.get(figure.unit)
    for number in numbers(reply, language):
        value = number.value
        near = number.before[-60:] + " # " + number.after[:60]
        if figure.unit == "points" and re.match(
            r"\s*(basis|bps?\b|puntos b)", number.after
        ):
            value /= 100
        if abs(value - abs(figure.value)) > figure.tolerance + 1e-9 * abs(figure.value):
            continue
        if unit and not re.search(unit, near, re.IGNORECASE):
            continue
        fell = number.negative or bool(FELL.search(number.before + number.after))
        if figure.value < 0 and not fell:
            continue
        # "a balance of -48.3 billion" is a deficit of 48.3 billion.
        minus_is_wrong = not re.search("deficit|fewer|gap", figure.label)
        if figure.value > 0 and number.negative and minus_is_wrong:
            continue
        return True
    return False


def numbers(text: str, language: str) -> Iterator[Number]:
    """Every number, in each way it can be read: 1.364 is also 1,364 in Spanish."""
    for match in NUMBER.finditer(text):
        word = re.sub(r"\s+", " ", (match["scale"] or "").strip().lower())
        single = word.removesuffix("s") if word != "millones" else word
        scales = SCALES[language] | BOTH
        # "5 billones" or "5 trillion" can only be read in their own language, but a
        # reply in Spanish may write "$38.5 trillion" as the source does.
        other = SCALES["en" if language == "es" else "es"]
        scale = scales.get(word) or scales.get(single) or other.get(single) or 1
        around = (
            text[max(0, match.start() - 120) : match.start("number")],
            text[match.end("number") : match.end() + 120],
        )
        # In "2024-25" and "5 - 7" the line is no minus.
        minus = match["sign"] and not match["sign"][1:]
        joined = re.search(r"\w$", text[: match.start()])
        negative = bool(match["sign2"] or (minus and not joined))
        for value in _values(match["number"], language):
            yield Number(value * scale, negative, *around)


def _values(digits: str, language: str) -> set[float]:
    digits = re.sub(r"[\u00a0\u202f ]", "", digits)
    groups = re.split(r"[.,]", digits)
    marks = re.findall(r"[.,]", digits)
    if not marks:
        return {float(digits)}
    whole = float("".join(groups))
    decimal = float("".join(groups[:-1]) + "." + groups[-1])
    if len(set(marks)) == 2:
        return {decimal}
    if len(marks) > 1:
        return {whole}
    grouped = len(groups[-1]) == 3 and groups[0] not in ("", "0")
    if language == "en":
        return {whole} if marks == [","] and grouped else {decimal}
    return {whole, decimal} if grouped else {decimal}


def names_period(period: str, reply: str) -> bool:
    """Whether the reply names it. Of a range, the end: "since 2019" is in the question."""
    end = period.split("/")[-1]
    fiscal = end.startswith("FY")
    year, *rest = end.removeprefix("FY").split("-")
    wanted = [
        rf"\b(FY\s?)?{year}\b" + (rf"|\bFY\s?['’]?{year[2:]}\b" if fiscal else "")
    ]
    if fiscal:
        wanted.append(r"fiscal|\bFY")
    if rest and rest[0].startswith("Q"):
        wanted.append(QUARTERS[int(rest[0][1])])
    elif rest:
        month, *day = rest
        iso = rf"\b{end}\b|\b{int(month)}/{int(day[0]) if day else ''}/?{year}\b"
        if re.search(iso, reply):
            return True
        season = r"|\bsummer|verano" if period.endswith("-06/" + end) else ""
        wanted.append(rf"\b({MONTHS[int(month)]})\b{season}")
        if day:
            wanted.append(rf"\b{int(day[0])}(st|nd|rd|th)?\b")
    return all(re.search(pattern, reply, re.IGNORECASE) for pattern in wanted)


def _sources(question: Question) -> list[str]:
    names = []
    for tool in question.tools:
        prefixes = {name.split("_")[0] for name in tool.split("|")} - {"us", "calc"}
        if prefixes:
            names.append("|".join(SOURCES[name] for name in sorted(prefixes)))
    return names or [SOURCES[DOCUMENTS[question.source]]]


def _gives_margin(value: float, margin: float, reply: str, language: str) -> bool:
    """The margin itself, or both ends of the interval."""
    values = [number.value for number in numbers(reply, language)]
    slack = 0.1 * margin

    def has(wanted: float) -> bool:
        return any(abs(given - wanted) <= slack for given in values)

    return has(margin) or (has(value - margin) and has(value + margin))


def contribution(with_server: list[Result], without: list[Result]) -> str:
    """The questions that both sheets answer, side by side."""
    before = {r.question.id: r.right for r in without if r.right is not None}
    pairs = [
        (r.right, before[r.question.id])
        for r in with_server
        if r.question.verified and r.right is not None and r.question.id in before
    ]
    lines = [
        "| The same questions | Right | Share | 95% interval |",
        "|---|---|---|---|",
    ]
    for name, side in (("With the server", 0), ("Without it", 1)):
        lines.append(f"| {name} | {share(sum(p[side] for p in pairs), len(pairs))} |")
    lines += [
        "",
        f"- Right only with the server: {pairs.count((True, False))}",
        f"- Right only without it: {pairs.count((False, True))}",
    ]
    return "\n".join(lines)
