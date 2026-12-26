"""G.17, G.19, H.6 and the wealth file revise the past, so copies are kept.

The G.17 file is about 9 MB and changes once a month, and at the annual revision.
H.15 and H.10 are not kept: market rates are not revised, and their files change every
business day or week. The dollar indexes of H.10 are revised, and have no copy.
"""

from unitedstats.archive.model import ArchivedFile, Reading
from unitedstats.core.errors import InvalidInput
from unitedstats.frb import constants, wealth
from unitedstats.frb.constants import RELEASES, ReleaseId
from unitedstats.frb.parse import parse


def _read(content: bytes, series_id: str) -> Reading | None:
    name = series_id.strip().upper()
    series = parse(content, only=name).get(name)
    if series is None:
        return None
    return Reading(title=series.title, units=series.units, values=series.values)


def _read_wealth(content: bytes, series_id: str) -> Reading | None:
    try:
        by, _, _, _ = wealth.split_series(series_id)
        return wealth.read_table(wealth.parse(content, only=by)[by], series_id)
    except InvalidInput:
        return None


def _file(file_id: str, release: ReleaseId, example: str) -> ArchivedFile:
    return ArchivedFile(
        file_id=file_id,
        agency=constants.AGENCY,
        title=RELEASES[release].title,
        url=RELEASES[release].url,
        read=_read,
        example_series=example,
        series_help="A series name from frb_search_series.",
    )


ARCHIVED = (
    _file("frb-g17", "G17", "IP.B50001.S"),
    _file("frb-g19", "G19", "DTCTL.M"),
    _file("frb-h6", "H6", "M2.M"),
    ArchivedFile(
        file_id="frb-dfa",
        agency=constants.AGENCY,
        title=wealth.TITLE,
        url=wealth.URL,
        read=_read_wealth,
        example_series="wealth/net_worth/share/Top 1%",
        series_help=f"{wealth.FORM}, with the names of frb_get_wealth_distribution.",
    ),
)
