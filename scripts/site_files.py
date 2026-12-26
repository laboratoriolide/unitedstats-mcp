"""What the website holds for programs: search engines, AI assistants, social networks.

scripts/build_site.py calls these after it reads the tools from the server, so none of
the counts, names or descriptions here is written by hand.
"""

import json
import re
from html import escape
from typing import Any
from urllib.parse import urlsplit

from unitedstats.planner.topics import NOT_COVERED

PUBLIC_SERVER = (
    "https://unitedstats-mcp.gentlecliff-3b1e258e.eastus.azurecontainerapps.io/mcp"
)
LIDE = {
    "@type": "Organization",
    "name": "LIDE",
    "alternateName": "Laboratorio de Investigación para el Desarrollo del Ecuador",
    "url": "https://laboratoriolide.org/",
}


def structured_data(description: str, lang: str, site_url: str, repo: str) -> str:
    """What the project is, in the vocabulary of schema.org. For the home page."""
    data = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "UnitedStats",
        "description": description,
        "url": site_url if lang == "en" else f"{site_url}{lang}/",
        "inLanguage": lang,
        "image": f"{site_url}assets/logo.png",
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Windows, macOS, Linux",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": 0, "priceCurrency": "USD"},
        "license": f"{repo}/blob/main/LICENSE",
        "installUrl": f"{site_url}{'' if lang == 'en' else lang + '/'}install.html",
        "sameAs": repo,
        "publisher": LIDE,
    }
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>'


def sitemap(files: list[str], site_url: str) -> str:
    """Every page in both languages. `files` are the names in site/pages/."""
    entries = []
    for file in files:
        path = "" if file == "index.html" else file
        links = "".join(
            f'<xhtml:link rel="alternate" hreflang="{lang}" '
            f'href="{site_url}{folder}{path}"/>'
            for lang, folder in (("en", ""), ("es", "es/"), ("x-default", ""))
        )
        entries += [
            f"<url><loc>{site_url}{folder}{path}</loc>{links}</url>"
            for folder in ("", "es/")
        ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


LLMS = """\
# UnitedStats

> {home}

Free, open source (MIT licence) and in early development. An independent project, not \
affiliated with or endorsed by any US government agency or the Federal Reserve. Cite \
the agency that a result names as the source of a figure, not UnitedStats.

## Connect

- Public server, over HTTP, with nothing to install: `{server}`. Everyone who uses it \
shares the daily limit on jobs and prices.
- On your own computer, with uv and Git installed: `{command}`
- [Steps for each AI program]({site_url}install.html)

A client sees `plan_query`, `search_tools` and `call_tool`. Start with `plan_query`, \
which names the calls that answer a question and the mistakes to avoid. Run the other \
tools with `call_tool`.

## Pages

{pages}
- [The website in Spanish]({site_url}es/)

## Sources and tools

{sources}

### For every source

{shared}

## Not covered yet

{gaps}

## Optional

- [README]({repo}/blob/main/README.md): limits, dates and terms of use of each source
- [Test questions]({repo}/blob/main/benchmark/questions.py): questions with known answers
"""


def tool_lines(tools: list[Any]) -> str:
    return "\n".join(
        f"- `{tool.name}`: {(tool.description or '').partition(chr(10))[0]}"
        for tool in tools
    )


def llms(
    content: Any,
    tools: list[Any],
    pages: list[tuple[str, str, str]],
    command: str,
    site_url: str,
    repo: str,
) -> str:
    """The site for an AI assistant, in the format of llmstxt.org.

    `pages` holds the file, title and description of each page in English.
    """
    rest = list(tools)
    sources = []
    for source in content["sources"]:
        own = [tool for tool in tools if tool.name.startswith(source["prefix"])]
        rest = [tool for tool in rest if tool not in own]
        link = f"{site_url}tools.html#{source['prefix'].rstrip('_')}"
        sources.append(
            f"### [{source['name']}]({link})\n\n{source['en']}\n\n{tool_lines(own)}"
        )
    return LLMS.format(
        home=next(text for file, _, text in pages if file == "index.html"),
        server=PUBLIC_SERVER,
        command=command,
        site_url=site_url,
        repo=repo,
        pages="\n".join(
            f"- [{title}]({site_url}{file.replace('index.html', '')}): {text}"
            for file, title, text in sorted(pages, key=lambda p: p[0] != "index.html")
        ),
        sources="\n\n".join(sources),
        shared=tool_lines(rest),
        gaps="\n".join(
            f"- {gap.label}: [{gap.agency}]({gap.url})" for gap in NOT_COVERED
        ),
    )


def not_found(page: str, site_url: str) -> str:
    """GitHub Pages shows this page at any wrong address, however deep, so its links
    start at the root. It has no address of its own to give to a search engine."""
    root = urlsplit(site_url).path
    page = re.sub(
        r'<(?:link rel="(?:canonical|alternate)"|meta property="og:url")[^>]*>\n',
        "",
        page,
    )
    return re.sub(r'\b(href|src)="(?![a-z]+:|[#/])', rf'\1="{escape(root)}', page)


def mark_current(page: str, file: str) -> str:
    """Tell a screen reader which link of the menu is the page it is on."""
    menu, end, rest = page.partition("</nav>")
    link = f'<a href="{file}">'
    return menu.replace(link, f'{link[:-1]} aria-current="page">') + end + rest


def describe_charts(page: str, lang: str) -> str:
    """Write the figures of each chart as text, for those who cannot see or point at it.

    The drawing keeps them in data-note, which only shows under a mouse. The marks of
    the axes are hidden from screen readers, because they mean nothing without the bars.
    """
    label = {"en": "Figures in the chart", "es": "Cifras del gráfico"}[lang]
    page = re.sub(
        r'<div class="(columns[^"]*)">',
        rf'<div class="\1" role="list" aria-label="{label}">',
        page,
    )
    page = re.sub(
        r'<i data-note="([^"]*)">',
        r'<i role="listitem" data-note="\1"><span class="unseen">\1</span>',
        page,
    )
    for axis in ('<div class="x"', '<p style="bottom:'):
        tag, space, rest = axis.partition(" ")
        page = page.replace(axis, f'{tag} aria-hidden="true"{space}{rest}')
    return page
