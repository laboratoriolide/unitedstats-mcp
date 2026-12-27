"""Runs a script of reproduce_code as its reader would, for the tests of every agency."""

import csv
import os
import shutil
import subprocess
import sys

import pytest

SAVE = {
    "python": '\n{name}.write_csv("out.csv", null_value="NA")\n',
    "r": '\nwrite.csv({name}, "out.csv", row.names = FALSE)\n',
}


def run_script(code, language, folder, name="data"):
    """The finished process, which leaves the table called `name` in out.csv."""
    runner = sys.executable if language == "python" else shutil.which("Rscript")
    if not runner:
        # CI sets REQUIRE_R, so a missing R cannot pass unnoticed there.
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    path = folder / "script"
    path.write_text(code + SAVE[language].format(name=name), encoding="utf-8")
    return subprocess.run(
        [runner, str(path)],
        check=False,
        cwd=folder,
        env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
        capture_output=True,
        encoding="utf-8",
        # Windows prints in another encoding.
        errors="replace",
        timeout=120,
    )


def script_rows(code, language, folder, name="data"):
    """The table of a script that must succeed. Its missing values are "NA"."""
    done = run_script(code, language, folder, name)
    assert done.returncode == 0, done.stderr
    with open(folder / "out.csv", encoding="utf-8") as file:
        return list(csv.DictReader(file))
