"""Ready-made requests, which clients such as Claude Desktop show as actions.

Each returns an instruction for the assistant. None reads any data itself. FastMCP takes
the description of each argument from the docstring. With Annotated it would add a JSON
schema to it, which the person who fills in the form would see.
"""

from fastmcp.prompts import prompt

from unitedstats.prompts import texts
from unitedstats.prompts.material import (
    Language,
    language_of,
    marked,
    one_line,
    pasted,
)


def _write(instructions: dict[Language, str], language: Language, material: str) -> str:
    body = instructions[language].format(material=marked(material))
    return f"{body}\n\n{texts.CLOSING[language]}"


@prompt(title="Check the figures in a text")
def check_text(text: str, language: str = "") -> str:
    """Compare the US figures in an article, report or post with the official ones.

    Verifica las cifras de Estados Unidos de un texto.

    Args:
        text: The text to check, pasted here.
        language: Optional. en for English, es para la respuesta en español.
    """
    return _write(texts.CHECK_TEXT, language_of(language), pasted("text", text))


@prompt(title="Profile a state or county")
def profile_place(place: str, focus: str = "", language: str = "") -> str:
    """Describe a US state or county in figures, next to the whole country.

    Describe en cifras un estado o condado de Estados Unidos.

    Args:
        place: A state or county, such as Texas, or Harris County, Texas.
        focus: Optional. A subject to focus on, such as housing.
        language: Optional. en for English, es para la respuesta en español.
    """
    material = f"place: {one_line('place', place)}"
    if focus := one_line("focus", focus, required=False):
        material += f"\nfocus: {focus}"
    return _write(texts.PROFILE_PLACE, language_of(language), material)


@prompt(title="Compare two places")
def compare_places(
    first_place: str, second_place: str, topic: str = "", language: str = ""
) -> str:
    """Compare two US places, and say which differences are statistically significant.

    Compara dos lugares de Estados Unidos y dice qué diferencias son significativas.

    Args:
        first_place: A state, county or metro area, such as Texas.
        second_place: The one to compare it with, such as Florida.
        topic: Optional. What to compare. Income, rent and poverty if empty.
        language: Optional. en for English, es para la respuesta en español.
    """
    material = (
        f"first place: {one_line('first_place', first_place)}\n"
        f"second place: {one_line('second_place', second_place)}"
    )
    if topic := one_line("topic", topic, required=False):
        material += f"\ntopic: {topic}"
    return _write(texts.COMPARE_PLACES, language_of(language), material)


@prompt(title="Explain the latest release")
def explain_release(indicator: str, language: str = "") -> str:
    """Explain the newest figure of an indicator: changes, revisions and next date.

    Explica la última cifra de un indicador, sus revisiones y la próxima fecha.

    Args:
        indicator: Such as inflation, jobs report or retail sales.
        language: Optional. en for English, es para la respuesta en español.
    """
    material = f"indicator: {one_line('indicator', indicator)}"
    return _write(texts.EXPLAIN_RELEASE, language_of(language), material)


@prompt(title="Prepare data for a paper or story")
def prepare_data(data: str, language: str = "") -> str:
    """Get figures with a script, an Excel workbook and, if there is one, a dated copy.

    Prepara cifras con un script, un libro de Excel y, si existe, una copia con fecha.

    Args:
        data: Such as unemployment in Texas and the US since 2015.
        language: Optional. en for English, es para la respuesta en español.
    """
    material = f"data: {one_line('data', data)}"
    return _write(texts.PREPARE_DATA, language_of(language), material)


PROMPTS = (check_text, profile_place, compare_places, explain_release, prepare_data)
