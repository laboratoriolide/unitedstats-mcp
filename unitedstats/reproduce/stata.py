"""What the Stata do-files share. Plain Stata only: no user-written command, no Python.

A tool has one when its file has an address that `copy` can read, the agency answers
Stata under its own client name, and `import` reads the file without help.
"""

import re

from unitedstats.reproduce.schemas import Script

# Before Stata reads a command it replaces `name' and $name, also inside quotes, so
# "$25,000" would lose its amount. Only these characters are written as they are.
PIECES = re.compile(r"([A-Za-z0-9 .,:;()&_%=-]+)|(.)", re.DOTALL)

SETUP = """\
* 0. Setup

version 18
clear all
set more off
set linesize 120
capture mkdir "data/raw"
"""
CSV = """\
///
    varnames(1) case(lower) stringcols(_all) bindquote(strict) encoding("utf-8") clear"""

AS_TEXT = """\
* All as text first, so codes keep their zeros. real() then makes the numbers, and a
* missing value (.) where there is none. Stata sorts it above every number.
"""


def text(value: str) -> str:
    """An expression that gives this text, whatever a caller typed in it."""
    pieces = [
        f'"{plain}"' if plain else f"uchar({ord(other)})"
        for plain, other in PIECES.findall(value)
    ]
    return " + ".join(pieces) or '""'


def script(header: str, body: str) -> Script:
    code = f"{header}\n{SETUP}\n{body.strip()}\n\ncount\nlist, noobs abbreviate(32) separator(0)\n"
    return Script(language="stata", code=code, packages=[])


def fetch_csv(url: str, name: str) -> str:
    """The code that keeps a CSV file as published and reads it."""
    return f"""\
* 1. Fetch, keeping the file as published

copy "{url}" "data/raw/{name}", replace

* 2. Prepare

{AS_TEXT}
import delimited using "data/raw/{name}", {CSV}
"""


def comment(line: str) -> str:
    """The text of a comment. Stata looks for these marks inside comments too: /* would
    hide the code below it, and /// would join the next line."""
    for mark, harmless in (("/*", "/ *"), ("*/", "* /"), ("///", "// /"), ("`", "'")):
        line = line.replace(mark, harmless)
    return line


def make_folder(folder: str) -> str:
    """The commands that make a folder and those it is in."""
    parts = folder.split("/")
    return "\n".join(
        f'capture mkdir "{"/".join(parts[:n])}"' for n in range(1, len(parts) + 1)
    )
