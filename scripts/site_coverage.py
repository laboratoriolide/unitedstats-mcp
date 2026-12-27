"""What the server covers and what it lacks, as rows of the website's tools page.

The topics, the tools of each one, the years and the gaps come from the planner. The
names in Spanish, the places and a question to ask come from site/coverage.toml, and the
gaps in Spanish from site/content.toml. `check` compares those files with the code, so a
page that no longer says what the server does is never built.
"""

import json
import re
import tomllib
from collections.abc import Sequence
from html import escape
from pathlib import Path
from typing import Any, NamedTuple

from unitedstats.census import questions
from unitedstats.census.constants import STATE_FIPS
from unitedstats.core import keys, search
from unitedstats.dhs.constants import DEMONYMS
from unitedstats.planner import nearest, spanish, topics
from unitedstats.planner.dates import Source
from unitedstats.planner.tools import plan_query

FILE = Path(__file__).parent.parent / "site" / "coverage.toml"
# How a place is called on the page, and the words a tool's text has if it gives it. The
# nation needs none: many tools give it without saying so.
PLACES = {
    "nation": ("Nation", "País", ""),
    "region": ("Regions", "Regiones", "regions?|divisions?"),
    "state": ("States", "Estados", "states?"),
    "metro": ("Metro areas", "Áreas metropolitanas", "metros?|metro areas?"),
    "county": ("Counties", "Condados", "county|counties"),
    "city": ("Cities and towns", "Ciudades y pueblos", "places|city"),
    "country": (
        "Foreign countries",
        "Países extranjeros",
        "country|countries|citizenships?",
    ),
    "bank": (
        "Each bank or credit union",
        "Cada banco o cooperativa",
        "banks?|credit unions?",
    ),
}
# The topics that a person's own key turns on are gaps for everyone else, and point to
# where to get the key.
LOCKED = tuple(
    topics.Gap(
        topic.label,
        topic.terms,
        keys.KEYS[topic.key].agency,
        keys.KEYS[topic.key].signup,
    )
    for topic in topics.TOPICS
    if topic.key
)
LACKS = (*topics.NOT_COVERED, *LOCKED)
# Shares of the best match under which the others are left out.
CLOSE = 0.3


class Row(NamedTuple):
    label: str
    block: dict[str, Any]
    tools: list[str]


def tools_of(label: str, block: dict[str, Any]) -> list[str]:
    """The tools the planner names for the example question, and those added by hand."""
    if "tools" in block:
        return block["tools"]
    planned = [
        step.tool
        for question in (block.get("ask_en"), block.get("ask_es"))
        if question
        for topic in plan_query(question).topics
        if topic.label == label
        for step in topic.steps
    ]
    return list(dict.fromkeys([*planned, *block.get("also", [])]))


def read(path: Path = FILE) -> tuple[dict[str, Any], list[Row]]:
    """The subjects, and a row for each block."""
    blocks = tomllib.loads(path.read_text(encoding="utf-8"))
    subjects = blocks.pop("subjects")
    rows = [
        Row(label, block, tools_of(label, block)) for label, block in blocks.items()
    ]
    return subjects, rows


def source(name: str) -> Source | None:
    found = topics.SERIES_TOOLS.get(name) or getattr(topics, name, None)
    return found if isinstance(found, Source) else None


def span(block: dict[str, Any], place: str) -> tuple[int, int | None] | str:
    """The first year and the last one, or 'series' or 'newest'."""
    years = block[place]
    if isinstance(years, int):
        return years, None
    if isinstance(years, list):
        return years[0], years[1]
    found = source(years)
    if found is None:
        return years
    return found.first, found.known if block.get("ends") else None


def text_of(tool: Any) -> str:
    return search.searchable(tool).lower()


def check(
    subjects: dict[str, Any],
    rows: Sequence[Row],
    tools: Sequence[Any],
    gaps: dict[str, str],
) -> list[str]:
    """What the files say and the code does not, or the other way round."""
    texts = {tool.name: text_of(tool) for tool in tools}
    problems = [
        f"The tool {tool.name} has no description: write its docstring."
        for tool in tools
        if not (tool.description or "").strip()
    ]
    named = {row.label for row in rows}
    known = {topic.label for topic in topics.TOPICS if not topic.key}
    problems += [
        f'site/coverage.toml has no block ["{label}"] for this topic of the planner.'
        for label in sorted(known - named)
    ]
    problems += [
        f'site/content.toml has no Spanish name for "{gap.label}" in [gaps].'
        for gap in LACKS
        if gap.label not in gaps
    ]
    listed = {gap.label for gap in LACKS}
    problems += [
        f'site/content.toml names "{label}" in [gaps], and the planner does not.'
        for label in gaps
        if label not in listed
    ]
    for label, block, own in rows:
        where = f'site/coverage.toml, ["{label}"]'
        if label not in known and "tools" not in block:
            problems.append(f"{where}: the planner has no such topic.")
            continue
        if missing := {"subject", "es", "ask_en", "ask_es"} - block.keys():
            problems.append(f"{where}: add {', '.join(sorted(missing))}.")
            continue
        if block["subject"] not in subjects:
            problems.append(f"{where}: no subject {block['subject']!r}.")
        if not own or (unknown := set(own) - texts.keys()):
            problems.append(
                f"{where}: the server has no {', '.join(sorted(unknown))}."
                if own
                else f"{where}: the planner names no tool for its questions."
            )
            continue
        text = " ".join(texts[tool] for tool in own)
        for place, (_, _, words) in PLACES.items():
            if place not in block:
                continue
            if words and not re.search(rf"\b(?:{words})\b", text):
                problems.append(f"{where}: its tools do not mention {place}.")
            years = block[place]
            if isinstance(years, str):
                if years not in ("series", "newest") and source(years) is None:
                    problems.append(f"{where}: topics.py has no Source {years}.")
                continue
            for year in years if isinstance(years, list) else [years]:
                if str(year) not in text:
                    problems.append(f"{where}: its tools do not mention {year}.")
        for year in re.findall(r"\b(?:1[789]|20)\d\d\b", block.get("note_en", "")):
            if year not in text:
                problems.append(f"{where}: its tools do not mention {year}.")
    return problems


def years_text(years: tuple[int, int | None] | str, lang: str) -> str:
    english = lang == "en"
    if years == "newest":
        return "newest figures only" if english else "solo las cifras más recientes"
    if isinstance(years, str):
        return "years vary by series" if english else "los años varían según la serie"
    first, last = years
    if last:
        return f"{first} to {last}" if english else f"de {first} a {last}"
    return f"since {first}" if english else f"desde {first}"


def places_text(block: dict[str, Any], lang: str) -> str:
    """'Nation: 1900 to 2025', with the places that share their years on one line."""
    lines: dict[Any, list[str]] = {}
    for place, names in PLACES.items():
        if place in block:
            name = names[lang != "en"]
            lines.setdefault(span(block, place), []).append(name)
    return "".join(
        f"<li>{', '.join([names[0], *(n.lower() for n in names[1:])])}: "
        f"{years_text(years, lang)}</li>"
        for years, names in lines.items()
    )


def _row(number: int, row: Row, lang: str) -> str:
    label, block, tools = row
    name = label if lang == "en" else block["es"]
    ask, uses = {"en": ("Ask", "Uses"), "es": ("Pregunta", "Usa")}[lang]
    note = block.get(f"note_{lang}", "")
    links = ", ".join(f'<a href="#{tool}"><code>{tool}</code></a>' for tool in tools)
    places = " ".join(place for place in PLACES if place in block)
    where = places_text(block, lang)
    return (
        f'<li class="topic" data-n="{number}" data-subject="{block["subject"]}" '
        f'data-places="{places}"><div><h4>{escape(name)}</h4>'
        f"<p>{ask}: <q>{escape(block[f'ask_{lang}'])}</q></p></div><div>"
        + (f'<ul class="where">{where}</ul>' if where else "")
        + (f"<p>{escape(note)}</p>" if note else "")
        + f'<p class="uses">{uses} {links}</p></div></li>'
    )


def subject_groups(subjects: dict[str, Any], rows: Sequence[Row], lang: str) -> str:
    groups = []
    for key, name in subjects.items():
        own = [
            _row(n, row, lang)
            for n, row in enumerate(rows)
            if row.block["subject"] == key
        ]
        groups.append(
            f'<div class="group" id="subject-{key}"><h3>{escape(name[lang])}</h3>'
            f'<ul class="topics">{"".join(own)}</ul></div>'
        )
    return "\n".join(groups)


def subject_links(subjects: dict[str, Any], lang: str) -> str:
    return "".join(
        f'<li><a href="?subject={key}#subject-{key}">{escape(name[lang])}</a></li>'
        for key, name in subjects.items()
    )


def place_options(lang: str) -> str:
    return "".join(
        f'<option value="{place}">{names[lang != "en"]}</option>'
        for place, names in PLACES.items()
    )


def place_rules() -> str:
    """The place filter without JavaScript, in browsers that know :has()."""
    return "".join(
        f'main:has(option[value="{place}"]:checked) '
        f'.topic:not([data-places~="{place}"]){{display:none}}'
        for place in PLACES
    )


def gap_rows(start: int, names: dict[str, str], lang: str) -> str:
    """The gaps, numbered after the topics as in the search index."""
    lacks, look, locked, get_key = {
        "en": ("Not covered:", "Look at:", "Needs a key:", "Free key:"),
        "es": ("Sin datos:", "Mira en:", "Necesita una clave:", "Clave gratuita:"),
    }[lang]
    return "".join(
        f'<li class="gap" data-n="{start + n}"><h3>'
        f'<span class="no">{locked if gap in LOCKED else lacks}</span> '
        f"{escape(gap.label if lang == 'en' else names[gap.label])}</h3>"
        f'<p>{get_key if gap in LOCKED else look} <a href="{gap.url}" lang="en">{escape(gap.agency)}</a></p></li>'
        for n, gap in enumerate(LACKS)
    )


def everyday_words() -> dict[str, str]:
    """Words of a visitor -> the ones of the rows: Spanish ones and names of places."""
    known = search.EVERYDAY | search.SPANISH
    for name in (*questions.PARTNERS, *DEMONYMS):
        # "Ecuador" finds what comes by country, and "Korea" stands for "South Korea".
        known.setdefault(search.words(name)[-1], "country")
    for name in STATE_FIPS:
        known.setdefault(search.words(name)[-1], "state")
    for line in f"{spanish.WORDS}{spanish.PLACES}".splitlines():
        word, bar, english = line.partition(" | ")
        if bar and re.fullmatch("[a-z]{3,}@?", word):
            english = " ".join(search.words(english))
            # "alemania | Germany" ends as "country" too.
            for plain in search.words(word.replace("@", "o")):
                known.setdefault(plain, known.get(english, english))
    return known


def index(rows: Sequence[Row], gaps: dict[str, str]) -> search.Index:
    """The server's own ranking (core/search.py) over the topics, then the gaps."""
    found = search.Index(_texts(rows, gaps))
    for n, row in enumerate(rows):
        if row.block["subject"] == "work":
            # "GDP" asks for its growth, not for how past estimates were revised.
            found.norms[n] *= 2
    return found


def _texts(rows: Sequence[Row], gaps: dict[str, str]) -> list[str]:
    """What each row is found by: its names, its questions and the planner's words."""
    entries = {e.label: e for e in (*topics.TOPICS, *topics.NOT_COVERED)}

    def words(label: str) -> str:
        entry = entries.get(label)
        if entry is None:
            return ""
        hints = nearest.HINTS.get(label, "")
        return f"{' '.join(entry.terms)} {hints}"

    texts = []
    for label, block, tools in rows:
        names = f"{label} {block['es']} " * search.NAME_WEIGHT
        texts.append(
            f"{names} {block['ask_en']} {block['ask_es']} "
            f"{' '.join(tools).replace('_', ' ')} {words(label)} "
            f"{' '.join(place for place in PLACES if place in block)} "
            f"{block.get('words', '')}"
        )
    for gap in LACKS:
        names = f"{gap.label} {gaps[gap.label]} " * search.NAME_WEIGHT
        texts.append(f"{names} {words(gap.label)}")
    return texts


def search_index(rows: Sequence[Row], gaps: dict[str, str]) -> str:
    """The index, as data for site/assets/site.js."""
    found = index(rows, gaps)
    known = {k: search.words(v) for k, v in everyday_words().items()}
    # An entry whose words are in no row changes nothing.
    held = found.holding.keys()
    data = {
        "counts": found.counts,
        "norms": [round(norm, 4) for norm in found.norms],
        "known": {k: v for k, v in known.items() if held & set(v)},
        "stop": sorted(search.STOP_WORDS),
        "repeat": search.REPEAT,
        "close": CLOSE,
    }
    return json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
