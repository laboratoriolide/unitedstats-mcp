"""People's own keys, for the agencies that give figures only to those who have one.

A key belongs to one person, so these are for local use: a web server refuses to start
with one, because strangers would use it. Only `on_server` keys may be the server's own.
The tools of an agency appear only when its key
is set. No key may reach a result, an address shown to anyone, the name of something in
the cache, an error or a log.
"""

from collections.abc import Mapping
from typing import NamedTuple

from unitedstats.core.errors import InvalidInput


class Key(NamedTuple):
    # The environment variable that holds it.
    name: str
    agency: str
    # Where a person gets one, free.
    signup: str
    # A web server may hold it: this project has decided to use one of its own.
    on_server: bool = False


KEYS = {
    key.name: key
    for key in (
        Key(
            "CENSUS_API_KEY",
            "Census Bureau",
            "https://api.census.gov/data/key_signup.html",
        ),
        Key(
            "BEA_API_KEY",
            "Bureau of Economic Analysis",
            "https://apps.bea.gov/API/signup/",
            on_server=True,
        ),
        Key(
            "EIA_API_KEY",
            "Energy Information Administration",
            "https://www.eia.gov/opendata/register.php",
        ),
        Key(
            "NASS_API_KEY",
            "National Agricultural Statistics Service",
            "https://quickstats.nass.usda.gov/api",
        ),
        Key(
            "HUD_API_TOKEN",
            "Department of Housing and Urban Development",
            "https://www.huduser.gov/portal/dataset/fmr-api.html",
        ),
        # One key for the agencies that share this service: FBI, FEC and Education.
        Key("DATA_GOV_API_KEY", "api.data.gov service", "https://api.data.gov/signup/"),
    )
}

# Filled when the server starts.
_held: dict[str, str] = {}


def read(env: Mapping[str, str]) -> dict[str, str]:
    """The keys that are set, by name."""
    given = {name: env.get(name, "").strip() for name in KEYS}
    return {name: value for name, value in given.items() if value}


def hold(given: Mapping[str, str]) -> None:
    _held.clear()
    _held.update(given)


def has(name: str) -> bool:
    return name in _held


def get(name: str) -> str:
    if name not in _held:
        key = KEYS[name]
        raise InvalidInput(
            f"This needs a free key from the {key.agency}, in {name}, on the computer "
            f"that runs the server: {key.signup}"
        )
    return _held[name]


def hide(text: str) -> str:
    """The text without any key in it, for what may repeat an address."""
    for name, value in _held.items():
        text = text.replace(value, f"<{name}>")
    return text
