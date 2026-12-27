"""The FBI's figures, with rows cut from its real answers and files, read 2026-12-26."""

import asyncio
import csv
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import openpyxl
import pytest
from fastmcp import Client

from unitedstats import server
from unitedstats.answer_check.schemas import CitedFigure
from unitedstats.answer_check.tools import check_answer
from unitedstats.calc.adjust import calc_per_person
from unitedstats.core import cache, http, keys
from unitedstats.core.errors import (
    InvalidInput,
    NotFound,
    UpstreamError,
    UpstreamUnavailable,
)
from unitedstats.core.search import closest
from unitedstats.fbi import crime as reports
from unitedstats.fbi import files, yearly
from unitedstats.fbi.constants import API, KEY
from unitedstats.fbi.schemas import Month
from unitedstats.irs.constants import STATES
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import reproduce_code

SECRET = "a-made-up-key"
# Month, offenses, clearances, rate, population, and the population covered.
NATION = """
06-2021 81673 32278 31.6 335395039 258441571
01-2025 85264 40248 25.46 345206793 334942957
02-2025 77390 37478 23.16 345206793 334213878
03-2025 92079 43189 27.52 345206793 334563613
04-2025 93578 44316 27.98 345206793 334482729
05-2025 100543 46830 30.07 345206793 334334673
06-2025 97819 45025 29.26 345206793 334328456
07-2025 100793 48579 30.22 345206793 333531200
08-2025 97948 46299 29.37 345206793 333502192
09-2025 92911 44112 27.86 345206793 333526145
10-2025 90010 43655 27.03 345206793 332948787
11-2025 84535 40143 25.4 345206793 332755009
12-2025 88597 40086 26.62 345206793 332781753
01-2026 76372 38425 24.14 345206793 316357161
02-2026 70505 35644 22.37 345206793 315140860
03-2026 82826 41195 26.39 345206793 313863067
04-2026 82302 40730 26.48 345206793 310785661
05-2026 87747 43211 28.54 345206793 307428575
06-2026 82803 41383 27.09 345206793 305661823
07-2026 83836 42490 27.8 345206793 301581177
08-2026 80345 40250 26.9 345206793 298653398
09-2026 71583 36349 24.65 345206793 290373306
10-2026 59704 28490 23.28 345206793 256430622
11-2026 32180 15613 17.65 345206793 182358033
12-2026 3187 1760 4.59 345206793 69507070
"""
PROVIDENCE = """
01-2026 36 14 18.43 195376 195376
02-2026 47 18 24.06 195376 195376
03-2026 43 18 22.01 195376 195376
04-2026 53 26 27.13 195376 195376
05-2026 48 17 24.57 195376 195376
06-2026 55 15 28.15 195376 195376
07-2026 54 25 27.64 195376 195376
08-2026 null null null 195376 null
09-2026 null null null 195376 null
10-2026 null null null 195376 null
11-2026 null null null 195376 null
12-2026 null null null 195376 null
"""
FLORIDA = """
01-2025 3123 1675 15.77 23462518 19808510
02-2025 3152 1524 15.96 23462518 19744753
03-2025 3555 1827 17.79 23462518 19981589
04-2025 3723 2025 18.6 23462518 20015173
05-2025 3787 2048 18.98 23462518 19953761
06-2025 3529 1953 17.55 23462518 20105795
07-2025 3651 2146 18.21 23462518 20053779
08-2025 3509 2065 17.33 23462518 20245049
09-2025 3464 1831 17.18 23462518 20167736
10-2025 3618 1891 18.02 23462518 20082122
11-2025 3485 1675 17.37 23462518 20058145
12-2025 10920 2097 54.39 23462518 20076862
01-2026 3655 1963 20.53 23462518 17806402
02-2026 3068 1589 17.36 23462518 17668331
03-2026 3795 2113 21.29 23462518 17826845
04-2026 3757 2057 21.07 23462518 17834724
05-2026 3904 2147 22.02 23462518 17731851
06-2026 3865 2153 21.85 23462518 17685326
07-2026 3726 2070 21.73 23462518 17150287
08-2026 3551 1993 20.79 23462518 17081179
09-2026 3068 1759 18.54 23462518 16549795
10-2026 2575 1456 17.12 23462518 15038389
11-2026 1427 785 11.52 23462518 12389198
12-2026 81 52 1.37 23462518 5930876
"""
# From the list of agencies of Rhode Island.
AGENCIES = {
    "PROVIDENCE": [
        ("RI0040400", "East Providence Police Department", "City", "2004-01-01"),
        ("RI0040900", "Providence Police Department", "City", "2006-01-01"),
        ("RI0040700", "North Providence Police Department", "City", "2003-05-01"),
    ],
    "NOT SPECIFIED": [
        ("RIRSP0900", "State Police: Wickford", "State Police", "2004-04-01"),
    ],
}
# What the API sent, with the status of a good answer, on 2026-12-26.
BROKEN = b"upstream connect error or disconnect/reset before headers. reset reason"


def answer(place, rows):
    table = [row.split() for row in rows.split("\n") if row]
    column = [
        {row[0]: json.loads(row[i]) for row in table} for i in range(1, len(table[0]))
    ]
    offenses, clearances, rates, population, covered = column
    counts = {f"{place} Offenses": offenses, f"{place} Clearances": clearances}
    # The rates come with those of the nation, whatever the place.
    beside = {"United States Offenses": {}} | {f"{place} Offenses": rates}
    return {
        "offenses": {"rates": beside, "actuals": counts},
        "populations": {
            "population": {place: population},
            "participated_population": {place: covered},
        },
        "cde_properties": {"last_refresh_date": {"UCR": "12/15/2026"}},
    }


BODIES = {
    "national": answer("United States", NATION),
    "state/FL": answer("Florida", FLORIDA),
    "agency/RI0040900": answer("Providence Police Department", PROVIDENCE),
    "byStateAbbr/RI": {
        county: [
            {
                "ori": ori,
                "agency_name": name,
                "agency_type_name": kind,
                "nibrs_start_date": since,
                "counties": county,
            }
            for ori, name, kind, since in rows
        ]
        for county, rows in AGENCIES.items()
    },
}


@pytest.fixture
def fbi(monkeypatch):
    """The API as it answers. `asked` holds the requests; `reply` replaces answers."""
    asked, reply = [], []

    async def attempt(method, url, timeout, past_end, **more):
        asked.append((url, more))
        if reply:
            if isinstance(reply[0], Exception):
                raise reply[0]
            return reply[0]
        body = next((b for part, b in BODIES.items() if part in url), None)
        if body is None:
            return httpx.Response(404)
        return httpx.Response(200, json=body)

    monkeypatch.setattr(http, "_attempt", attempt)
    monkeypatch.setattr(keys, "_held", {KEY: SECRET})
    return asked, reply


def get(crime="violent_crime", *arguments):
    return asyncio.run(reports.get_reported_crime(crime, *arguments))


def test_the_newest_months_with_few_reports_are_left_out(fbi):
    result = get()
    newest = result.months[0]
    assert (newest.month, newest.offenses, newest.rate) == ("2026-09", 71583, 24.65)
    assert (newest.covered_population, newest.coverage_percent) == (290373306, 84.1)
    assert result.place == "United States" and result.updated == "12/15/2026"
    left_out = next(w for w in result.warnings if w.startswith("Left out"))
    assert "2026-10, 2026-11, 2026-12" in left_out


def test_months_asked_for_come_with_a_warning(fbi):
    result = get("violent_crime", None, None, "2026-08", "2026-11")
    assert [r.low_coverage for r in result.months] == [True, True, False, False]
    warning = next(w for w in result.warnings if "under 80 percent" in w)
    assert "2026-10, 2026-11 (as little as 52.8 percent)" in warning
    old = get("violent_crime", None, None, "2021-06", "2021-06")
    assert old.months[0].low_coverage and old.months[0].coverage_percent == 77.1
    assert any("NIBRS" in w for w in old.warnings)


def test_a_year_has_its_share_solved_and_no_total(fbi):
    # "Reported Crimes in the Nation, 2025" has 1,119,768 crimes and 47.4 percent.
    result = get("violent_crime", None, None, "2025-01", "2025-12")
    assert result.share_solved == 47.2
    assert sum(r.offenses for r in result.months) == 1101467
    assert "1101467" not in result.model_dump_json()
    assert any("Do not add the months" in w for w in result.warnings)


def test_no_report_is_not_zero(fbi):
    city = get("violent_crime", None, "ri0040900")
    assert city.place == "Providence Police Department"
    assert (city.months[0].month, city.months[0].offenses) == ("2026-07", 54)
    silent = get("violent_crime", None, "RI0040900", "2026-09", "2026-10")
    assert {r.offenses for r in silent.months} == {None}
    assert silent.share_solved is None
    assert any("not zero crime" in w for w in silent.warnings)


def test_a_year_reported_in_december_is_marked(fbi):
    # The coverage is 85 percent all year, so it does not show the problem.
    florida = get("violent_crime", "Florida")
    december = florida.months[0]
    assert (december.month, december.offenses) == ("2025-12", 10920)
    assert not december.low_coverage and all(r.uneven_year for r in florida.months)
    assert any("The months of 2025 mislead" in w for w in florida.warnings)
    assert florida.share_solved is None
    assert not any(r.uneven_year for r in get().months)


@pytest.mark.parametrize(
    ("months", "uneven"),
    [
        # A small agency with one yearly report, with chance, and with a real rise.
        ([0] * 11 + [9], True),
        ([2, 0, 1, 3, 1, 2, 0, 1, 2, 1, 1, 4], False),
        ([100, 100, 120, 130, 150, 170, 190, 210, 230, 250, 270, 290], False),
    ],
)
def test_chance_and_a_real_rise_are_not_marked(months, uneven):
    rows = [
        Month(
            month=f"2024-{number:02d}",
            offenses=offenses,
            rate=None,
            clearances=0,
            covered_population=None,
            coverage_percent=None,
            low_coverage=False,
        )
        for number, offenses in enumerate(months, 1)
    ]
    marked = reports.mark_uneven_years(rows)
    assert {row.uneven_year for row in marked} == {uneven}


def test_an_agency_is_found_by_name(fbi):
    found = asyncio.run(reports.search_agencies("Rhode Island", "Providence"))
    assert found.agencies[0].ori == "RI0040900" and found.total == 3
    with pytest.raises(NotFound, match="No agency in Rhode Island"):
        asyncio.run(reports.search_agencies("RI", "Boston"))


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        (("Chicago",), "is not a state"),
        ((None, "RI0040900/../x"), "is not the code of an agency"),
        ((None, None, "2019-01"), "start in 2021-01"),
        ((None, None, "2025-05", "2025-01"), "is after end"),
    ],
)
def test_wrong_arguments_are_explained_before_asking(fbi, arguments, says):
    with pytest.raises(InvalidInput, match=says):
        get("violent_crime", *arguments)


def test_an_error_with_a_good_status_is_never_a_result(fbi):
    fbi[1].append(httpx.Response(200, content=BROKEN))
    with pytest.raises(UpstreamUnavailable, match="try again"):
        get()
    fbi[1][0] = httpx.Response(200, json={"offenses": None})
    with pytest.raises(UpstreamError, match="form not known"):
        get()
    # Neither is kept: the next call asks again.
    fbi[1].clear()
    assert get().months


REFUSAL = {"error": {"code": "API_KEY_INVALID", "message": f"{SECRET} is not valid"}}


def test_the_key_is_shown_nowhere(fbi, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    kept, shown = [], []
    load = cache.load

    async def watched(name, *rest):
        kept.append(name)
        return await load(name, *rest)

    monkeypatch.setattr(cache, "load", watched)
    asked, reply = fbi
    result = get()
    shown += [result.model_dump_json(), result.citation, result.provenance.url]
    # It goes in a header, which no redirect may carry to another site.
    url, sent = asked[0]
    assert sent["headers"] == {"X-Api-Key": SECRET} and SECRET not in url
    assert sent["follow_redirects"] is False

    cache.clear()
    failures = (
        httpx.Response(403, json=REFUSAL),
        httpx.Response(429, json=REFUSAL),
        httpx.Response(200, content=BROKEN + SECRET.encode()),
        httpx.Response(302, headers={"location": f"https://example.org/{SECRET}"}),
        httpx.ConnectError(f"no connection for {SECRET}"),
    )
    for failure in failures:
        http._hosts.clear()
        reply[:] = [failure]
        with pytest.raises(
            (InvalidInput, UpstreamError, UpstreamUnavailable)
        ) as refused:
            get()
        shown.append(str(refused.value))
    assert "did not accept the key" in shown[3] and "api.data.gov/signup" in shown[3]
    code = reproduce_code("fbi_get_reported_crime", {"crime": "homicide"})
    shown += [code.model_dump_json(), *kept, caplog.text]
    assert kept and not [text for text in shown if SECRET in text]


def test_a_key_that_cannot_be_sent_is_not_repeated(fbi, monkeypatch):
    monkeypatch.setattr(keys, "_held", {KEY: "two\nlines"})
    with pytest.raises(InvalidInput, match="did not accept") as refused:
        get()
    assert "lines" not in str(refused.value) and not fbi[0]


def test_the_tools_are_there_only_with_a_key(monkeypatch):
    names = ("fbi_get_reported_crime", "fbi_search_agencies")

    async def found():
        async with Client(server.mcp) as client:
            query = {"query": "FBI crime reported to police"}
            return (await client.call_tool("search_tools", query)).content[0].text

    assert not any(name in asyncio.run(found()) for name in names)
    monkeypatch.setattr(keys, "_held", {})
    monkeypatch.setattr(closest, "tools", list(closest.tools))
    monkeypatch.setattr(server.clear_errors, "names", list(server.clear_errors.names))
    with pytest.raises(InvalidInput, match="needs a free key"):
        get()
    server.offer_with_keys({KEY: SECRET})
    try:
        assert all(name in asyncio.run(found()) for name in names)
    finally:
        for name in names:
            server.mcp.local_provider.remove_tool(name)


def cited(series_id, period, value, **more):
    return CitedFigure(
        source="fbi", series_id=series_id, period=period, value=value, **more
    )


def test_answers_are_checked(fbi):
    result = asyncio.run(
        check_answer(
            "How much crime is reported in the US and in Providence?",
            [
                cited("offenses/violent_crime/US", "2025-12", "88,597"),
                cited("rate/violent_crime/US", "2026-09", "24.65"),
                cited("share_solved/violent_crime/US", "2025", "47.2", unit="percent"),
                cited("offenses/violent_crime/RI0040900", "2026-07", "54"),
                cited("offenses/violent_crime/US", "2025-11", "88,597"),
                cited("offenses/violent_crime/US", "2025", "1,101,467"),
                cited("offenses/violent_crime/RI0040900", "2026-09", "0"),
                cited("offenses/violent_crime/US", "2026-11", "32,180"),
            ],
        )
    )
    assert {0, 1, 2, 3} <= set(result.confirmed)
    assert {p.figure for p in result.problems if p.check == "value"} == {4}
    assert not {5, 6} & set(result.confirmed)
    # A month that half the country has reported is not the newest to give.
    assert not any("2026-12" in p.problem + p.fix for p in result.problems)
    assert any(n.figure == 7 and "52.8 percent" in n.note for n in result.notes)


def test_reports_are_not_divided_by_the_whole_population(fbi):
    with pytest.raises(InvalidInput, match="part of the population"):
        asyncio.run(
            calc_per_person("fbi", "offenses/violent_crime/Florida", ["2025-11"])
        )


def test_without_a_key_nothing_is_called_wrong(monkeypatch):
    monkeypatch.setattr(keys, "_held", {})
    figure = cited("offenses/homicide/US", "2025-12", "900")
    result = asyncio.run(check_answer("How many murders?", [figure]))
    assert not result.problems and not result.confirmed
    assert KEY in result.not_checked[0].note


def calls(question):
    return [
        (s.tool, s.arguments)
        for topic in plan_query(question).topics
        for s in topic.steps
        if s.tool.startswith("fbi_")
    ]


CRIME = "fbi_get_reported_crime"
YEARLY = "fbi_get_yearly_crime"
CITY = "fbi_get_city_crime"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # A year needs no key, so the plan never sends it to the tool that does.
        (
            "How many murders were there in Houston, Texas in 2025?",
            [(CITY, {"city": "Houston", "state": "Texas", "years": [2025]})],
        ),
        (
            "Are car thefts in Colorado falling?",
            [(YEARLY, {"crime": "motor_vehicle_theft", "state": "Colorado"})],
        ),
        ("What share of murders is solved?", [(CRIME, {"crime": "homicide"})]),
        ("How many hate crimes were there in Ohio?", []),
    ],
)
def test_plans(monkeypatch, question, expected):
    monkeypatch.setattr(keys, "_held", {KEY: SECRET})
    assert calls(question) == expected


def test_both_topics_say_how_they_differ():
    topics = plan_query("Is there more violent crime in Chicago?").topics
    police, survey = (" ".join(topic.caveats) for topic in topics)
    assert "not reported to police" in survey and "homicide included" in survey
    assert "crimes nobody reported" in police and "Do not rank" in police


@pytest.fixture
def web():
    """The API on this computer. The first answer is the 503 it often gives."""
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append(self.headers["X-Api-Key"])
            busy = len(received) == 1
            body = BROKEN if busy else json.dumps(BODIES["agency/RI0040900"]).encode()
            self.send_response(503 if busy else 200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    site = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=site.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{site.server_port}", received
    site.shutdown()


def run(language, folder, site, given):
    program = sys.executable if language == "python" else shutil.which("Rscript")
    if program is None:
        # CI sets REQUIRE_R, so a missing R cannot pass unnoticed there.
        assert not os.environ.get("REQUIRE_R"), "Rscript is not installed"
        pytest.skip("Rscript is not installed")
    asked = {"crime": "violent_crime", "agency": "RI0040900"}
    code = reproduce_code(CRIME, asked, language).scripts[0].code
    save = {
        "python": '\ndata.write_csv("out.csv", null_value="NA")\n',
        "r": '\nwrite.csv(data, "out.csv", row.names = FALSE)\n',
    }[language]
    path = folder / "script"
    path.write_text(code.replace(API, site) + save, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != KEY} | given
    return subprocess.run(
        [program, str(path)],
        check=False,
        cwd=folder,
        env=env | {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.mark.parametrize("language", ["python", "r"])
def test_the_scripts_give_what_the_tool_gives(language, web, tmp_path, fbi):
    site, received = web
    done = run(language, tmp_path, site, {KEY: SECRET})
    assert done.returncode == 0, done.stderr
    assert received == [SECRET, SECRET]
    with open(tmp_path / "out.csv", encoding="utf-8") as file:
        rows = [(r["month"], int(r["offenses"])) for r in csv.DictReader(file)]
    ours = get("violent_crime", None, "RI0040900").months
    assert rows == [(r.month, r.offenses) for r in ours]
    # The key is in no file and in nothing printed.
    written = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert any("raw" in p.parts for p in written)
    assert not any(SECRET.encode() in p.read_bytes() for p in written)
    assert SECRET not in done.stdout + done.stderr
    stopped = run(language, tmp_path, site, {})
    assert stopped.returncode != 0 and f"Set {KEY}" in stopped.stderr


# From the FBI's file of estimates. North Dakota has the letters of North Carolina, New
# Hampshire's note is beside Nebraska, and one note is about two states.
ESTIMATED = [
    files.ESTIMATE_COLUMNS,
    [1997, "NE", "Nebraska", 1657000, 7265, 50, 406, None, 1097, 5712, 63717, 9813]
    + [48363, 5541, "The percent changes within the geographic division "],
    [1997, "NH", "New Hampshire", 1173000, 1328, 16, 395, None, 274, 643, 29635, 4612]
    + [23430, 1593, None],
    [2005, None, None, 296507061, 1390745, 16740, 94347, None, 417438, 862220]
    + [10174754, 2155448, 6783447, 1235859, None],
    [2006, None, None, 299398484, 1435123, 17309, 94472, None, 449246, 874096]
    + [10019601, 2194993, 6626363, 1198245, None],
    [2022, "NC", "     North Carolina", 10698973, 43361, 871, None, 3345, 5850, 33295]
    + [221436, 39702, 160447, 21287, None],
    [2022, "NC", "     North Dakota", 779261, 2226, 29, None, 464, 215, 1518]
    + [15646, 2806, 10836, 2004, None],
    [2025, "FL", "     Florida3", 23462518, 61203, 748, None, 6390, 8574, 45491]
    + [275952, 30525, 228781, 16646, None],
    [2025, "ND", "     North Dakota3", 799358, 1903, 12, None, 352, 148, 1391, 11658]
    + [1621, 8810, 1227]
    + ["3 Limited data for 2025 were available for Florida and North Dakota."],
]
# Table 1: year, population, violent crimes, homicides and rapes.
CORRECTED = """
2006 299398484 1429035 17182 89075
2007 301621157 1417172 17153 86357
2008 304059724 1386901 16386 84862
2009 307006550 1321401 15425 85472
2010 308745538 1249086 14698 85479
2011 311591917 1204843 14694 83661
2012 313914040 1214195 14954 84454
2013 316128839 1198066 14261 115482
2014 318857056 1185081 14158 117636
2015 321418820 1228353 15829 124816
2016 323127513 1281490 17317 131029
2017 325719178 1258938 17276 136646
2018 327167434 1225812 16366 144505
2019 328239355 1209785 16501 143316
2020 329484123 1282240 21758 131998
20214 331894354 1229790 21445 144797
2022 333287557 1298174 21923 143607
2023 334914895 1278056 19935 136808
2024 340110988 1234163 17206 133405
2025 341784857 1119768 14085 123332
"""
CRIMES = [
    "Violent\ncrime3",
    "Murder and\nnonnegligent \nmanslaughter",
    "Rape3",
    "Robbery",
    "Aggravated \nassault",
    "Property \ncrime",
    "Burglary",
    "Larceny-\ntheft",
    "Motor \nvehicle \ntheft",
]


def workbook(rows):
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    content = io.BytesIO()
    book.save(content)
    return content.getvalue()


def zipped(rows):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as folder:
        folder.writestr("CIUS_Table_8_2025.xlsx", workbook(rows))
    return content.getvalue()


def signed(path):
    return f"https://bucket.s3.amazonaws.com/{path}?X-Amz-Signature=secret"


@pytest.fixture
def published(monkeypatch):
    """The FBI's files as it serves them. The newest table of cities is not out."""
    newest = files._recent()[0]
    estimated = [list(row) for row in ESTIMATED]
    estimated[1][-1] += "in which New Hampshire is categorized were applied."
    nation = [
        [int(cell) for cell in line.split()] for line in CORRECTED.split("\n") if line
    ]
    # The parser refuses a table with few states, so the others have an empty town.
    towns = [[name, "Emptytown"] for name in STATES.values() if name != "Illinois"]
    cities = [
        ["State", "City", "Population", *CRIMES],
        ["Illinois2", "Chicago", 2715488, 11417, 346, 1651, 5672, 3748, 79901, 6182]
        + [55692, 18027],
        [None, "Chicago Heights", 26329, 211, 4, 10, 51, 146, 779, None, 487, 196],
        *towns,
        ["2 Limited data were available."],
    ]
    kept = {
        files.ESTIMATES.format(year=newest): workbook(estimated),
        files.NATION.format(year=newest, first=newest - 19): workbook(
            [["Year", "Population2", *CRIMES], *nation, ["1 Estimates are updated."]]
        ),
        files.CITIES.format(year=newest - 1): zipped(cities),
        files.CITIES.format(year=newest - 2): zipped(cities),
    }

    async def attempt(method, url, timeout, past_end, params=None, **more):
        if params:
            path = params["key"]
            return httpx.Response(
                200, json={path: signed(path)} if path in kept else {}
            )
        body = next((b for p, b in kept.items() if signed(p) == url), None)
        return httpx.Response(403 if body is None else 200, content=body or b"")

    monkeypatch.setattr(http, "_attempt", attempt)
    monkeypatch.setattr(keys, "_held", {})
    return kept


def by_year(crime, *arguments):
    result = asyncio.run(yearly.get_yearly_crime(crime, *arguments))
    return {row.year: row for row in result.years}, result


def test_a_state_has_its_own_rows_and_notes(published):
    north_dakota, result = by_year("violent_crime", "ND", 2022)
    assert (north_dakota[2022].offenses, north_dakota[2022].rate) == (2226, 285.7)
    assert "Limited data for 2025" in result.fbi_notes[0].text
    assert by_year("violent_crime", "NC", 2022, 2022)[0][2022].offenses == 43361
    assert "Limited data for 2025" in by_year("homicide", "FL")[1].fbi_notes[0].text
    # The note beside Nebraska is about New Hampshire.
    assert not by_year("homicide", "NE", 1997, 1997)[1].fbi_notes
    assert by_year("homicide", "NH", 1997, 1997)[1].fbi_notes


def test_the_nation_has_the_corrected_figures(published):
    rows, result = by_year("violent_crime", None, 2005)
    # The rates are those the FBI prints. The other file has 1,435,123 for 2006.
    assert (rows[2006].offenses, rows[2006].rate) == (1429035, 477.3)
    assert (rows[2005].offenses, rows[2005].rate) == (1390745, 469.0)
    assert any("2005 to 2006" in warning for warning in result.warnings)
    # The year is written 20214, for footnote 4.
    assert [year for year, row in rows.items() if row.not_comparable] == [2021]
    # No figure is not zero.
    assert by_year("robbery", None, 2024, 2024)[0][2024].offenses is None


def test_a_city_is_found_in_its_state(published):
    result = asyncio.run(yearly.get_city_crime("chicago", "IL"))
    rows = {row.crime: row for row in result.rows}
    assert (rows["homicide"].offenses, rows["homicide"].rate) == (346, 12.7)
    heights = asyncio.run(yearly.get_city_crime("Chicago Heights", "Illinois"))
    assert {r.crime: r.offenses for r in heights.rows}["burglary"] is None
    with pytest.raises(NotFound, match="only cities whose police sent a full"):
        asyncio.run(yearly.get_city_crime("Springfield", "IL"))
    with pytest.raises(InvalidInput, match="not the name of a city"):
        reproduce_code(CITY, {"city": 'x"); quit("', "state": "IL"})


def test_a_signed_address_is_not_shown(published, monkeypatch):
    path = next(iter(published))
    monkeypatch.setattr(
        files, "_address", lambda asked: asyncio.sleep(0, signed(asked + "x"))
    )
    with pytest.raises((UpstreamError, UpstreamUnavailable, NotFound)) as refused:
        by_year("homicide", "TX")
    assert path in str(refused.value) and "Signature" not in str(refused.value)


def test_yearly_answers_are_checked_without_a_key(published):
    result = asyncio.run(
        check_answer(
            "Crimes in the US, North Dakota and Chicago in 2021, 2022, 2024 and 2025",
            [
                cited("yearly/violent_crime/US", "2025", "1,119,768"),
                cited("yearly_rate/violent_crime/North Dakota", "2022", "285.7"),
                cited(
                    "city/homicide/Chicago, Illinois", str(files._recent()[1]), "346"
                ),
                cited("yearly/violent_crime/US", "2021", "1,229,790"),
                cited("yearly/violent_crime/US", "2024", "1,119,768"),
            ],
        )
    )
    assert {0, 1, 2, 3} <= set(result.confirmed)
    assert {p.figure for p in result.problems if p.check == "value"} == {4}
    assert any(n.figure == 3 and "not to compare" in n.note for n in result.notes)
