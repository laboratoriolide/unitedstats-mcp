"""Whether a place is above or below the nation, as far as the figures allow."""

from typing import NamedTuple

from unitedstats.calc.tools import calc_difference_test
from unitedstats.profile.schemas import Estimate, Verdict

SURVEYED = (
    "Tested with both margins of error at the 90 percent level. Where the nation "
    "includes the place, that makes the test a little stricter than it has to be."
)
UNCLEAR = "The margins of error do not allow saying that it is above or below."
OVERLAP = (
    "The two intervals overlap, so do not say that the place is above or below. That "
    "does not show that the two are equal."
)
APART = "The two intervals do not overlap."
NO_MARGIN = "One of the two has no margin of error, so they are not compared."
CONTROLLED = "Census sets both figures from its population estimates, with no margin."
RECORDS = (
    "These estimates come from records, not from a survey, and have no margin of error. "
    "They are compared to one decimal, because later vintages revise them."
)
TOTAL = "A total, which grows with the size of the place."


class Verdicts(NamedTuple):
    comparison: Verdict
    why: str


def plainly(place: float, reference: float) -> Verdict:
    if place == reference:
        return "no clear difference"
    return "above" if place > reference else "below"


def by_margins(place: Estimate, reference: Estimate) -> Verdicts:
    """For two survey estimates with margins at the 90 percent level."""
    if place.margin_of_error is None or reference.margin_of_error is None:
        return Verdicts("not compared", NO_MARGIN)
    if place.margin_of_error == reference.margin_of_error == 0:
        return Verdicts(plainly(place.value, reference.value), CONTROLLED)
    test = calc_difference_test(
        reference.value,
        reference.margin_of_error,
        place.value,
        place.margin_of_error,
    )
    if not test.significant:
        return Verdicts("no clear difference", UNCLEAR)
    return Verdicts(plainly(place.value, reference.value), SURVEYED)


def by_intervals(place: Estimate, reference: Estimate) -> Verdicts:
    """For estimates of one model, which are related and so cannot be tested."""
    if None in (place.low, place.high, reference.low, reference.high):
        return Verdicts("not compared", NO_MARGIN)
    assert place.low is not None and place.high is not None
    assert reference.low is not None and reference.high is not None
    if place.low > reference.high:
        return Verdicts("above", APART)
    if place.high < reference.low:
        return Verdicts("below", APART)
    return Verdicts("no clear difference", OVERLAP)
