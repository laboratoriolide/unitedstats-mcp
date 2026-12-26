"""The website builds offline, and says what the server can do today."""

import asyncio
import json
import re
import shutil
import subprocess
import tomllib

import pytest

from scripts.build_site import REPO, SERVER_URL, SITE, build
from unitedstats.core import search
from unitedstats.planner.tools import plan_query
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
