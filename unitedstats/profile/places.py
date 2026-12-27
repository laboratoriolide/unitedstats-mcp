"""Finds the one state or county that a name means."""

from typing import NamedTuple

from unitedstats.bls.catalogue import former_connecticut_county
from unitedstats.cdc.county_health import NAMES
from unitedstats.census.acs import CONNECTICUT
from unitedstats.census.constants import STATE_FIPS
from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.epa import places as names
from unitedstats.epa.constants import NATION_NAMES
from unitedstats.usdm.constants import STATES as LETTERS

# The longest name of a county, with its state, has 55 letters.
MAX_CHARS = 100
SHOWN = 8
DC = "11"


class Place(NamedTuple):
    name: str
    # Two digits for a state, five for a county.
    fips: str

    @property
    def is_state(self) -> bool:
        return len(self.fips) == 2

    @property
    def state(self) -> str:
        """The code of the state it is, or is in."""
        return self.fips[:2]

    @property
    def geo_id(self) -> str:
        return f"{'0400000' if self.is_state else '0500000'}US{self.fips}"


def _key(text: str) -> str:
    """'St. Mary's County' and 'Saint Marys county' are one."""
    return names.plain(text).replace(" ", "")


STATES = {code: Place(name, code) for name, code in STATE_FIPS.items()}
COUNTIES = {
    code: Place(name, code)
    for code, name in NAMES.items()
    if len(code) == 5 and code[:2] != DC and not former_connecticut_county(code)
}
BY_STATE = {
    **{_key(place.name): place for place in STATES.values()},
    **{letters.lower(): STATES[STATE_FIPS[name]] for name, letters in LETTERS.items()},
    "washingtondc": STATES[DC],
}
# 'cookcounty' -> the counties of that name, by the code of their state.
BY_COUNTY: dict[str, dict[str, Place]] = {}
for _place in COUNTIES.values():
    _name = _key(_place.name.rpartition(",")[0])
    BY_COUNTY.setdefault(_name, {})[_place.state] = _place


def _listed(places: list[Place]) -> str:
    more = len(places) - SHOWN
    shown = "; ".join(place.name for place in places[:SHOWN])
    return f"{shown}; and {more} more" if more > 0 else shown


def find(text: str) -> Place:
    text = " ".join(text[: MAX_CHARS + 1].split())
    if not text:
        raise InvalidInput("Give a state or a county, such as 'Cook County, Illinois'.")
    if len(text) > MAX_CHARS:
        raise InvalidInput(f"The name of a place has at most {MAX_CHARS} characters.")
    code = text.upper().removeprefix("0400000US").removeprefix("0500000US")
    if code == f"{DC}001":
        code = DC
    if found := STATES.get(code) or COUNTIES.get(code) or BY_STATE.get(_key(text)):
        return found
    if names.plain(text) in NATION_NAMES:
        raise InvalidInput(
            "This tool sets one state or county beside the nation. Give one of those. "
            "plan_query has the tools for national figures."
        )

    name, comma, ending = text.rpartition(",")
    if not comma:
        name, ending = text, ""
    state = BY_STATE.get(_key(ending)) if comma else None
    if comma and state is None:
        raise InvalidInput(
            f"{ending.strip()!r} is not a state. Write 'Cook County, Illinois'."
        )
    same = BY_COUNTY.get(_key(name), {})
    if state:
        if state.fips in same:
            return same[state.fips]
    elif len(same) == 1:
        return next(iter(same.values()))
    elif same:
        raise InvalidInput(
            f"{len(same)} states have a {name}. Add the state: "
            f"{_listed(list(same.values()))}."
        )
    raise NotFound(_unknown(text, _key(name), state))


def _unknown(text: str, name: str, state: Place | None) -> str:
    """'Houston, Texas' is a city, and Houston County is far from it: never guess."""
    near = [
        place
        for known, by_state in BY_COUNTY.items()
        if name and known.startswith(name)
        for code, place in by_state.items()
        if state is None or code == state.fips
    ]
    hint = f" Counties with a name like it: {_listed(near)}." if near else ""
    if state and state.name == "Connecticut":
        hint += f" {CONNECTICUT} Name a planning region."
    return (
        f"There is no state or county {text!r}. Write a county with its kind and state, "
        f"as in 'Cook County, Illinois'.{hint} This tool has no cities or metro areas; "
        "census_get_acs has them."
    )
