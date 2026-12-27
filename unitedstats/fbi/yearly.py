"""Crimes known to police by year: the nation, the states and the cities, without a key.

The nation comes from two files. Table 1 of "Reported Crimes in the Nation" has the last
20 years as the FBI has corrected them since. The file of estimates has the years before,
and the states. The FBI does not correct the two together: in 2019 the states add up to
3.4 percent more violent crime than Table 1.
"""

import re
from collections.abc import Sequence
from itertools import pairwise
from typing import Any, get_args

from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.fbi import files
from unitedstats.fbi.constants import (
    AGENCY,
    DOWNLOADS,
    FIRST_CITY_YEAR,
    FIRST_ESTIMATE,
    LICENCE,
    MAX_CITY_YEARS,
    NOTICE,
    OFFENSES,
    REVISED_RAPE,
    SIGNER,
    YearlyCrime,
)
from unitedstats.fbi.crime import HIERARCHY, MURDER, NATION, NO_RANKING, find_state
from unitedstats.fbi.files import US, Counts, Edition
from unitedstats.fbi.schemas import (
    AgencyNote,
    CityCrime,
    CityCrimeResult,
    CrimeYear,
    YearlyCrimeResult,
)
from unitedstats.irs.constants import STATES

DEFAULT_YEARS = 20
VIOLENT: tuple[YearlyCrime, ...] = ("homicide", "rape", "robbery", "aggravated_assault")
PARTS: dict[YearlyCrime, tuple[YearlyCrime, ...]] = {
    "violent_crime": VIOLENT,
    "property_crime": ("burglary", "larceny", "motor_vehicle_theft"),
}

KNOWN = (
    "These are crimes that police learned of. Many are never reported: the survey of "
    "victims in the bjs_ tools counts those too, but has no homicide, state or city."
)
COMPUTED = (
    "The rates are computed here: the FBI's count over its population, per 100,000."
)
MORE = (
    "For months, one police agency or the share of crimes solved, "
    "fbi_get_reported_crime needs a free key."
)
RAPE = (
    f"The FBI changed its definition of rape in 2013. Here rape and violent crime use the "
    f"old one up to {REVISED_RAPE - 1} and the wider new one since. In the nation the new "
    "one counts about 40 percent more rapes in 2013, so do not measure a change in rape "
    f"from {REVISED_RAPE - 1} or before to {REVISED_RAPE} or later."
)
YEAR_2021_US = (
    "2021: the FBI says that this estimate is below a statistically acceptable level to "
    "represent the nation, and is not comparable with other years, because many agencies "
    "did not report while they changed systems. An earlier FBI estimate with more "
    "sources has 1,284,885 violent crimes, 22,536 of them homicides."
)
YEAR_2021 = (
    "2021: many agencies did not report while they changed to a new system (NIBRS), so "
    "the estimate rests on fewer reports than in other years."
)
SEPTEMBER_11 = (
    "The homicides of September 11, 2001 are not in the figures of the nation."
)
STATES_DIFFER = (
    "The FBI gives the states in another file than the nation, and corrects the two at "
    "different times. For 2006 to 2023 the states add up to another total: 3.4 percent "
    "more violent crime in 2019, and 4.5 percent more in 2021. A state's share of the "
    "nation is approximate. The FBI's old reports can have other counts and populations, "
    "and so other rates: 440.6 violent crimes per 100,000 people in California in 2010, "
    "and 439.6 here."
)
MINNESOTA = (
    "The FBI's note on Minnesota says that its rapes are not included, but the file has "
    "figures. For 2005 to 2012 the FBI estimated most of them from national rates."
)
CITY = (
    "These are the reports of the city's own police, with nothing estimated. They do not "
    "add up to the state, and a report can be wrong or partial: Louisville Metro, "
    "Kentucky, has 147 murders in 2024 and 21 in 2025. Before you report a large change, "
    "compare it with the city's own figures."
)


def rate(offenses: int | None, people: int | None) -> float | None:
    return (
        round(100_000 * offenses / people, 1)
        if people and offenses is not None
        else None
    )


def _write(years: list[int]) -> str:
    """[2013, 2005, 2006, 2007] -> '2005-2007, 2013'."""
    years = sorted(set(years))
    starts = [y for i, y in enumerate(years) if i == 0 or years[i - 1] != y - 1]
    ends = [y for y, after in pairwise([*years, 0]) if after != y + 1]
    return ", ".join(
        str(a) if a == b else f"{a}-{b}" for a, b in zip(starts, ends, strict=True)
    )


def _provenance(editions: Sequence[Edition[Any]]) -> list[Provenance]:
    return [
        Provenance(
            source=f"{AGENCY}, file with the figures of {edition.year}",
            # It answers with the address of the file, which lasts a few minutes.
            url=f"{SIGNER}?key={edition.path}",
            queried_at=edition.fetched_at,
            cached=edition.cached,
            licence=LICENCE,
            notice=NOTICE,
        )
        for edition in editions
    ]


async def read_place(
    place: str, first: int | None
) -> tuple[dict[int, Counts], dict[int, str], list[Provenance]]:
    """Every year of 'US' or 'TX' from `first` on, or the last 20, and the FBI's notes by year."""
    read: list[Edition[files.Yearly]] = []
    years: dict[int, Counts] = {}
    if place == US:
        table = await files.nation()
        read.append(table)
        years = table.data.places[US]
    if place != US or (first is not None and first < min(years)):
        older = await files.estimates()
        read.append(older)
        # Table 1 goes on top: its years are the corrected ones.
        years = older.data.places[place] | years
    notes: dict[int, str] = {}
    for year in years:
        about = [
            n
            for e in read
            for n in e.data.notes.get(place, [])
            if n.first <= year <= n.last
        ]
        # The note in the row of the year, before one that only names the year.
        about.sort(key=lambda n: n.last - n.first)
        if about:
            notes[year] = about[0].text
    return years, notes, _provenance(read)


def find_place(state: str | None) -> str:
    return US if state is None or state.strip().lower() in NATION else find_state(state)


def _parts_differ(crime: YearlyCrime, years: dict[int, Counts]) -> str | None:
    """A few of the FBI's totals are not the sum of their parts."""
    gaps = {
        year: (row.offenses[crime] or 0)
        - sum(row.offenses[c] or 0 for c in PARTS[crime])
        for year, row in years.items()
        if crime in PARTS
    }
    gaps = {year: gap for year, gap in gaps.items() if gap}
    if not gaps:
        return None
    listed = "; ".join(f"{gap:+,} in {year}" for year, gap in sorted(gaps.items()))
    return f"The FBI's total is not the sum of its kinds of crime: {listed}."


async def get_yearly_crime(
    crime: YearlyCrime,
    state: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
) -> YearlyCrimeResult:
    place = find_place(state)
    if start_year is not None and end_year is not None and start_year > end_year:
        raise InvalidInput(f"start_year ({start_year}) is after end_year ({end_year}).")
    if start_year is None and end_year is not None:
        start_year = end_year - DEFAULT_YEARS + 1
    known, notes, provenance = await read_place(place, start_year)
    newest = max(known)
    last = newest if end_year is None else end_year
    first = newest - DEFAULT_YEARS + 1 if start_year is None else start_year
    chosen = {
        y: row for y, row in sorted(known.items(), reverse=True) if first <= y <= last
    }
    if not chosen:
        raise NotFound(
            f"No figures for {first} to {last}. The FBI has {min(known)} to {newest}."
        )
    name = "United States" if place == US else STATES[place]
    title = OFFENSES[crime].title
    warnings = [KNOWN, COMPUTED]
    if first < min(chosen) or last > newest:
        warnings.append(
            f"The question goes past the years here, {FIRST_ESTIMATE} to {newest}. Say so."
        )
    if crime in ("rape", "violent_crime") and min(chosen) < REVISED_RAPE <= max(chosen):
        warnings.append(RAPE)
    if 2021 in chosen:
        warnings.append(YEAR_2021_US if place == US else YEAR_2021)
    if place == US and len(provenance) > 1:
        cut = max(known) - DEFAULT_YEARS + 1
        if min(chosen) < cut <= max(chosen):
            warnings.append(
                f"From {cut} on the figures are the FBI's corrected ones, and before "
                f"{cut} those published at the time. The two differ by 0.4 percent in "
                "violent crime in 2006, and by 6 percent in rape. Do not measure a "
                f"change from {cut - 1} to {cut}."
            )
    if place == US and crime in ("homicide", "violent_crime") and 2001 in chosen:
        warnings.append(SEPTEMBER_11)
    if place != US and min(chosen) <= 2023 and max(chosen) >= 2006:
        warnings.append(STATES_DIFFER)
    if (
        place == "MN"
        and crime in ("rape", "violent_crime")
        and set(notes) & set(chosen)
    ):
        warnings.append(MINNESOTA)
    if differ := _parts_differ(crime, chosen):
        warnings.append(differ)
    warnings += [NO_RANKING, HIERARCHY]
    if crime == "homicide":
        warnings.append(MURDER)
    warnings.append(MORE)
    texts = dict.fromkeys(notes[y] for y in chosen if y in notes)
    return YearlyCrimeResult(
        crime=crime,
        title=title,
        place=name,
        years=[
            CrimeYear(
                year=year,
                offenses=row.offenses[crime],
                rate=rate(row.offenses[crime], row.population),
                population=row.population,
                not_comparable=place == US and year == 2021,
            )
            for year, row in chosen.items()
        ],
        fbi_notes=[
            AgencyNote(years=_write([y for y in chosen if notes.get(y) == t]), text=t)
            for t in texts
        ],
        citation=f"{AGENCY}, Crime Data Explorer: {title}, {name}, "
        f"{_write(list(chosen))}. Estimates from the edition with {newest}. "
        f"{DOWNLOADS}",
        warnings=warnings,
        provenance=provenance,
    )


def find_city(cities: files.Cities, state: str, name: str) -> files.City | None:
    words = " ".join(name.lower().split())
    here = cities.get(state, {})
    return here.get(words) or here.get(re.sub(r" city$", "", words))


def _similar(cities: files.Cities, state: str, name: str) -> list[str]:
    """Names with the city's in them, such as 'Louisville Metro' for Louisville."""
    words = re.sub(r" (?:city|county)$", "", " ".join(name.lower().split()))
    return [c.name for key, c in cities.get(state, {}).items() if words in key][:8]


async def read_city(
    name: str, state: str, years: list[int] | None
) -> tuple[str, dict[int, files.City], list[int], list[Provenance]]:
    """The code of the state, the city by year, the years without it, and the files."""
    code = find_state(state)
    if not years:
        editions = [await files.cities()]
    else:
        # One after the other: each takes tens of megabytes while it is read.
        editions = [await files.cities(year) for year in years]
    found = {e.year: c for e in editions if (c := find_city(e.data, code, name))}
    missing = [e.year for e in editions if e.year not in found]
    if not found:
        similar = _similar(editions[0].data, code, name)
        hint = f" It has: {', '.join(similar)}." if similar else ""
        raise NotFound(
            f"The FBI's table of cities has no {name!r} in {STATES[code]} for "
            f"{_write(missing)}.{hint} It lists only cities whose police sent a full "
            "year of reports."
        )
    return code, found, missing, _provenance(editions)


async def get_city_crime(
    city: str, state: str, years: list[int] | None = None
) -> CityCrimeResult:
    asked = sorted(set(years or []), reverse=True)
    if len(asked) > MAX_CITY_YEARS:
        raise InvalidInput(f"Give up to {MAX_CITY_YEARS} years.")
    if asked and asked[-1] < FIRST_CITY_YEAR:
        raise InvalidInput(
            f"The figures of cities start in {FIRST_CITY_YEAR} here. Those before are at "
            f"{DOWNLOADS}"
        )
    code, found, missing, provenance = await read_city(city, state, asked)
    newest = found[max(found)]
    warnings = [KNOWN, COMPUTED, CITY]
    if missing:
        warnings.append(
            f"The FBI's table has no {newest.name} for {_write(missing)}. It lists only "
            "cities whose police sent a full year of reports. That is not zero crime."
        )
    warnings += [
        NO_RANKING,
        (
            "The FBI does not give the metropolitan area here, and a city's limits decide "
            "much of its rate: visitors and commuters are victims too, but not residents."
        ),
        HIERARCHY,
        MORE,
    ]
    texts: dict[str, list[int]] = {}
    for year, row in found.items():
        for text in row.notes:
            texts.setdefault(text, []).append(year)
    return CityCrimeResult(
        city=newest.name,
        state=STATES[code],
        rows=[
            CityCrime(
                year=year,
                crime=crime,
                title=OFFENSES[crime].title,
                offenses=row.counts.offenses[crime],
                rate=rate(row.counts.offenses[crime], row.counts.population),
                population=row.counts.population,
            )
            for year, row in sorted(found.items(), reverse=True)
            for crime in get_args(YearlyCrime)
        ],
        fbi_notes=[AgencyNote(years=_write(ys), text=t) for t, ys in texts.items()],
        citation=f"{AGENCY}, Crime in the United States, Table 8: {newest.name}, "
        f"{STATES[code]}, {_write(list(found))}. {DOWNLOADS}",
        warnings=warnings,
        provenance=provenance,
    )
