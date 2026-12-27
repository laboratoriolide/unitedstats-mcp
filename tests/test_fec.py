"""Offline tests of the campaign money tools, with rows of FEC's bulk files."""

import asyncio
import io
import zipfile
from datetime import UTC, datetime

import pytest

from unitedstats.core.http import Download
from unitedstats.fec import candidates, committees, files
from unitedstats.fec.schemas import CandidateResult, CommitteeResult

# Rows as FEC published them on December 26, 2026.
TABLES = {
    "2024/weball24": """\
S6OH00163|BROWN, SHERROD|I|1|DEM|96530240.72|11884748.83|99564642.3|0|3428632.06|394230.48|0|0|0|0|0|0|79877201.03|OH|00||||||3085597.37|57800|12/31/2024|2000830.92|69880.9
S4OH00192|MORENO, BERNIE|C|2|REP|26920693.53|6508602.11|26388504.54|330646.29|60|378319.71|0|4500838.1|0|6761.24|0|8470685.25|14811193.79|OH|00||||||909531.43|53325|12/31/2024|201603.61|17600
S0OH00133|PORTMAN, ROB THE HONORA|I|2|REP|184205.25|0|638370.69|0|3120544.63|2666379.19|0|0|0|0|0|0|0|OH|00||||||0|0|12/31/2024|0|27000
H4MD03156|ELFRETH, SARAH KELLY|O|1|DEM|2276073.8|0|2245334.25|0|0|30739.55|0|0|0|0|0|0|1967896.39|MD|03||||||305518|250|12/31/2024|23253.33|5749
P40012155|SCOTT, TIMOTHY E.|C|2|REP|18856383.18|951728.12|34917284.04|124964.38|21778423.41|5717522.55|0|0|0|0|0|0|16176070.91|00|00||||||730400|0|12/31/2024|1153917.85|114000
S4SC00240|SCOTT, TIMOTHY E.|I|2|REP|18856383.18|951728.12|34917284.04|124964.38|21778423.41|5717522.55|0|0|0|0|0|0|16176070.91|SC|00||||||730400|0|12/31/2024|1153917.85|114000
S8FL00273|SCOTT, RICK SEN|I|2|REP|36696093.1|8562713.95|39942180.08|0|4044450.55|798363.57|1255016.07|20138834|0|0|0|24138834|5556639.68|FL|00||||||991223.07|52800|12/31/2024|107741.38|0
P80001571|TRUMP, DONALD J.|C|2|REP|29133.95|29133.95|29133.95|29133.95|0|0|0|0|0|0|0|0|0|00|00||||||0|0|08/08/2024|0|0
P40013039|DESANTIS, RON|C|2|REP|375129.07|0|375129.07|351933.43|0|0|0|0|0|0|0|0|374991.57|00|00||||||0|0|09/18/2023|0|0
""",
    "2024/ccl24": """\
S6OH00163|2024|2024|C00264697|S|P|246363
S6OH00163|2024|2024|C00555342|N|J|246583
S4OH00192|2024|2024|C00837484|S|P|252743
S0OH00133|2022|2024|C00458463|S|P|246454
H4MD03156|2024|2024|C00855353|H|P|255171
H4MD03263|2024|2024|C00864512|Q|U|256088
P40013039|2024|2024|C00834853|P|A|253352
P40013039|2024|2024|C00841130|V|U|253279
P80001571|2024|2024|C00580100|Q|U|248892
P80001571|2024|2024|C00828541|N|D|251654
P80001571|2024|2024|C00867275|P|A|258270
""",
    # The last row is made up: the first one, with the type of a filer that can be one
    # person. A real one would put a private person's name here.
    "2024/webk24": """\
C00010603|DNC SERVICES CORP / DEMOCRATIC NATIONAL COMMITTEE|Y|U|M|683665789.81|299613640.7|198991259.2|1236125.25|0|0|0|692095414.04|203303319.52|771011.55|1500|0|0|30552114.01|22122489.78|0|0|11926.12|0|13860160.42|0|12/31/2024
C00828541|NEVER SURRENDER, INC.|N|D|M|495853270.3|386611814.84|68570090.07|341116.46|0|0|0|471501651.83|0|493070.52|26550|0|0|3020902.11|27372520.58|11306642.52|0|0|0|0|0|12/31/2024
C00841130|RESTORE OUR NATION (RON PAC)|V|U|Q|45105879.19|5358102.96|33086229.63|61197.02|0|0|0|40489741.6|595028.44|7103990.02|11400|0|0|0|4616137.59|3225|0|1700|0|0|0|12/31/2024
C00580100|MAKE AMERICA GREAT AGAIN PAC|Q|U|Q|17425013.58|16815000|4913.26|0|0|0|0|17616420.3|0|10366.5|0|0|0|211750.15|20343.43|410041.74|0|0|0|0|0|12/31/2024
C00864512|DUNN'S DEMOCRACY DEFENDERS|Q|U|Q|6035485.49|0|5674152.47|59265|0|0|0|6028664.75|0|128553.36|0|0|0|0|6820.74|0|0|85860|210000|0|0|12/31/2024
C90000000|DNC SERVICES CORP / DEMOCRATIC NATIONAL COMMITTEE|I|U|M|683665789.81|299613640.7|198991259.2|1236125.25|0|0|0|692095414.04|203303319.52|771011.55|1500|0|0|30552114.01|22122489.78|0|0|11926.12|0|13860160.42|0|12/31/2024
""",
    "2022/webk22": """\
C00580100|MAKE AMERICA GREAT AGAIN PAC|Q|U|Q|18240153.7|6139851.75|26780.01|0|0|0|0|28777805.39|0|59636.47|7400|0|0|10749401.84|211750.15|17142.43|0|0|0|0|0|12/31/2022
""",
    "1980/weball80": """\
P60000668|REAGAN, RONALD||2|REP|62944165|760415|59916222|1172045|0|0|405218|531724|100|0|1141467|0|8121761|00|00||||||15075062|6959945|12/31/1980|49148266|48427830
""",
}
WAITS: list[float] = []


@pytest.fixture(autouse=True)
def served(monkeypatch):
    WAITS.clear()

    async def get(url):
        name = url.removeprefix(files.BASE).removesuffix(".zip")
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w") as archive:
            archive.writestr("table.txt", TABLES[name])
        day = datetime(2026, 12, 26, tzinfo=UTC)
        return Download(content.getvalue(), day, day)

    async def sleep(seconds):
        WAITS.append(round(seconds))

    monkeypatch.setattr(files, "get_file", get)
    monkeypatch.setattr(files.asyncio, "sleep", sleep)
    monkeypatch.setattr(files, "_next_turn", 0.0)


def ask(**arguments):
    return asyncio.run(candidates.get_candidate_money(**arguments))


def test_one_candidate_and_what_must_be_said():
    result = ask(candidate="Sherrod Brown", year=2023)
    assert result.period == "2023-2024"
    [row] = result.candidates
    figures = {
        "raised": 96530240.72,
        "spent": 99564642.3,
        "cash_left": 394230.48,
        "debts": 0,
        "from_individuals": 79877201.03,
        "from_pacs": 3085597.37,
        "from_party": 57800,
        "candidate_loans": 0,
        "transfers_in": 11884748.83,
        "transfers_out": 0,
    }
    assert row.model_dump(include=set(figures)) == figures
    assert (row.covers_to, row.running_in, row.adds_up) == ("2024-12-31", 2024, True)
    # Its joint fundraising committee is no PAC.
    assert result.linked_pacs == []
    said = " ".join(result.warnings)
    for words in ("two years, 2023-2024", "covers_to", "twice", "super PACs"):
        assert words in said
    assert "commercial" in result.provenance.licence
    assert "do not use these figures to train AI" in result.warnings[0]
    # A short first name finds the legal one, and the same money is not to be added up.
    tim = ask(candidate="Tim Scott", year=2024)
    assert [row.candidate_id for row in tim.candidates] == ["P40012155", "S4SC00240"]
    assert "Do not add them up" in " ".join(tim.warnings)
    # FEC asks for ten seconds between requests.
    assert WAITS == [0, 10, 20][: len(WAITS)] and len(WAITS) > 1


def test_a_campaign_that_became_a_pac_is_not_lost():
    result = ask(office="president", year=2024)
    found = [(p.committee_id, p.raised, p.pac_before) for p in result.linked_pacs]
    # The one that was a PAC two years before is the last.
    assert found == [
        ("C00828541", 495853270.3, False),
        ("C00841130", 45105879.19, False),
        ("C00580100", 17425013.58, True),
    ]
    assert any("do not rank" in warning for warning in result.warnings)
    # This candidate has no row at all.
    seat = ask(office="house", state="Maryland", district=3, year=2024)
    assert [row.name for row in seat.candidates] == ["ELFRETH, SARAH KELLY"]
    [pac] = seat.linked_pacs
    assert (pac.candidate_id, pac.candidate, pac.raised) == (
        "H4MD03263",
        None,
        6035485.49,
    )


def test_a_race_leaves_out_who_runs_in_another_year():
    result = ask(office="senate", state="OH", year=2024)
    assert [row.candidate_id for row in result.candidates] == ["S6OH00163", "S4OH00192"]
    assert any(
        "another year are left out: 1." in warning for warning in result.warnings
    )


def test_a_figure_the_file_lacks_is_not_zero():
    result = ask(candidate="Reagan", year=1980)
    [row] = result.candidates
    assert (row.raised, row.cash_left, row.debts) == (62944165, None, None)
    assert any("does not have cash_left, debts" in w for w in result.warnings)


def test_committees():
    result = asyncio.run(committees.get_committee_money(name="DNC", year=2024))
    [row] = result.committees
    figures = {
        "raised": 683665789.81,
        "spent": 692095414.04,
        "cash_left": 22122489.78,
        "debts": 0,
        "from_individuals": 198991259.2,
        "from_committees": 1236125.25,
        "to_committees": 11926.12,
        "independent_spending": 0,
        "transfers_in": 299613640.7,
        "transfers_out": 203303319.52,
    }
    assert row.model_dump(include=set(figures)) == figures


def test_no_person_can_appear():
    table = asyncio.run(files.committees(2024))
    assert "C90000000" not in {row.number for row in table.rows}
    fields = str(
        [CandidateResult.model_json_schema(), CommitteeResult.model_json_schema()]
    )
    for word in ("treasurer", "street", "address", "employer", "occupation", "zip"):
        assert word not in fields.lower()
