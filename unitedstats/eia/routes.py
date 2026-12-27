"""What else EIA's API has, from its own description of itself."""

import re
from typing import Any

from unitedstats.core.errors import InvalidInput
from unitedstats.core.search import Index
from unitedstats.core.shared import together
from unitedstats.eia.client import Answer, ask
from unitedstats.eia.constants import ROUTES_SECONDS
from unitedstats.eia.energy import provenance
from unitedstats.eia.schemas import Choice, Column, Route, RouteResult

ROUTE = re.compile(r"[a-z0-9_-]+(/[a-z0-9_-]+){0,5}", re.IGNORECASE | re.ASCII)
BROWSER = "https://www.eia.gov/opendata/browser"
MAX_FOUND = 25
MAX_WORDS = 300


def _text(entry: dict[str, Any], *names: str) -> str:
    """The first of these that it has. EIA breaks lines inside some texts."""
    found = next((str(entry[name]) for name in names if entry.get(name)), "")
    return " ".join(found.split())[:MAX_WORDS]


def _children(answer: Answer, route: str) -> list[Route]:
    return [
        Route(
            route=f"{route}/{entry['id']}".lstrip("/"),
            name=_text(entry, "name", "id"),
            description=_text(entry, "description"),
        )
        for entry in answer.response.get("routes") or []
        if entry.get("id")
    ]


async def search_routes(query: str | None, route: str) -> RouteResult:
    route = route.strip().strip("/")
    if route and not ROUTE.fullmatch(route):
        raise InvalidInput(f"{route[:80]!r} is not a route. Take one from a result.")
    top = await ask(route, {}, ROUTES_SECONDS)
    found = _children(top, route)
    if query and found:
        # Its own parts and theirs: a word such as "stocks" is one level down.
        inside = await together(
            [lambda r=r.route: ask(r, {}, ROUTES_SECONDS) for r in found]
        )
        for parent, answer in zip(list(found), inside, strict=True):
            found += _children(answer, parent.route)
        scores = Index([f"{r.route} {r.name} {r.description}" for r in found]).scores(
            query
        )
        order = sorted(range(len(found)), key=lambda i: -scores[i])
        found = [found[i] for i in order if scores[i] > 0][:MAX_FOUND]
    response = top.response
    warnings = [
        (
            "This is a list, not figures. This server reads the ones of eia_get_energy. "
            "For others, give the person the address in `page`, and no figure from "
            "memory."
        )
    ]
    if query and not found and response.get("routes"):
        warnings.append("Nothing here has those words. Try others, or leave them out.")
    columns = response.get("data")
    return RouteResult(
        route=route,
        name=_text(response, "name", "id"),
        description=_text(response, "description"),
        routes=found,
        columns=[
            Column(id=name, name=_text(c, "alias"), units=_text(c, "units", "unit"))
            for name, c in (columns.items() if isinstance(columns, dict) else ())
            if isinstance(c, dict)
        ],
        facets=[
            Choice(id=str(facet["id"]), name=_text(facet, "description", "id"))
            for facet in response.get("facets") or []
            if facet.get("id")
        ],
        frequencies=[
            str(entry["id"])
            for entry in response.get("frequency") or []
            if entry.get("id")
        ],
        first_period=_text(response, "startPeriod") or None,
        last_period=_text(response, "endPeriod") or None,
        page=f"{BROWSER}/{route}",
        warnings=warnings,
        provenance=provenance(top),
    )
