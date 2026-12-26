"""The website builds offline, and says what the server can do today."""

import asyncio
import json
import re
import shutil
import subprocess
import tomllib
from itertools import pairwise
from xml.etree import ElementTree

import pytest

from scripts import site_files
from scripts.build_site import SITE, SITE_URL, build
from unitedstats.core import search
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
        target = path.parent / file if file else path
        assert target.exists(), link
        if anchor:
            assert f'id="{anchor}"' in target.read_text(encoding="utf-8"), link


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
def test_search_box_finds_what_search_tools_finds(site):
    """site.js repeats the ranking of core/search.py."""
    page = (site / "tools.html").read_text(encoding="utf-8")
    data = page.split('id="index">')[1].split("</script>")[0]
    script = (SITE / "assets" / "site.js").read_text(encoding="utf-8")
    ranking = script[script.index("function plain") : script.index("const field = ")]
    questions = ["national debt", "deuda pública", "leaving California", "vivienda"]
    code = (
        f"{ranking}\nconst index = {data};\n"
        f"const asked = {json.dumps(questions)};\n"
        "console.log(JSON.stringify(asked.map((q) => best(index, q).slice(0, 5))));"
    )
    done = subprocess.run(
        ["node", "-"], check=False, input=code, capture_output=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    tools = list(asyncio.run(mcp._list_tools()))
    ranked = search.Index([search.searchable(tool) for tool in tools])
    expected = [[tools[i].name for i in ranked.best(q, 5)] for q in questions]
    assert json.loads(done.stdout) == expected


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
