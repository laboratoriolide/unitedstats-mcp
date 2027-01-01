"""The least an employer pays in cash to workers who get tips, by state."""

import re
from typing import NamedTuple

from unitedstats.whd.constants import NATION, PLACES, TIPPED_PAGE
from unitedstats.whd.current import LEGAL, LOCAL, cite, resolve, timing
from unitedstats.whd.pages import (
    Cell,
    Page,
    Rate,
    broken,
    check_places,
    load,
    place_named,
    provenance,
    read_rates,
)
from unitedstats.whd.schemas import PlaceNote, TippedResult, TippedRow, TipRule

MAKE_UP = (
    "If the cash wage and the tips do not reach the minimum together, the employer "
    "must pay the difference. When both laws apply, the worker gets the better of the "
    "state's and the federal rules."
)
HEAD = (
    "Jurisdiction",
    "Basic Combined Cash",
    "Maximum Tip Credit",
    "Minimum Cash Wage",
)
RULES: tuple[tuple[str, TipRule], ...] = (
    (
        "State requires employers to pay tipped employees full",
        "full minimum before tips",
    ),
    ("State requires employers to pay tipped employees a min", "above federal"),
    ("State minimum cash wage payment is the same", "same as federal"),
)
SHARE = re.compile(r"\d+% of the applicable minimum wage \((\$\d+\.\d\d)\)")
FLOOR = re.compile(
    r"(\$\d+\.\d\d) \(not less than \d+% (?:of )?the applicable minimum wage\)"
)
FOOTNOTE = re.compile(r"(\d+) (.+)")
# Cash wage, credit and combined rate are rounded apart.
ROUNDING = 0.011


class Tipped(NamedTuple):
    page: Page
    rows: list[TippedRow]
    notes: dict[str, list[str]]


def _place_in(cell: Cell) -> tuple[str | None, str | None]:
    """The place that a cell starts with, and what follows its name."""
    words = cell.text.replace("*", "").split(" ")
    for count in range(len(words), 0, -1):
        if len(words[0]) > 2 and (name := place_named(" ".join(words[:count]))):
            return name, " ".join(words[count:]) or None
    return None, cell.text


def _rates(page: Page, where: str, text: str) -> list[Rate]:
    if not text or text == "Special minimum wage rates":
        return []
    match = SHARE.fullmatch(text) or FLOOR.fullmatch(text)
    return read_rates(page.url, where, match[1] if match else text)


def parse(page: Page) -> Tipped:
    if len(page.tables) != 1:
        raise broken(page.url, "it does not have one table")
    head, *lines = page.tables[0].rows
    if not all(c.text.startswith(h) for c, h in zip(head, HEAD, strict=False)):
        raise broken(page.url, f"the columns are {[cell.text for cell in head]}")
    footnotes = {
        match[1]: match[2]
        for block in page.blocks
        if block.tag == "p" and (match := FOOTNOTE.fullmatch(block.text))
    }
    rows: list[TippedRow] = []
    notes: dict[str, list[str]] = {}
    rule: TipRule = "same as federal"  # of the first row, the federal one
    name, combined_of_name = "", None
    for line in lines:
        if line[0].span == 5:
            rule = next((r for text, r in RULES if line[0].text.startswith(text)), rule)
            if line[0].text.startswith("*"):
                notes.setdefault(name, []).append(line[0].text.lstrip("*"))
            elif not line[0].text.startswith("State "):
                raise broken(page.url, f"there is a line {line[0].text!r}")
            continue
        if len(line) != 5:
            raise broken(page.url, f"the row of {line[0].text!r} is not whole")
        federal = line[0].text.startswith("FEDERAL:")
        found, rest = (NATION, None) if federal else _place_in(line[0])
        if found:
            name, combined_of_name = found, None
            if name in notes:
                raise broken(page.url, f"{name} is there twice")
            notes[name] = [footnotes[n] for n in line[0].notes if n in footnotes]
            if len(notes[name]) != len(line[0].notes):
                raise broken(page.url, f"a footnote of {name} is missing")
        text = [cell.text for cell in line]
        combined = _rates(page, name, text[1])
        credit_is_text = bool(text[2]) and "$" not in text[2]
        if credit_is_text:
            notes[name].append(text[2])
        credit = [] if credit_is_text else _rates(page, name, text[2])
        cash = _rates(page, name, text[3])
        if FLOOR.fullmatch(text[3]):
            notes[name].append(f"Cash wage: {text[3]}")
        if len(combined) == 1:
            combined_of_name = combined[0].rate
        if not cash and not credit_is_text:
            continue  # Montana and Connecticut have their rates in the next rows.
        for number, one in enumerate(cash or combined):
            both = combined[number].rate if len(combined) > 1 else combined_of_name
            full = rule == "full minimum before tips"
            rows.append(
                TippedRow(
                    place=name,
                    code="US" if federal else PLACES[name],
                    applies_to=one.applies_to or (None if federal else rest),
                    rule=rule,
                    cash_wage=one.rate if cash else None,
                    max_tip_credit=credit[0].rate if credit else None,
                    combined_rate=one.rate if full else both,
                    tipped_means=text[4] or None,
                )
            )
    check_places(page.url, {row.place for row in rows}, {NATION, *PLACES})
    return Tipped(page, rows, notes)


def _adds_up(row: TippedRow) -> bool:
    if None in (row.cash_wage, row.max_tip_credit, row.combined_rate):
        return True
    total = (row.cash_wage or 0) + (row.max_tip_credit or 0)
    return abs(total - (row.combined_rate or 0)) < ROUNDING


async def read() -> Tipped:
    return parse(await load(TIPPED_PAGE))


async def get_tipped(places: list[str] | None) -> TippedResult:
    names = resolve(places or [NATION])
    names = [NATION, *(name for name in names if name != NATION)]
    tipped = await read()
    rows = [row for name in names for row in tipped.rows if row.place == name]
    warnings = [timing(tipped.page, tipped.page.effective), MAKE_UP, LEGAL, LOCAL]
    if wrong := [row.place for row in rows if not _adds_up(row)]:
        warnings.append(
            f"The page's cash wage and tip credit for {', '.join(wrong)} do not add up "
            "to its combined rate, so one is wrong. Check with the state."
        )
    return TippedResult(
        rows=rows,
        notes=[
            PlaceNote(place=name, notes=tipped.notes[name])
            for name in names
            if tipped.notes[name]
        ],
        effective_date=tipped.page.effective or None,
        page_updated=tipped.page.updated,
        citation=cite("Minimum Wages for Tipped Employees", tipped.page),
        warnings=warnings,
        provenance=[provenance(tipped.page)],
    )
