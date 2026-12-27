"""Build the website into build/site: English at the root, Spanish under es/.

    uv run python -m scripts.build_site

site/pages/ holds the text, with each phrase as {en}English{es}Spanish{/}. The first
two lines of a page are its title and its description. The tools, the counts and the
benchmark results come from the server itself, run on the benchmark's saved replies,
and the examples from site/examples/, so the build needs no network.
"""

import asyncio
import importlib
import json
import re
import shutil
import tomllib
from datetime import date
from html import escape
from pathlib import Path
from typing import Any

from benchmark import wide
from benchmark.questions import QUESTIONS, percent_change
from benchmark.run import question_status, run, saved_replies
from scripts import barometer, site_coverage, site_files
from scripts.site_examples import EXAMPLES, Language, partners
from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.bls import client as bls
from unitedstats.calc.tools import calc_difference_test
from unitedstats.cdc import health_measures
from unitedstats.census.tools import census_get_acs
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import BUILDERS, reproduce_code
from unitedstats.server import mcp

ROOT = Path(__file__).parent.parent
SITE = ROOT / "site"
OUT = ROOT / "build" / "site"
REPO = "https://github.com/laboratoriolide/unitedstats-mcp"
SITE_URL = "https://laboratoriolide.github.io/unitedstats-mcp/"
# The public server, as in the README and docs/azure.md.
SERVER_URL = (
    "https://unitedstats-mcp.gentlecliff-3b1e258e.eastus.azurecontainerapps.io/mcp"
)
COMMAND = "uvx"
ARGS = ["--from", f"git+{REPO}", "unitedstats-mcp"]
LANGUAGES = ("en", "es")
AXIS = (1_000_000, 1_120_000)  # The survey chart, in people.
TICKS = (1_000_000, 1_100_000)
CPI_QUESTION = "How did consumer prices change in November 2026?"


def notices(content: Any) -> list[str]:
    """The statement each publisher requires, where it has one."""
    found = []
    for source in content["sources"]:
        name = source["prefix"].rstrip("_")
        constants = importlib.import_module(f"unitedstats.{name}.constants")
        if notice := getattr(constants, "NOTICE", None):
            # Only the New York Fed's has a blank, for the rates in the result.
            found.append(notice.replace("{names}", "reference rate"))
        if notice := getattr(constants, "DEBT_NOTICE", None):
            found.append(notice)  # The New York Fed's too, for household debt.
        # Census has a second one, for its data API.
        if notice := getattr(constants, "API_NOTICE", None):
            found.append(notice)
    # Another CDC center publishes the health of adults.
    return [*found, health_measures.NOTICE]


async def facts() -> dict[str, Any]:
    """Everything the pages take from the server."""
    with saved_replies():
        acs = await census_get_acs(["B03001_021"], years=[2024, 2025])
        check = await check_answer(
            CPI_QUESTION,
            [
                CitedFigure(
                    value="-0.4",
                    period="2026-11",
                    series_id="CUUR0000SA0",
                    unit="percent",
                    measure="percent_change",
                    seasonally_adjusted=True,
                )
            ],
        )
        cpi = await bls.get_series(["CUSR0000SA0"], 2025, 2026)
    outcomes = await run_benchmark()
    before, after = sorted(acs.observations, key=lambda row: row.period)
    test = calc_difference_test(
        first_estimate=before.estimate,
        first_margin_of_error=before.margin_of_error,
        second_estimate=after.estimate,
        second_margin_of_error=after.margin_of_error,
    )
    values = QUESTIONS[2].read([cpi.model_dump()])
    # The page says in words that prices fell and that the survey shows no growth.
    change = percent_change("CUSR0000SA0", "2026-11", "2026-10")(values)
    if test.significant or change is None or change >= 0 or not check.problems:
        raise SystemExit("An example no longer says what site/pages/index.html says.")
    levels = [values[("CUSR0000SA0", month)] for month in ("2026-10", "2026-11")]
    return {
        "acs": (before, after),
        "cpi_change": -change,
        "cpi_levels": levels,
        "plan_warning": plan_query(CPI_QUESTION).topics[0].caveats[0],
        "problems": check.problems,
        "benchmark": outcomes,
        "tools": list(await mcp._list_tools()),
        "coverage": site_coverage.read(),
    }


async def run_benchmark() -> list[tuple[Any, str]]:
    with saved_replies():
        outcomes = await run(QUESTIONS)
    return [
        (q, question_status([o for o in outcomes if o.question is q]))
        for q in QUESTIONS
    ]


def number(value: float, lang: str) -> str:
    text = f"{value:,}" if isinstance(value, int) else f"{value:,.1f}"
    return text.translate(str.maketrans(",.", ".,")) if lang == "es" else text


def position(value: float) -> str:
    return f"{(value - AXIS[0]) / (AXIS[-1] - AXIS[0]) * 100:.2f}%"


def range_row(row: Any, lang: str) -> str:
    low, high = row.estimate - row.margin_of_error, row.estimate + row.margin_of_error
    if low < AXIS[0] or high > AXIS[-1]:
        raise SystemExit("The survey chart's range no longer fits its axis.")
    width = (high - low) / (AXIS[-1] - AXIS[0]) * 100
    return (
        f'<div class="range"><span class="year">{row.period}</span>'
        f"<b>{number(int(row.estimate), lang)}</b> "
        f'<span class="moe">± {number(int(row.margin_of_error), lang)}</span>'
        f'<div class="track"><i style="left:{position(low)};width:{width:.2f}%"></i>'
        f'<em style="left:{position(row.estimate)}"></em></div></div>'
    )


def code_block(code: str) -> str:
    return f"<pre data-copy><code>{escape(code, quote=False)}</code></pre>"


def example_panels(content: Any, lang: str) -> str:
    """The charts, with the call that got the data and a script that repeats it."""
    language = Language(lang, content["places"] if lang == "es" else {})
    calls = tomllib.loads((SITE / "examples.toml").read_text(encoding="utf-8"))
    say = language.say
    panels = []
    for name, draw in EXAMPLES.items():
        drawn, call = draw(language), calls[name]
        text = {
            key: escape(value.format_map(drawn.numbers))
            for key, value in content["examples"][name][lang].items()
        }
        request = json.dumps(call["arguments"], indent=2)
        more = (
            f"<details><summary>{say('The call it made', 'La consulta que hizo')}"
            f"</summary>{code_block(call['tool'] + chr(10) + request)}</details>"
        )
        if call["tool"] in BUILDERS:
            for script in reproduce_code(call["tool"], call["arguments"]).scripts:
                label = {"python": "Python", "r": "R"}[script.language]
                more += (
                    f"<details><summary>{say('Script in', 'Código en')} {label}"
                    f"</summary>{code_block(script.code)}</details>"
                )
        cited = " ".join(escape(citation) for citation in drawn.citations)
        panels.append(
            f'<article class="panel" id="example-{name}" data-tab="{text["tab"]}">'
            f'<p class="asked">{text["question"]}</p><h3>{text["finding"]}</h3>'
            f'<div class="example"><div class="chart">{drawn.chart}</div>'
            f'<div class="notes"><p>{text["detail"]}</p><p class="watch"><strong>'
            f"{say('Keep in mind', 'Ten en cuenta')}:</strong> {text['watch']}</p>"
            f'<p class="cite" lang="en">{cited}</p></div></div>'
            f'<div class="more-code">{more}</div></article>'
        )
    return "\n".join(panels)


def source_cards(content: Any, tools: list[Any], lang: str) -> str:
    word = {"en": ("tool", "tools"), "es": ("herramienta", "herramientas")}[lang]
    cards = []
    for source in content["sources"]:
        count = sum(tool.name.startswith(source["prefix"]) for tool in tools)
        cards.append(
            f'<a href="tools.html#{source["prefix"].rstrip("_")}">'
            f'<h3 lang="en">{escape(source["name"])}</h3><p>{escape(source[lang])}</p>'
            f"<span>{count} {word[count != 1]}</span></a>"
        )
    return "\n".join(cards)


def tool_entry(tool: Any) -> str:
    text = tool.description
    first, _, rest = text.partition("\n")
    inputs = ", ".join(
        f"<code>{name}</code>" for name in (tool.parameters or {}).get("properties", {})
    )
    paragraphs = "".join(f"<p>{escape(p)}</p>" for p in rest.strip().split("\n\n") if p)
    return (
        f'<details class="tool" id="{tool.name}"><summary><code>{tool.name}</code>'
        f"<span>{escape(first)}</span></summary><div>{paragraphs}"
        f"<p>Inputs: {inputs or 'none'}</p></div></details>"
    )


def tool_groups(content: Any, tools: list[Any], lang: str) -> str:
    rest = list(tools)
    groups = []
    for source in content["sources"]:
        own = [t for t in tools if t.name.startswith(source["prefix"])]
        rest = [t for t in rest if t not in own]
        prefix = source["prefix"].rstrip("_")
        groups.append((prefix, source["name"], source[lang], own))
    shared = {
        "en": ("For every source", "Planning, checks, past versions and scripts."),
        "es": (
            "Para todas las fuentes",
            "Planificación, verificación, versiones pasadas y código.",
        ),
    }[lang]
    groups.append(("shared", *shared, rest))
    words = {"en": ("tool", "tools"), "es": ("herramienta", "herramientas")}[lang]
    return "\n".join(
        f'<details class="agency" id="{key}"><summary><h3>{escape(name)}</h3>'
        f"<span>{len(own)} {words[len(own) != 1]}</span></summary>"
        f"<p>{escape(text)}</p>"
        f'<div lang="en">{"".join(tool_entry(tool) for tool in own)}</div></details>'
        for key, name, text, own in groups
    )


def coverage_values(found: dict[str, Any], content: Any, lang: str) -> dict[str, str]:
    """What it covers and what it lacks, for the tools page."""
    subjects, rows = found["coverage"]
    gaps = content["gaps"]
    return {
        "topic_count": str(len(rows)),
        "subject_links": site_coverage.subject_links(subjects, lang),
        "place_options": site_coverage.place_options(lang),
        "place_rules": site_coverage.place_rules(),
        "subject_groups": site_coverage.subject_groups(subjects, rows, lang),
        "gap_count": str(len(site_coverage.LACKS)),
        "gap_rows": site_coverage.gap_rows(len(rows), gaps, lang),
        "search_index": site_coverage.search_index(rows, gaps),
    }


def tested_values(content: Any) -> dict[str, str]:
    """What the tests page says of the other tests, counted in the repository."""
    prefixes = {source["prefix"]: source["name"] for source in content["sources"]}
    later = {question.tool for question in wide.QUESTIONS}
    first = {
        step.tool
        for question in QUESTIONS
        for topic in plan_query(question.text).topics
        for step in topic.steps
    }

    def reached(tools: set[str]) -> set[str]:
        return {p for p in prefixes if any(tool.startswith(p) for tool in tools)}

    without = [n for p, n in prefixes.items() if p not in reached(first | later)]
    tests = sum(
        len(re.findall(r"^(?:async )?def test_", path.read_text("utf-8"), re.MULTILINE))
        for path in (ROOT / "tests").glob("test_*.py")
    )
    return {
        "asked_sources": str(len(reached(later))),
        "unasked_sources": "; ".join(escape(name) for name in without),
        "code_tests": str(tests // 100 * 100),
        "live_checks": str(len(list((ROOT / "scripts").glob("live_check*.py")))),
    }


def client_panels(content: Any, lang: str) -> str:
    entry = {"unitedstats": {"command": COMMAND, "args": ARGS}}
    codes = {
        "{command}": " ".join([COMMAND, *ARGS]),
        "{json}": json.dumps({"mcpServers": entry}, indent=2),
    }
    check = {"en": "To check", "es": "Para comprobarlo"}[lang]
    panels = []
    for client in content["clients"]:
        code = client["code"]
        for blank, value in codes.items():
            code = code.replace(blank, value)
        name = client.get(f"name_{lang}", client["name"])
        panels.append(
            f'<article class="panel" id="{client["name"].lower().replace(" ", "-")}" '
            f'data-tab="{name}"><h4>{name}</h4><p>{client[lang]}</p>'
            f"{code_block(code)}"
            f'<p class="worked"><strong>{check}:</strong> {client[f"ok_{lang}"]}</p>'
            "</article>"
        )
    return "\n".join(panels)


def system_panels(content: Any, lang: str) -> str:
    """The commands that install uv and Git, one tab per system."""
    return "\n".join(
        f'<article class="panel" id="{system["name"].lower()}" '
        f'data-tab="{system["name"]}"><h4>{system["name"]}</h4>'
        f"{code_block(system['uv'])}{code_block(system['git'])}"
        + (f"<p>{system[lang]}</p>" if lang in system else "")
        + "</article>"
        for system in content["systems"]
    )


def ask_items(asks: list[Any], lang: str) -> str:
    """Questions to try. site.js adds a copy button to each data-ask."""
    return "\n".join(
        f"<li><h3>{escape(ask['name'] if lang == 'en' else ask['name_es'])}</h3>"
        f"<p data-ask>{escape(ask[lang])}</p></li>"
        for ask in asks
    )


def benchmark_rows(content: Any, benchmark: list[tuple[Any, str]], lang: str) -> str:
    mistake, result = {
        "en": ("Usual mistake", "Result"),
        "es": ("Error común", "Resultado"),
    }[lang]
    words = {
        "en": {"PASS": "Pass", "FAIL": "Fail", "PENDING": "Data pending"},
        "es": {"PASS": "Aprobada", "FAIL": "Fallida", "PENDING": "Faltan datos"},
    }[lang]
    rows = []
    for question, status in benchmark:
        text, trap, language = question.text, question.trap, "en"
        spanish = content["questions"].get(str(question.number))
        if lang == "es" and spanish:
            text, trap, language = spanish["text"], spanish["trap"], "es"
        rows.append(
            f'<tr><td lang="{language}">{escape(text)}</td>'
            f'<td lang="{language}" data-label="{mistake}">{escape(trap)}</td>'
            f'<td data-label="{result}" class="{status.lower()}">{words[status]}</td>'
            "</tr>"
        )
    return "\n".join(rows)


def render(template: str, lang: str, values: dict[str, str]) -> str:
    keep = LANGUAGES.index(lang) + 1
    page = re.sub(
        r"\{en\}(.*?)\{es\}(.*?)\{/\}", lambda m: m[keep], template, flags=re.DOTALL
    )
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], page)
    return page.replace("EE. UU.", "EE.\N{NO-BREAK SPACE}UU.")


def page_values(found: dict[str, Any], content: Any, lang: str) -> dict[str, str]:
    before, after = found["acs"]
    language = Language(lang, content["places"] if lang == "es" else {})
    millions = language.say("million", "millones")
    months = language.say(
        "October 2026,November 2026", "Octubre de 2026,Noviembre de 2026"
    )
    captured = date.fromisoformat(
        json.loads((SITE / "examples" / "trade.json").read_text(encoding="utf-8"))[
            "provenance"
        ]["queried_at"][:10]
    )
    months_es = [
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ]
    return {
        "lang": lang,
        "alt_lang": "es" if lang == "en" else "en",
        "root": "" if lang == "en" else "../",
        "site_url": SITE_URL,
        "repo": REPO,
        "source_count": str(len(content["sources"])),
        "tool_count": str(len(found["tools"])),
        "script_count": str(len(BUILDERS)),
        "partners": partners(language).chart,
        "captured": language.say(
            f"{captured:%B} {captured.day}, {captured.year}",
            f"{captured.day} de {months_es[captured.month - 1]} de {captured.year}",
        ),
        "plan_warning": escape(found["plan_warning"]),
        "cpi_rows": "".join(
            f"<p><span>{month}</span><b>{language.number(level, 3)}</b></p>"
            for month, level in zip(months.split(","), found["cpi_levels"], strict=True)
        ),
        "examples": example_panels(content, lang),
        "source_cards": source_cards(content, found["tools"], lang),
        "tool_groups": tool_groups(content, found["tools"], lang),
        **coverage_values(found, content, lang),
        "clients": client_panels(content, lang),
        "systems": system_panels(content, lang),
        "server_code": code_block(SERVER_URL),
        # Importing the server proves that it and all it needs were downloaded.
        "check_code": code_block(
            f"{COMMAND} {' '.join(ARGS[:-1])} python -c "
            "\"import unitedstats.server; print('UnitedStats is ready')\""
        ),
        "install_code": code_block(
            f"claude mcp add --scope user unitedstats -- {' '.join([COMMAND, *ARGS])}"
        ),
        # Any command in the package works. This one stops by itself.
        "update_code": code_block(
            f"{COMMAND} --refresh {' '.join(ARGS[:-1])} python -c \"print('Updated')\""
        ),
        "asks": ask_items(content["asks"], lang),
        "first_asks": ask_items(content["asks"][:6], lang),
        "gaps": "".join(
            f'<li lang="{lang}">'
            f"{escape(gap.label if lang == 'en' else content['gaps'][gap.label])}: "
            f'<a href="{gap.url}" lang="en">{escape(gap.agency)}</a></li>'
            for gap in site_coverage.LACKS
        ),
        "tally": "".join(f'<i class="{s.lower()}"></i>' for _, s in found["benchmark"]),
        "range_rows": range_row(before, lang) + range_row(after, lang),
        "range_axis": "".join(
            f'<span style="left:{position(tick)}">{number(tick / 1e6, lang)} {millions}'
            "</span>"
            for tick in TICKS
        ),
        "diff": number(int(after.estimate - before.estimate), lang),
        "cpi_change": number(found["cpi_change"], lang),
        "problems": "".join(
            f"<dt>{escape(p.problem)}</dt><dd>{escape(p.fix)}</dd>"
            for p in found["problems"]
        ),
        "benchmark_rows": benchmark_rows(content, found["benchmark"], lang),
        "passed": str(sum(s == "PASS" for _, s in found["benchmark"])),
        "more_questions": str(len(wide.QUESTIONS)),
        **tested_values(content),
        "asked": str(len(found["benchmark"])),
        "notices": "\n".join(
            f"<li>{escape(notice)}</li>" for notice in notices(content)
        ),
    }


def build(out: Path = OUT) -> None:
    content = tomllib.loads((SITE / "content.toml").read_text(encoding="utf-8"))
    layout = (SITE / "layout.html").read_text(encoding="utf-8")
    found = asyncio.run(facts())
    if problems := site_coverage.check(
        *found["coverage"], found["tools"], content["gaps"]
    ):
        raise SystemExit("\n".join(["The tools page is out of date.", *problems]))
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(SITE / "assets", out / "assets")
    for logo in ("logo.svg", "logo.png"):
        shutil.copy(ROOT / "unitedstats" / logo, out / "assets")
    pages = []  # In English, for llms.txt.
    for lang in LANGUAGES:
        values = page_values(found, content, lang) | barometer.values(lang)
        folder = out if lang == "en" else out / lang
        folder.mkdir(exist_ok=True)
        for source in sorted((SITE / "pages").glob("*.html")):
            title, description, main = source.read_text(encoding="utf-8").split("\n", 2)
            other = f"es/{source.name}" if lang == "en" else f"../{source.name}"
            page = {
                "file": "" if source.stem == "index" else source.name,
                "alt_href": other,
                "title": render(title, lang, values),
                "description": render(description, lang, values),
                "main": render(main, lang, values),
                "folder": "" if lang == "en" else f"{lang}/",
                "robots": "",
                "structured_data": "",
            }
            if source.stem == "index":
                page["structured_data"] = site_files.structured_data(
                    page["description"], lang, SITE_URL, REPO
                )
            if lang == "en":
                pages.append((source.name, page["title"], page["description"]))
            html = site_files.describe_charts(render(layout, lang, values | page), lang)
            (folder / source.name).write_text(
                site_files.mark_current(html, source.name), encoding="utf-8"
            )
    write_files(out, layout, page_values(found, content, "en"), pages, found, content)


def write_files(
    out: Path,
    layout: str,
    values: dict[str, str],
    pages: list[tuple[str, str, str]],
    found: dict[str, Any],
    content: Any,
) -> None:
    """What is not a page of the menu: the error page, the sitemap and llms.txt."""
    title, description, main = (
        (SITE / "404.html").read_text(encoding="utf-8").split("\n", 2)
    )
    page = {
        "file": "",
        "folder": "",
        "alt_href": "es/index.html",
        "title": title,
        "description": description,
        "main": main,
        "robots": '<meta name="robots" content="noindex">',
        "structured_data": "",
    }
    html = site_files.not_found(render(layout, "en", values | page), SITE_URL)
    (out / "404.html").write_text(html, encoding="utf-8")
    sitemap = site_files.sitemap([file for file, _, _ in pages], SITE_URL)
    (out / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    command = " ".join([COMMAND, *ARGS])
    text = site_files.llms(content, found["tools"], pages, command, SITE_URL, REPO)
    (out / "llms.txt").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    build()
    print(f"Built {OUT}")
