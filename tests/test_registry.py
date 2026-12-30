"""The entry in the MCP Registry must agree with the package."""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
ENTRY = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))


def test_versions_agree() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    package = ENTRY["packages"][0]
    assert package["identifier"] == project["project"]["name"]
    assert ENTRY["version"] == package["version"] == project["project"]["version"]


def test_readme_names_the_entry() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {ENTRY['name']} -->" in readme


def test_description_fits_the_registry() -> None:
    assert len(ENTRY["description"]) <= 100
