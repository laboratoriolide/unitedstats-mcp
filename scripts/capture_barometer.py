"""Ask the server for the figures of the Barometer page and save its answers.

    uv run python -m scripts.capture_barometer [--kept FOLDER] [--offline] [PART ...]

Each part is saved whole in site/barometer/, with its calls, or not at all: a part whose
agency fails, or whose new answer the page cannot use, keeps its last good answer and
the page shows its date. A full run costs one BLS query.

--kept names a folder with the answers of earlier runs. The newer ones replace those in
site/barometer/ first, and what the run ends with is saved there. --offline stops after
that, without asking any agency. The command fails if a part is older than 4 days, so
that somebody notices.
"""

import argparse
import asyncio
import json
import shutil
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastmcp import Client

from scripts import barometer
from unitedstats.core.cache import EASTERN
from unitedstats.server import mcp

OLD = timedelta(days=4)  # Over a long weekend, nothing is wrong.

Call = tuple[str, dict[str, Any]]


def calls(today: date) -> dict[str, list[Call]]:
    """The calls of each part. The charts show four calendar years, and a change over 12
    months needs up to a year and a bit more."""
    first = today.year - 5
    year_ago = today - timedelta(days=375)
    return {
        "bls": [
            # One query to BLS, which takes up to 25 series.
            (
                "bls_get_series",
                {
                    "series_ids": list(barometer.BLS_SERIES),
                    "start_year": first,
                    "end_year": today.year,
                },
            )
        ],
        "rates": [
            ("nyfed_get_target_changes", {}),
            ("frb_get_series", {"series_names": [barometer.YIELD_DAY], "latest": 270}),
            (
                "frb_get_series",
                {"series_names": [barometer.YIELD_MONTH], "start_year": first},
            ),
        ],
        "building": [
            (
                "census_get_indicators",
                {
                    "indicators": [barometer.PERMITS, barometer.STARTS],
                    "start_year": first,
                },
            )
        ],
        "homes": [
            ("fhfa_get_house_prices", {"places": ["USA"], "frequency": "monthly"}),
            (
                "fhfa_rank_house_prices",
                {"level": "state", "rank_by": "year", "limit": 51},
            ),
        ],
        "retail": [
            (
                "census_get_indicators",
                {
                    "indicators": [barometer.SALES, barometer.SALES_CHANGE],
                    "start_year": first,
                },
            )
        ],
        "trade": [
            (
                "census_get_trade",
                {"partners": ["World"], "start_year": first, "frequency": "monthly"},
            )
        ],
        "treasury": [
            ("treasury_get_budget", {"frequency": "month", "start": f"{first}-01"}),
            ("treasury_get_debt", {"frequency": "day", "start": year_ago.isoformat()}),
        ],
        "calendar": [("us_get_release_calendar", {"days": 35})],
    }


async def fetch(session: Client[Any], wanted: list[Call]) -> barometer.Part:
    """The answers to all the calls of a part. One that fails ends it."""
    answers = []
    for tool, arguments in wanted:
        reply = await session.call_tool(
            "call_tool", {"name": tool, "arguments": arguments}, raise_on_error=False
        )
        if reply.is_error or not reply.structured_content:
            raise RuntimeError(f"{tool}: {reply.content}")
        answers.append(
            {"tool": tool, "arguments": arguments, "answer": reply.structured_content}
        )
    return {
        "captured": datetime.now(UTC).isoformat(timespec="seconds"),
        "calls": answers,
    }


def problem(
    name: str, new: barometer.Part, parts: dict[str, barometer.Part], today: date
) -> str | None:
    """Why the page cannot use this answer in place of the one it has."""
    try:
        after = barometer.newest(name, new)
        after_all = parts | {name: new}
        # The first time, the parts come one by one and there is no page yet.
        if after_all.keys() >= calls(today).keys():
            for lang in ("en", "es"):
                barometer.page(after_all, lang, today)
        if name in parts:
            before = barometer.newest(name, parts[name])
            late = [key for key, period in before.items() if after[key] < period]
            if late:
                return f"it ends before the one saved ({', '.join(late)})"
    except (LookupError, TypeError, ValueError, ArithmeticError) as exc:
        return f"the page cannot be drawn with it ({exc!r})"
    return None


def save(folder: Path, name: str, part: barometer.Part) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(part, ensure_ascii=False, indent=1)
    (folder / f"{name}.json").write_text(text + "\n", encoding="utf-8")


def take_kept(kept: Path, folder: Path, today: date) -> None:
    """Use the answers of an earlier run that are newer than those in the repository."""
    parts = barometer.load(folder)
    for name, part in barometer.load(kept).items():
        newer = name in parts and part["captured"] > parts[name]["captured"]
        if newer and not (why := problem(name, part, parts, today)):
            parts[name] = part
            save(folder, name, part)
        elif newer:
            print(f"::warning::The kept answer for {name} was not used: {why}")


async def refresh(folder: Path, names: list[str], today: date) -> None:
    parts = barometer.load(folder)
    wanted = calls(today)
    async with Client(mcp) as session:
        for name in names or wanted:
            try:
                new = await fetch(session, wanted[name])
                why = problem(name, new, parts, today)
            except Exception as exc:  # noqa: BLE001
                why = repr(exc)  # Some errors have no text.
            if why:
                print(f"::warning::{name} keeps its last good answer: {why}")
                continue
            parts[name] = new
            save(folder, name, new)
            print("saved", name)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("parts", nargs="*")
    parser.add_argument("--kept", type=Path)
    parser.add_argument("--offline", action="store_true")
    options = parser.parse_args()
    folder, today = barometer.ANSWERS, datetime.now(EASTERN).date()
    if options.kept:
        take_kept(options.kept, folder, today)
    if not options.offline:
        asyncio.run(refresh(folder, options.parts, today))
    if options.kept:
        shutil.copytree(folder, options.kept, dirs_exist_ok=True)
    limit = (datetime.now(UTC) - OLD).isoformat()
    old = [n for n, p in barometer.load(folder).items() if p["captured"] < limit]
    if old:
        raise SystemExit(f"Older than {OLD.days} days: {', '.join(old)}")


if __name__ == "__main__":
    main()
