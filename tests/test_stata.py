"""The text of the Stata do-files. Stata itself is not needed, and is not run."""

import re

import pytest

from unitedstats.core.errors import InvalidInput
from unitedstats.reproduce.tools import BUILDERS, WITH_STATA, reproduce_code

CASES = [
    ("census_get_trade", {"partners": ["South Korea", "5700", "all countries"]}),
    ("nyfed_get_rates", {"rates": ["EFFR", "SOFR30"]}),
    ("treasury_get_debt", {"frequency": "month_end", "start": "2025-01"}),
    ("treasury_get_debt", {"frequency": "fiscal_year"}),
    ("treasury_get_budget", {"frequency": "month"}),
    ("treasury_get_budget_breakdown", {"categories": ["National Defense"]}),
    ("treasury_get_interest_rates", {"security": "bills"}),
    ("treasury_get_interest_expense", {}),
    ("fhfa_get_house_prices", {"places": ["TX", "Coeur d'Alene, ID"]}),
    ("fhfa_rank_house_prices", {"order": "lowest"}),
    # Class names such as "$1 under $10,000" hold dollar signs.
    ("irs_get_state_income", {"years": [2018, 2023], "by_income_class": True}),
]


def do_file(tool, arguments):
    [script] = reproduce_code(tool, arguments, "stata").scripts
    return script.code


@pytest.mark.parametrize("tool, arguments", CASES)
def test_do_files_are_whole(tool, arguments):
    text = do_file(tool, arguments)
    assert "Units" in text and "version 18\nclear all\n" in text
    # Stata acts on these marks inside a comment too, and would skip the code below.
    assert not re.search(r"/\*|\*/|^\*.*(///|`)", text, re.MULTILINE)
    lines = [line for line in text.splitlines() if not line.startswith("*")]
    body = "\n".join(lines)
    # str.format leaves neither a doubled brace nor an unfilled name.
    assert not re.search(r"\{\{|\}\}|\{\w", body)
    # A dollar sign would start a macro.
    assert "$" not in body
    for line in lines:
        assert line.count('"') % 2 == 0, line


def test_negative_amounts_of_treasury_are_numbers():
    # The CSV answer has "'-135211734.94", for which real() gives a missing value.
    for tool, arguments in CASES:
        if tool.startswith("treasury"):
            text = do_file(tool, arguments)
            strip = text.index("""subinstr(`column', "'", "", 1)""")
            assert text.index("import delimited") < strip
            assert strip < re.search(r"real\(\w+_amt\)", text).start()


def test_a_missing_value_is_not_the_largest_number():
    # Stata sorts a missing value above every number.
    text = do_file("fhfa_rank_house_prices", {})
    assert text.index("drop if missing(change_year)") < text.index("gsort -change_year")
    income = {"years": [2023], "items": ["agi"], "rank_by": "average"}
    text = do_file("irs_get_state_income", income)
    assert text.index("drop if missing(average)") < text.index("gsort -average")


TYPED = [
    'x"\nshell echo bad\n"',
    "x\r\nshell echo bad",
    "`=1+1'",
    "$S_ADO",
    "${S_ADO}",
    "x /* y",
    "x */ y",
    "x ///",
    "x // y",
    "\\`x'",
]
WRITES = [
    ("treasury_get_budget_breakdown", lambda text: {"categories": [text]}),
    ("treasury_get_interest_rates", lambda text: {"security": text}),
    ("census_get_trade", lambda text: {"partners": [text]}),
]
REFUSES = [
    ("fhfa_get_house_prices", lambda text: {"places": [text]}),
    ("fhfa_get_house_prices", lambda text: {"places": ["TX"], "start": text}),
    ("fhfa_rank_house_prices", lambda text: {"period": text}),
    ("irs_get_state_income", lambda text: {"states": [text], "years": [2023]}),
    ("nyfed_get_rates", lambda text: {"rates": [text]}),
    ("treasury_get_debt", lambda text: {"start": text}),
    ("treasury_get_budget", lambda text: {"statement": text}),
]


@pytest.mark.parametrize("typed", TYPED)
def test_text_of_the_caller_cannot_become_code(typed):
    for tool, arguments in REFUSES:
        with pytest.raises(InvalidInput):
            do_file(tool, arguments(typed))
    for tool, arguments in WRITES:
        normal = do_file(tool, arguments("plain")).splitlines()
        lines = do_file(tool, arguments(typed)).splitlines()
        [line] = [new for old, new in zip(normal, lines, strict=True) if old != new]
        # Inside quotes, nothing that Stata acts on. The rest is uchar() of a number.
        for quoted in re.findall('"([^"]*)"', line):
            assert re.fullmatch("[A-Za-z0-9 .,:;()&_%=?-]*", quoted)
        assert re.fullmatch("[A-Za-z0-9 (),+=>{]*", re.sub('"[^"]*"', "", line))


def test_only_some_tools_have_a_do_file():
    assert {tool for tool, _ in CASES} == set(WITH_STATA) <= set(BUILDERS)
    with pytest.raises(InvalidInput, match="no Stata version for bls_get_latest"):
        reproduce_code("bls_get_latest", {}, "stata")
    scripts = reproduce_code("treasury_get_debt", {}).scripts
    assert [script.language for script in scripts] == ["python", "r"]
