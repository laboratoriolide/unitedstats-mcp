"""What a person types into a prompt, marked as material and not as instructions."""

import secrets
from typing import Literal

from unitedstats.core.arguments import check
from unitedstats.core.errors import InvalidInput

Language = Literal["en", "es"]

# A place, an indicator or a request in a few words. A pasted text can be longer.
MAX_WORDS_CHARS = 500


def language_of(asked: str) -> Language:
    """'es', 'ES', 'es-EC' or 'español'. Clients send '' for a field left empty."""
    code = asked.strip().lower()[:2]
    if code in ("", "en"):
        return "en"
    if code == "es":
        return "es"
    raise InvalidInput("language is 'en' for English or 'es' for Spanish.")


def one_line(name: str, typed: str, required: bool = True) -> str:
    """A few words, on one line."""
    if len(typed) > MAX_WORDS_CHARS:
        raise InvalidInput(
            f"{name} has {len(typed):,} characters, and the limit is {MAX_WORDS_CHARS}."
        )
    words = " ".join(typed.split())
    if required and not words:
        raise InvalidInput(f"{name} is empty.")
    return words


def pasted(name: str, typed: str) -> str:
    """A text, with its own lines."""
    check(typed, name)
    if not typed.strip():
        raise InvalidInput(f"{name} is empty.")
    return typed.strip()


def marked(material: str) -> str:
    """The material between two marks that it cannot contain, so it cannot end them."""
    mark = f"material-{secrets.token_hex(6)}"
    return f"<{mark}>\n{material}\n</{mark}>"
