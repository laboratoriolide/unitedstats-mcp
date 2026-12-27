"""Reads household debt figures again for check_answer."""

from typing import cast

from unitedstats.answer_check.reading import pick, split_id
from unitedstats.answer_check.schemas import ReadObservation, ReadSeries
from unitedstats.core.errors import InvalidInput, NotFound
from unitedstats.core.models import Provenance
from unitedstats.nyfed import debt
from unitedstats.nyfed import debt_constants as names
from unitedstats.nyfed.debt_constants import HouseholdMeasure, StateMeasure

NATION_ID, STATE_ID = "hhdc", "hhdc-state"
FORM = "'hhdc/balance/mortgage' or 'hhdc-state/debt_per_person/Texas'"


async def read(series_id: str) -> tuple[ReadSeries, list[Provenance]]:
    kind, measure, rest = split_id(series_id, 3, FORM)
    file, cached = await debt.load()
    if kind.lower() == STATE_ID:
        measure = pick(measure, names.BY_STATE, "state measure of household debt")
        places = debt.resolve_states([rest])
        if len(places) > 1:
            raise InvalidInput(f"Give one place, not {rest!r}.")
        place = places[0]
        about = names.BY_STATE[cast(StateMeasure, measure)]
        values = debt.state_table(file, cast(StateMeasure, measure)).get(place, {})
    else:
        measure = pick(measure, names.HOUSEHOLD, "measure of household debt")
        loan, place = pick(rest, names.LOANS, "kind of loan"), names.NATION
        about = names.HOUSEHOLD[cast(HouseholdMeasure, measure)]
        table = debt.household_table(file, cast(HouseholdMeasure, measure))
        values = table.get(loan, {})
    observations = {
        quarter: ReadObservation(value)
        for quarter, value in values.items()
        if value is not None
    }
    if not observations:
        raise NotFound(f"The New York Fed publishes no {measure} for {rest}.")
    # A year is its last quarter: the balance then, or what became late in the year.
    observations |= {q[:4]: v for q, v in observations.items() if q.endswith("Q4")}
    series = ReadSeries(
        observations,
        units=about.units,
        place=place,
        note=f"{about.definition} A year is its fourth quarter.",
    )
    return series, [debt.provenance(file, cached)]
