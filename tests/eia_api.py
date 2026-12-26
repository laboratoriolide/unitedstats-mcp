"""Answers of EIA's API for the tests.

The shape of an answer, the list of routes, the facets, and the rows of retail sales
marked so are from the documentation: https://www.eia.gov/opendata/documentation.php.
No real answer was read, because EIA gives one only to those who have a key. The other
rows have that shape, with figures of EIA's open bulk files, read on 2026-12-26:
https://www.eia.gov/opendata/bulk/manifest.txt
"""

import json


def answer(rows, total=None, key="a-secret-key"):
    """EIA writes the total as text, and repeats the request with its key."""
    response = {
        "total": str(len(rows) if total is None else total),
        "dateFormat": "YYYY-MM",
        "frequency": "monthly",
        "data": rows,
    }
    request = {"command": "/v2/data/", "params": {"api_key": key}}
    body = {"response": response, "request": request, "apiVersion": "2.1.0"}
    return json.dumps(body).encode()


def sale(period, state, sector, column, value):
    units = {"price": "cents per kilowatthour", "sales": "million kilowatthours"}
    return {
        "period": period,
        "stateid": state,
        "stateDescription": state,
        "sectorid": sector,
        "sectorName": sector,
        column: value,
        f"{column}-units": units[column],
    }


# From the documentation.
ARIZONA = sale("2010", "AZ", "TRA", "price", "0")
ARKANSAS = sale("2010", "AR", "ALL", "price", "7.28")
COLORADO = [
    sale("2002", "CO", "RES", "price", "7.37"),
    sale("2001", "CO", "RES", "price", "7.47"),
]

PRICES = [
    sale("2026-10", "US", "RES", "price", "18.64"),
    sale("2026-10", "CA", "RES", "price", "32.78"),
    sale("2026-09", "CA", "RES", "price", "30.86"),
]
YEARS = [
    sale("2025", "US", "RES", "price", "17.23"),
    sale("2024", "US", "RES", "price", "16.48"),
]


def generated(period, place, fuel, value):
    return {
        "period": period,
        "location": place,
        "fueltypeid": fuel,
        "sectorid": "99",
        "generation": value,
        "generation-units": "thousand megawatthours",
    }


def of_series(period, series, value, units):
    return {"period": period, "series": series, "value": value, "units": units}


def emitted(period, state, value, series="TETCE", unit="Million metric tons CO2"):
    return {
        "period": period,
        "seriesId": series,
        "stateId": state,
        "value": value,
        "unit": unit,
    }


# From the documentation, cut to a few entries.
TOP = {
    "id": "electricity",
    "name": "Electricity",
    "description": "EIA electricity survey data",
    "routes": [
        {
            "id": "retail-sales",
            "name": "Electricity Sales to Ultimate Customers",
            "description": "Electricity sales to ultimate customer by state and sector "
            "(number of customers, average price, revenue, and megawatthours of sales).",
        },
        {
            "id": "electric-power-operational-data",
            "name": "Electric Power Operations (Annual and Monthly)",
            "description": "Monthly and annual electric power operations by state, "
            "sector, and energy source.",
        },
    ],
}
RETAIL = {
    "id": "retail-sales",
    "name": "Electricity Sales to Ultimate Customers",
    "description": "Electricity sales to ultimate customer by state and sector.",
    "frequency": [
        {"id": "monthly", "format": "YYYY-MM"},
        {"id": "quarterly", "format": 'YYYY-"Q"Q'},
        {"id": "annual", "format": "YYYY"},
    ],
    "facets": [
        {"id": "stateid", "description": "State / Census Region"},
        {"id": "sectorid", "description": "Sector"},
    ],
    "data": {
        "price": {
            "alias": "Average Price of Electricity to Ultimate Customers",
            "units": "cents per kilowatthour",
        },
        "customers": {
            "alias": "Number of Ultimate Customers",
            "units": "number of customers",
        },
    },
    "startPeriod": "2001-01",
    "endPeriod": "2022-07",
}


def described(response):
    return json.dumps({"response": response, "apiVersion": "2.1.0"}).encode()
