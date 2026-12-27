"""Read real figures with your own Census key, in CENSUS_API_KEY.

It does nothing without a key, as in the weekly workflow: a key belongs to one person.
It compares census_get_api_data with census_get_acs, which reads the same figures from
files that need no key.
"""

import asyncio
import os
import sys

from unitedstats.census import acs, api_data
from unitedstats.core import keys

INCOME = "B19013_001"


async def main() -> None:
    if not os.environ.get(api_data.KEY):
        print(f"::warning::Not checked: {api_data.KEY} is not set.")
        return
    keys.hold({api_data.KEY: os.environ[api_data.KEY].strip()})
    asked = await api_data.get_data(
        "acs/acs1", [f"{INCOME}E"], None, "state:06,48", None, None, {}
    )
    found = {
        str(row["NAME"]): (row[f"{INCOME}E"], row[f"{INCOME}M"]) for row in asked.rows
    }
    assert asked.year is not None
    files = await acs.get_acs([f"{INCOME}E"], list(found), [asked.year], "1-year")
    expected = {
        o.geography: (o.estimate, o.margin_of_error) for o in files.observations
    }
    print("ok  " if found == expected else "FAIL", asked.year, found, expected)
    sales = await api_data.get_data(
        "timeseries/eits/marts",
        ["cell_value", "time_slot_id"],
        None,
        None,
        None,
        "2025-01",
        {"category_code": "44X72", "data_type_code": "SM", "seasonally_adj": "yes"},
    )
    print("ok  " if sales.rows else "FAIL", "retail sales", sales.rows[:2])
    sys.exit(found != expected or not sales.rows)


asyncio.run(main())
