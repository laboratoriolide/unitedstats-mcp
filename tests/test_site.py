"""The website builds offline, and says what the server can do today."""

import asyncio
import json
import re
import shutil
import subprocess
import tomllib
from html import escape
from itertools import pairwise
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest

from scripts import site_coverage, site_files
from scripts.build_site import REPO, SERVER_URL, SITE, SITE_URL, build
from unitedstats.cdc.life import FIRST_NATION, LAST_NATION
from unitedstats.core import search
from unitedstats.planner.tools import plan_query
from unitedstats.planner.topics import NOT_COVERED
from unitedstats.server import mcp

PAGES = [
    folder + page.name
    for folder in ("", "es/")
    for page in sorted((SITE / "pages").glob("*.html"))
]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "site"
    build(out)
    return out


@pytest.mark.parametrize("name", PAGES)
def test_page_is_complete(site, name):
    path = site / name
    page = path.read_text(encoding="utf-8")
    assert not re.search(r"\{\{|\{(en|es|/)\}", page)
    # What accents and quotes turn into when a file is read in the wrong encoding.
    assert not re.search("Ã|Â|â€|\N{REPLACEMENT CHARACTER}", page)
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    for link in re.findall(r'(?:href|src)="([^":]*)"', page):
        file, _, anchor = link.partition("#")
        file = file.partition("?")[0]
        target = path.parent / file if file else path
        assert target.exists(), link
        if anchor:
            assert f'id="{anchor}"' in target.read_text(encoding="utf-8"), link


@pytest.fixture(scope="module")
def coverage():
    content = tomllib.loads((SITE / "content.toml").read_text(encoding="utf-8"))
    tools = list(asyncio.run(mcp._list_tools()))
    return *site_coverage.read(), tools, content["gaps"]


def attribute(page, pattern):
    """The one value of an attribute, so that a second copy of the tag fails too."""
    [value] = re.findall(pattern, page)
    return value


@pytest.mark.parametrize("name", PAGES)
def test_page_can_be_found_shared_and_heard(site, name):
    page = (site / name).read_text(encoding="utf-8")
    lang = "es" if name.startswith("es/") else "en"
    file = name.removeprefix("es/").replace("index.html", "")
    own = SITE_URL + ("es/" if lang == "es" else "") + file
    assert attribute(page, '<html lang="([^"]*)"') == lang
    assert attribute(page, "<title>([^<]+)</title>")
    assert attribute(page, '<link rel="canonical" href="([^"]*)"') == own
    assert attribute(page, 'property="og:url" content="([^"]*)"') == own
    assert dict(re.findall('hreflang="([^"]*)" href="(https[^"]*)"', page)) == {
        "en": SITE_URL + file,
        "es": SITE_URL + "es/" + file,
        "x-default": SITE_URL + file,
    }
    # A quote in a description would end the attribute early.
    description = attribute(page, '<meta name="description" content="([^"]*)">')
    assert 50 <= len(description) <= 200
    assert attribute(page, 'property="og:description" content="([^"]*)">') == (
        description
    )
    image = attribute(page, 'property="og:image" content="([^"]*)"')
    assert (site / image.removeprefix(SITE_URL)).exists()
    levels = [int(level) for level in re.findall(r"<h([1-6])\b", page)]
    assert levels.count(1) == 1
    assert levels[0] == 1
    # No heading skips a level on the way down.
    assert all(b <= a + 1 for a, b in pairwise(levels))
    assert all("alt=" in image for image in re.findall("<img[^>]*>", page))
    # Each chart says its figures in text, not only under a mouse.
    for chart in re.findall(r'<div class="columns.*?</div>', page, re.DOTALL):
        assert 'role="list"' in chart
        notes = re.findall(r'data-note="([^"]+)"', chart)
        assert notes == re.findall(r'<span class="unseen">([^<]+)</span>', chart)


def test_sitemap_has_every_page_in_both_languages(site):
    root = ElementTree.fromstring((site / "sitemap.xml").read_text(encoding="utf-8"))
    space = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    listed = [url.findtext(f"{space}loc") for url in root]
    built = [SITE_URL + name.replace("index.html", "") for name in PAGES]
    assert sorted(listed) == sorted(built)
    # Its own language, the other one and the default.
    assert all(len(url) == 4 for url in root)


def test_error_page_works_at_any_address(site):
    """GitHub Pages shows it at /unitedstats-mcp/a/b/c too, where "assets/" is wrong."""
    page = (site / "404.html").read_text(encoding="utf-8")
    assert not re.search(r"\{\{|\{(en|es|/)\}", page)
    assert 'name="robots" content="noindex"' in page
    assert 'rel="canonical"' not in page
    folder = "/unitedstats-mcp/"
    links = re.findall(r'(?:href|src)="([^":]*)"', page)
    assert folder + "assets/site.css" in links
    for link in links:
        if link == "#main":
            continue
        assert link.startswith(folder)
        file = link.removeprefix(folder).partition("#")[0]
        assert (site / file).exists(), link


def test_llms_txt_describes_the_server(site):
    text = (site / "llms.txt").read_text(encoding="utf-8")
    assert text.startswith("# UnitedStats\n\n> ")
    for tool in asyncio.run(mcp._list_tools()):
        # Once each, with what it does.
        assert len(re.findall(rf"^- `{tool.name}`: \S", text, re.MULTILINE)) == 1
    for link in re.findall(rf"\({re.escape(SITE_URL)}([^)]*)\)", text):
        file, _, anchor = link.partition("#")
        target = site / file / ("index.html" if file in ("", "es/") else "")
        assert target.exists(), link
        assert not anchor or f'id="{anchor}"' in target.read_text(encoding="utf-8")
    readme = (SITE.parent / "README.md").read_text(encoding="utf-8")
    assert site_files.PUBLIC_SERVER in text
    assert site_files.PUBLIC_SERVER in readme


def luminance(colour):
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def test_colours_have_enough_contrast():
    css = (SITE / "assets" / "site.css").read_text(encoding="utf-8")
    long = {
        name: [value] * 2 if len(value) == 7 else ["#" + 2 * value[1:]] * 2
        for name, value in re.findall(r"--([\w-]+):(#[0-9a-f]{3,6})[;}]", css)
    }
    both = re.findall(r"--([\w-]+):light-dark\((#[0-9a-f]+),(#[0-9a-f]+)\)", css)
    for name, *values in both:
        long[name] = [v if len(v) == 7 else "#" + 2 * v[1:] for v in values]

    def ratio(first, second):
        """The lower of the two, in light and in dark."""
        pairs = zip(long[first], long[second], strict=True)
        sides = [sorted(map(luminance, pair)) for pair in pairs]
        return min((high + 0.05) / (low + 0.05) for low, high in sides)

    for text in ("ink", "soft", "link", "red"):
        assert min(ratio(text, "bg"), ratio(text, "panel")) >= 4.5, text
    for text in ("on-field", "on-field-soft"):
        assert ratio(text, "field") >= 4.5, text
    # The bars of the charts and the ring of the focus.
    for mark in ("mark", "stripe"):
        assert min(ratio(mark, "bg"), ratio(mark, "panel")) >= 3, mark
    assert ratio("focus", "field") >= 3


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_search_box_ranks_as_the_server_does(site, coverage, monkeypatch):
    """site.js repeats the ranking of core/search.py, over the rows of the page."""
    page = (site / "tools.html").read_text(encoding="utf-8")
    data = page.split('id="index">')[1].split("</script>")[0]
    script = (SITE / "assets" / "site.js").read_text(encoding="utf-8")
    ranking = script[script.index("function plain") : script.index("const field = ")]
    questions = ["national debt", "deuda pública", "leaving California", "vivienda"]
    code = (
        f"{ranking}\nconst index = {data};\n"
        f"const asked = {json.dumps(questions)};\n"
        "console.log(JSON.stringify(asked.map((q) => best(index, q))));"
    )
    done = subprocess.run(
        ["node", "-"], check=False, input=code, capture_output=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    _, rows, _, gaps = coverage
    ranked = site_coverage.index(rows, gaps)
    monkeypatch.setattr(search, "SPANISH", site_coverage.everyday_words())
    expected = []
    for question in questions:
        scores = ranked.scores(question)
        least = site_coverage.CLOSE * max(scores)
        expected.append([i for i in ranked.best(question, 99) if scores[i] >= least])
    assert json.loads(done.stdout) == expected


@pytest.mark.parametrize(
    ("asked", "label"),
    [
        ("rent", "Rents over time"),
        ("arriendo", "Rents over time"),
        ("sueldos", "Wages and hours"),
        ("county unemployment", "Unemployment and participation"),
        ("desempleo por condado", "Unemployment and participation"),
        ("hurricane aid", "Disasters and federal disaster aid"),
        ("China", "Trade in goods"),
        ("Alemania", "Trade in goods"),
        ("salario mínimo", "Minimum wage"),
        ("mortgage rates", "Mortgage rates"),
        ("snow", "Weather forecasts"),
        ("PIB", "GDP and national accounts"),
        ("inflation", "Consumer prices"),
        ("pobres", "Poverty"),
    ],
)
def test_everyday_words_find_the_topic_or_the_gap(coverage, monkeypatch, asked, label):
    _, rows, _, gaps = coverage
    index = site_coverage.index(rows, gaps)
    monkeypatch.setattr(search, "SPANISH", site_coverage.everyday_words())
    labels = [*(row.label for row in rows), *(gap.label for gap in NOT_COVERED)]
    assert labels[index.best(asked, 1)[0]].startswith(label)


def test_each_example_question_gets_its_topic(coverage):
    _, rows, _, _ = coverage
    asked = [
        (row.label, row.block[f"ask_{lang}"])
        for row in rows
        if "tools" not in row.block
        for lang in ("en", "es")
    ]
    wrong = [
        question
        for label, question in asked
        if plan_query(question).topics[0].label != label
    ]
    assert not wrong


def test_the_tools_page_agrees_with_the_code(coverage):
    """A new topic needs a block in site/coverage.toml, and a new gap a Spanish name."""
    assert site_coverage.check(*coverage) == []


def test_what_is_out_of_date_is_named(coverage):
    subjects, rows, tools, gaps = coverage
    mute = SimpleNamespace(name="new_tool", description=" ", parameters={})
    life = next(row for row in rows if row.label == "Life expectancy")
    wrong = {**life.block, "nation": 1776, "metro": "ACS", "state": "NO_SOURCE"}
    others = [row for row in rows if row.label not in (life.label, "Poverty")]
    found = "\n".join(
        site_coverage.check(
            subjects,
            [*others, life._replace(block=wrong)],
            [*tools, mute],
            {k: v for k, v in gaps.items() if k != "Home sales"}
            | {"Closed": "Cerrado"},
        )
    )
    for part in (
        "new_tool has no description",
        '["Poverty"]',
        'no Spanish name for "Home sales"',
        'names "Closed"',
        "do not mention 1776",
        "do not mention metro",
        "no Source NO_SOURCE",
    ):
        assert part in found
    assert len(found.splitlines()) == 7


def test_the_tools_page_says_places_years_and_gaps(site):
    page = (site / "tools.html").read_text(encoding="utf-8")
    assert f"<li>Nation: {FIRST_NATION} to {LAST_NATION}</li>" in page
    spanish = (site / "es" / "tools.html").read_text(encoding="utf-8")
    assert f"<li>País: de {FIRST_NATION} a {LAST_NATION}</li>" in spanish
    for gap in NOT_COVERED:
        assert escape(gap.label) in page
        assert escape(gap.label) not in spanish


def test_the_tests_page_repeats_the_score_of_the_readme():
    """60 questions the planner had not seen: written by hand, so both can differ."""
    readme = (SITE.parent / "README.md").read_text(encoding="utf-8")
    page = (SITE / "pages" / "tests.html").read_text(encoding="utf-8")
    assert "Another 60 new questions scored 43" in readme
    assert "right data for 43" in page


def test_the_server_sends_the_logo():
    assert [icon.mime_type for icon in mcp.icons] == ["image/svg+xml", "image/png"]


def test_every_source_is_described():
    """A new agency needs a [[sources]] block in site/content.toml."""
    content = tomllib.loads((SITE / "content.toml").read_text(encoding="utf-8"))
    described = {source["prefix"].rstrip("_") for source in content["sources"]}
    agencies = {
        folder.name
        for folder in (SITE.parent / "unitedstats").iterdir()
        if (folder / "constants.py").exists() and (folder / "tools.py").exists()
    }
    assert agencies == described


CONTENT = tomllib.loads((SITE / "content.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("ask", CONTENT["asks"], ids=lambda ask: ask["name"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_the_server_can_plan_each_question_to_copy(ask, lang):
    """The home page tells people to paste these, so each must lead to its tool."""
    steps = [
        step.tool for topic in plan_query(ask[lang]).topics for step in topic.steps
    ]
    assert ask["tool"] in steps


def test_public_server_address_is_the_one_in_the_readme():
    readme = (SITE.parent / "README.md").read_text(encoding="utf-8")
    assert SERVER_URL in readme


@pytest.mark.parametrize("folder", ["", "es/"])
def test_install_page_has_the_commands(site, folder):
    page = (site / folder / "install.html").read_text(encoding="utf-8")
    assert SERVER_URL in page
    # The programs that take a command, and those that take a settings file.
    assert f"-- uvx --from git+{REPO} unitedstats-mcp" in page
    assert f'"git+{REPO}"' in page
    assert not re.search(r"\{(command|json)\}", page)
    for client in CONTENT["clients"]:
        assert (
            f'data-tab="{client.get("name_es", client["name"]) if folder else client["name"]}"'
            in page
        )


@pytest.mark.parametrize("folder", ["", "es/"])
def test_no_page_denies_the_public_server(site, folder):
    page = (site / folder / "index.html").read_text(encoding="utf-8")
    assert SERVER_URL in page
    assert "no hosted version" not in page
    assert "no hay una versión en línea" not in page


def test_footer_has_every_notice_the_agencies_ask_for(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    assert "uses the Census Bureau Data API" in page
    assert "National Center for Chronic Disease Prevention" in page
