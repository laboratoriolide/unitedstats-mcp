"""The figures, sentences and charts of the Barometer page, from site/barometer/.

scripts/capture_barometer.py saves the answers there. Nothing on the page is typed: each
figure is read or computed from an answer, and each sentence chooses its words from the
figures, so new data cannot leave a false one. The text that never changes is in
site/pages/barometer.html.
"""

import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime
from html import escape
from pathlib import Path
from typing import Any, NamedTuple

from scripts.site_examples import Language
from unitedstats.core.cache import EASTERN

ANSWERS = Path(__file__).parent.parent / "site" / "barometer"

JOBS, UNEMPLOYMENT, PAY = "CES0000000001", "LNS14000000", "CES0500000003"
CPI, CPI_MONTH = "CUUR0000SA0", "CUSR0000SA0"
CORE, CORE_MONTH = "CUUR0000SA0L1E", "CUSR0000SA0L1E"
BLS_SERIES = (JOBS, UNEMPLOYMENT, PAY, CPI, CPI_MONTH, CORE, CORE_MONTH)
YIELD_DAY, YIELD_MONTH = "RIFLGFCY10_N.B", "RIFLGFCY10_N.M"
PERMITS, STARTS = "RESCONST/APERMITS/TOTAL/US/SA", "RESCONST/ASTARTS/TOTAL/US/SA"
SALES, SALES_CHANGE = "MARTS/44X72/SM/US/SA", "MARTS/44X72/MPCSM/US/SA"

SHOWN = 48  # Months in a chart.
# For a 90 percent confidence level, the one Census uses.
Z90 = 1.645

Part = dict[str, Any]  # What capture_barometer.py saves: when, and each call's answer.
Values = dict[str, float]  # Period -> value, without the periods that have none.

MONTHS = {
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
    "es": [
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ],
}
QUARTERS = {
    "en": ("first", "second", "third", "fourth"),
    "es": ("primer", "segundo", "tercer", "cuarto"),
}
SPANISH_STATES = {
    "District of Columbia": "Washington D. C.",
    "Hawaii": "Hawái",
    "Louisiana": "Luisiana",
    "Michigan": "Míchigan",
    "Mississippi": "Misisipi",
    "Missouri": "Misuri",
    "New Hampshire": "Nuevo Hampshire",
    "New Jersey": "Nueva Jersey",
    "New Mexico": "Nuevo México",
    "New York": "Nueva York",
    "North Carolina": "Carolina del Norte",
    "North Dakota": "Dakota del Norte",
    "Oregon": "Oregón",
    "Pennsylvania": "Pensilvania",
    "South Carolina": "Carolina del Sur",
    "South Dakota": "Dakota del Sur",
    "West Virginia": "Virginia Occidental",
}
# Where each state goes on the map of equal squares, row by row.
STATE_MAP = """
AK .. .. .. .. .. .. .. .. .. ME
.. .. .. .. .. .. .. .. .. VT NH
WA ID MT ND MN IL WI MI NY RI MA
OR NV WY SD IA IN OH PA NJ CT ..
CA UT CO NE MO KY WV VA MD DE ..
.. AZ NM KS AR TN NC SC DC .. ..
.. .. .. OK LA MS AL GA .. .. ..
HI .. .. TX .. .. .. .. FL .. ..
"""
# Start of a release's title -> its name on the page and the section it feeds.
RELEASES = {
    "Employment Situation": ("Jobs report", "Informe de empleo", "jobs"),
    "Consumer Price Index": ("Consumer prices", "Precios al consumidor", "prices"),
    "Advance Monthly Sales for Retail": ("Retail sales", "Ventas minoristas", "retail"),
    "New Residential Construction": (
        "Building permits and housing starts",
        "Permisos y viviendas iniciadas",
        "housing",
    ),
    "U.S. International Trade in Goods": (
        "Foreign trade",
        "Comercio exterior",
        "trade",
    ),
    "FOMC": (
        "Fed interest rate decision",
        "Decisión de la Fed sobre su tasa",
        "rates",
    ),
    "GDP": ("GDP (not on this page)", "PIB (no está en esta página)", "missing"),
}


# %% Reading the answers


def load(folder: Path = ANSWERS) -> dict[str, Part]:
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.json"))
    }


def _answers(part: Part) -> list[Any]:
    return [call["answer"] for call in part["calls"]]


def _values(observations: Iterable[Any], key: str = "value") -> Values:
    return {o["period"]: o[key] for o in observations if o[key] is not None}


def _series(answer: Any, name: str) -> Any:
    keys = ("series_id", "series_name", "indicator")
    for series in answer["series"]:
        if name in [series.get(key) for key in keys]:
            return series
    raise KeyError(name)


def _read(name: str, part: Part) -> dict[str, Values]:
    """Every series of a part that has periods."""
    answers = _answers(part)
    if name == "bls":
        return {
            s: _values(_series(answers[0], s)["observations"])
            for s in sorted(BLS_SERIES)
        }
    if name == "rates":
        target, day, month = answers
        return {
            "target": {target["covers_to"]: target["current_low"]},
            YIELD_DAY: _values(_series(day, YIELD_DAY)["observations"]),
            YIELD_MONTH: _values(_series(month, YIELD_MONTH)["observations"]),
        }
    if name in ("building", "retail"):
        wanted = (PERMITS, STARTS) if name == "building" else (SALES, SALES_CHANGE)
        return {s: _values(_series(answers[0], s)["observations"]) for s in wanted}
    if name == "homes":
        prices, states = answers
        months = prices["places"][0]["observations"]
        return {
            "country": _values(months, "change_year"),
            "states": {states["period"]: states["united_states"]["change_year"]},
        }
    if name == "trade":
        rows = answers[0]["partners"][0]["observations"]
        return {flow: _values(rows, flow) for flow in ("exports", "imports")}
    if name == "treasury":
        budget, debt = answers
        flows = {f: _values(budget["rows"], f) for f in ("receipts", "outlays")}
        return flows | {"debt": _values(debt["rows"], "total")}
    if name == "calendar":
        return {"calendar": {answers[0]["today"]: 0.0}}
    raise KeyError(name)


def newest(name: str, part: Part) -> dict[str, str]:
    """The last period of each series, to see that a new answer does not go back."""
    return {key: max(values) for key, values in _read(name, part).items()}


def month_before(period: str, months: int) -> str:
    count = int(period[:4]) * 12 + int(period[5:7]) - 1 - months
    return f"{count // 12}-{count % 12 + 1:02d}"


def change(values: Values, months: int) -> Values:
    """Percent change over this many months, where both months have a figure."""
    return {
        p: (v / values[past] - 1) * 100
        for p, v in values.items()
        if (past := month_before(p, months)) in values
    }


def last_12(values: Values) -> Values:
    """The sum of each month and the 11 before it, where all have a figure."""
    found = {}
    for period in values:
        year = [values.get(month_before(period, n)) for n in range(12)]
        if None not in year:
            found[period] = math.fsum(v for v in year if v is not None)
    return found


# %% Words


class Words(Language):
    """Numbers, dates and amounts as people write them in each language."""

    def month(self, period: str) -> str:
        year, month = period[:4], MONTHS[self.code][int(period[5:7]) - 1]
        return self.say(f"{month} {year}", f"{month} de {year}")

    def day(self, day: str) -> str:
        month, number = MONTHS[self.code][int(day[5:7]) - 1], int(day[8:10])
        return self.say(
            f"{month} {number}, {day[:4]}", f"{number} de {month} de {day[:4]}"
        )

    def quarter(self, period: str) -> str:
        name = QUARTERS[self.code][int(period[-1]) - 1]
        return self.say(
            f"the {name} quarter of {period[:4]}",
            f"el {name} trimestre de {period[:4]}",
        )

    def percent(self, value: float, decimals: int = 1) -> str:
        return self.number(value, decimals) + "%"

    def signed(self, value: float, decimals: int = 0, unit: str = "") -> str:
        text = self.number(abs(value), decimals) + unit
        shown = round(value, decimals)
        return ("+" if shown > 0 else "\N{MINUS SIGN}" if shown < 0 else "") + text

    def dollars(self, value: float) -> str:
        """In billions or trillions, which are 'mil millones' and 'billones'."""
        if abs(value) >= 1e12:
            text = "$" + self.number(value / 1e12, 2)
            return text + self.say(" trillion", " billones")
        text = "$" + self.number(value / 1e9, 1)
        return text + self.say(" billion", " mil millones")

    def moved(self, value: float, up: str, down: str, decimals: int = 1) -> str:
        """'rose 2.7%', or that it did not change once rounded."""
        if round(value, decimals) == 0:
            return self.say("did not change", "no cambiaron")
        return f"{up if value > 0 else down} {self.percent(abs(value), decimals)}"

    def target(self, low: float, high: float | None) -> str:
        """'4% to 4.25%', without zeros at the end."""
        ends = [low] if high is None else [low, high]
        texts = [
            self.percent(
                end, next(d for d in (0, 1, 2) if d == 2 or end * 10**d % 1 == 0)
            )
            for end in ends
        ]
        return self.say(" to ", " a ").join(texts)


def words(lang: str) -> Words:
    return Words(lang, SPANISH_STATES if lang == "es" else {})


# %% Charts


def _ticks(low: float, high: float) -> list[float]:
    """Four to six round numbers around the data."""
    size = 10 ** math.floor(math.log10((high - low) / 4))
    step = next(m * size for m in (1, 2, 2.5, 5, 10) if (high - low) / (m * size) <= 5)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    return [n * step for n in range(first, last + 1)]


class Line(NamedTuple):
    name: str
    values: Values


def chart(
    title: str,
    lines: Sequence[Line],
    lang: Words,
    show: Callable[[float], str],
    columns: bool = False,
    zero: bool = True,
) -> str:
    """Lines or columns by month, with the figure of a month on pointing at it, and a
    table of all of them."""
    end = max(max(line.values) for line in lines)
    first = max(
        month_before(end, SHOWN - 1), min(month for x in lines for month in x.values)
    )
    months = [
        m for n in range(SHOWN) if (m := month_before(end, SHOWN - 1 - n)) >= first
    ]
    drawn = [x.values[m] for x in lines for m in months if m in x.values]
    ticks = _ticks(
        min([0.0, *drawn] if zero else drawn), max([0.0, *drawn] if zero else drawn)
    )
    low, span = ticks[0], ticks[-1] - ticks[0]

    def height(value: float) -> float:
        return (value - low) / span * 100

    decimals = next(d for d in range(4) if d == 3 or abs(ticks[1] * 10**d % 1) < 1e-6)
    grid = "".join(
        f"<p{' class=zero' if tick == 0 and low < 0 else ''} "
        f'style="bottom:{height(tick):.2f}%">{lang.number(tick, decimals)}</p>'
        for tick in ticks
    )
    wide = 100 / len(months)
    shapes = ""
    if columns:
        for i, month in enumerate(months):
            if (value := lines[0].values.get(month)) is not None:
                bottom, top = sorted((height(0), height(value)))
                kind = " class=down" if value < 0 else ""
                shapes += (
                    f'<b{kind} style="left:{(i + 0.15) * wide:.2f}%;width:{0.7 * wide:.2f}%'
                    f';bottom:{bottom:.2f}%;height:{top - bottom:.2f}%"></b>'
                )
        shapes = f'<div class="marks">{shapes}</div>'
    else:
        for n, line in enumerate(lines):
            # A month without a figure breaks the line.
            runs: list[list[str]] = [[]]
            for i, month in enumerate(months):
                if (value := line.values.get(month)) is None:
                    runs.append([])
                else:
                    x, y = (i + 0.5) * wide * 10, 1000 - height(value) * 10
                    runs[-1].append(f"{x:.1f},{y:.1f}")
            shapes += "".join(
                f'<polyline class="line{n}" points="{" ".join(run)}"/>'
                for run in runs
                if len(run) > 1
            )
        shapes = (
            '<svg viewBox="0 0 1000 1000" preserveAspectRatio="none" '
            f'aria-hidden="true">{shapes}</svg>'
        )

    none = lang.say("no figure", "sin dato")

    def note(month: str) -> str:
        found = [
            (f"{line.name} " if len(lines) > 1 else "")
            + (show(line.values[month]) if month in line.values else none)
            for line in lines
        ]
        return f"{lang.month(month)}: {', '.join(found)}"

    hover = "".join(f'<i data-note="{escape(note(month))}"></i>' for month in months)
    years = "".join(
        f'<span style="left:{(i + 0.5) * wide:.2f}%">{month[:4]}</span>'
        for i, month in enumerate(months)
        if month.endswith("-01")
    )
    key = "".join(
        f'<span class="line{n}">{escape(line.name)}</span>'
        for n, line in enumerate(lines)
        if len(lines) > 1
    )
    # Only holes inside a line: one line may end before the other.
    holes = [
        month
        for month in months
        if any(
            min(x.values) < month < max(x.values) and month not in x.values
            for x in lines
        )
    ]
    gap = ""
    if holes:
        names = ", ".join(lang.month(month) for month in holes)
        gap = (
            '<p class="cite">'
            + lang.say("There is no figure for: ", "No hay cifra para: ")
            + f"{names}.</p>"
        )
    heads = "".join(f"<th>{escape(line.name)}</th>" for line in lines)
    rows = "".join(
        f"<tr><th>{lang.month(month)}</th>"
        + "".join(
            f"<td>{show(x.values[month]) if month in x.values else none}</td>"
            for x in lines
        )
        + "</tr>"
        for month in reversed(months)
    )
    return (
        f'<figure class="chart month-chart"><figcaption>{escape(title)}</figcaption>'
        f'<div class="key">{key}</div><div class="plot">{grid}{shapes}'
        f'<div class="columns hover">{hover}</div></div><div class="x">{years}</div>{gap}'
        f"<details><summary>{lang.say('See the figures', 'Ver las cifras')}</summary>"
        f'<div class="figures"><table><thead><tr><th>{lang.say("Month", "Mes")}</th>'
        f"{heads}</tr></thead><tbody>{rows}</tbody></table></div></details></figure>"
    )


def shade(value: float) -> str:
    """The colour of a state: red where prices fell, blue where they rose."""
    return (
        next(
            name
            for name, top in (("d2", -2), ("d1", 0), ("u1", 2), ("u2", 4), ("u3", 6))
            if value < top
        )
        if value < 6
        else "u4"
    )


def state_map(rows: Mapping[str, Any], lang: Words) -> str:
    cells = []
    for y, line in enumerate(STATE_MAP.split("\n")[1:-1], start=1):
        for x, code in enumerate(line.split(), start=1):
            if code == "..":
                continue
            value = rows[code]["change_year"]
            title = f"{lang.name(rows[code]['name'])}: {lang.signed(value, 1, '%')}"
            cells.append(
                f'<li class="{shade(value)}" style="grid-area:{y}/{x}" title="{title}">'
                f"{code}<b>{lang.number(value, 1)}</b></li>"
            )
    under, over = lang.say("under", "menos de"), lang.say("or more", "o más")
    to = lang.say("to", "a")
    keys = {
        "d2": f"{under} {lang.number(-2)}",
        "d1": f"{lang.number(-2)} {to} 0",
        "u1": f"0 {to} 2",
        "u2": f"2 {to} 4",
        "u3": f"4 {to} 6",
        "u4": f"6 {over}",
    }
    key = "".join(f'<span class="{k}">{text}</span>' for k, text in keys.items())
    return f'<ul class="states">{"".join(cells)}</ul><div class="shades">{key}</div>'


# %% Each part of the page


class Tile(NamedTuple):
    part: str
    section: str
    value: str
    name: str
    period: str
    note: str


class Drawn(NamedTuple):
    finding: str
    notes: list[str]
    chart: str
    tiles: list[Tile]


NONE = "\N{EN DASH}"


def verdict(clear: bool, lang: Words) -> str:
    return lang.say(
        f", so the change is {'' if clear else 'not '}clearly different from zero",
        f", así que el cambio {'' if clear else 'no '}es claramente distinto de cero",
    )


def jobs(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say, read = lang.say, _read("bls", parts["bls"])
    levels, rate, pay = read[JOBS], read[UNEMPLOYMENT], read[PAY]
    added = {
        p: v - levels[before]
        for p, v in levels.items()
        if (before := month_before(p, 1)) in levels
    }
    month, before = max(levels), month_before(max(levels), 1)
    observations = {
        s["series_id"]: {o["period"]: o for o in s["observations"]}
        for s in _answers(parts["bls"])[0]["series"]
    }

    def when(series: str, period: str) -> str:
        first = observations[series][period]["preliminary"]
        return lang.month(period) + (
            say(", preliminary", ", preliminar") if first else ""
        )

    def people(thousands: float) -> str:
        return lang.signed(thousands * 1000)

    total = f"{lang.number(levels[month] / 1000, 1)} " + say("million", "millones")
    unemployed, rate_month = lang.percent(rate[max(rate)]), max(rate)
    if month in added:
        finding = say(
            f"The latest estimate is a change of {people(added[month])} jobs in "
            f"{lang.month(month)}",
            f"La última estimación es un cambio de {people(added[month])} empleos en "
            f"{lang.month(month)}",
        )
    else:
        finding = say(
            f"There were {total} jobs in {lang.month(month)}",
            f"Había {total} de empleos en {lang.month(month)}",
        )
    same = "" if rate_month == month else f" ({lang.month(rate_month)})"
    finding += say(
        f", with an unemployment rate of {unemployed}{same}.",
        f", con una tasa de desempleo de {unemployed}{same}.",
    )
    notes = []
    if (start := month_before(month, 3)) in levels:
        average = round((levels[month] - levels[start]) / 3)
        notes.append(
            say(
                f"Over the last three months the average was {people(average)} a month. "
                f"There are {total} jobs on payrolls in all, without farms.",
                f"En los últimos tres meses el promedio fue de {people(average)} al mes. "
                f"En total hay {total} de empleos en nómina, sin contar el campo.",
            )
        )
    past = [
        f"{lang.percent(rate[period])} {text}"
        for period, text in (
            (month_before(rate_month, 1), say("a month earlier", "un mes antes")),
            (month_before(rate_month, 12), say("a year earlier", "un año antes")),
        )
        if period in rate
    ]
    if past:
        joined = say(" and ", " y ").join(past)
        notes.append(
            say(
                f"The unemployment rate was {joined}.", f"El desempleo era de {joined}."
            )
        )
    paid, prices = change(pay, 12), change(read[CPI_MONTH], 12)
    pay_month = max(pay)
    # Pay and prices are compared in the last month that has both.
    both = max(paid.keys() & prices.keys())
    real = ((1 + paid[both] / 100) / (1 + prices[both] / 100) - 1) * 100
    buys = (
        say("about the same as", "más o menos lo mismo que")
        if round(real, 1) == 0
        else say("more than", "más que")
        if real > 0
        else say("less than", "menos que")
    )
    hourly = "$" + lang.number(pay[pay_month], 2)
    notes.append(
        say(
            f"Average hourly pay in private companies was {hourly} in "
            f"{lang.month(pay_month)}. In the 12 months to {lang.month(both)} it changed "
            f"by {lang.signed(paid[both], 1, '%')} and consumer prices by "
            f"{lang.signed(prices[both], 1, '%')}, so an hour of work bought {buys} a "
            "year earlier.",
            f"El pago promedio por hora en empresas privadas fue de {hourly} en "
            f"{lang.month(pay_month)}. En los 12 meses hasta {lang.month(both)} cambió "
            f"{lang.signed(paid[both], 1, '%')} y los precios al consumidor "
            f"{lang.signed(prices[both], 1, '%')}, así que una hora de trabajo compraba "
            f"{buys} un año antes.",
        )
    )
    year_ago = rate.get(month_before(rate_month, 12))
    return Drawn(
        finding,
        notes,
        chart(
            say(
                "Change in jobs each month, thousands",
                "Cambio mensual del empleo, miles",
            ),
            [
                Line(
                    say("Change in jobs", "Cambio del empleo"),
                    added,
                )
            ],
            lang,
            people,
            columns=True,
        ),
        [
            Tile(
                "bls",
                "jobs",
                people(added[month]) if month in added else NONE,
                say("Jobs, change in a month", "Empleos, cambio en un mes"),
                when(JOBS, month),
                say(
                    f"Month before: {people(added[before])}",
                    f"Mes anterior: {people(added[before])}",
                )
                if before in added
                else "",
            ),
            Tile(
                "bls",
                "jobs",
                unemployed,
                say("Unemployment rate", "Tasa de desempleo"),
                when(UNEMPLOYMENT, rate_month),
                ""
                if year_ago is None
                else say(
                    f"A year earlier: {lang.percent(year_ago)}",
                    f"Un año antes: {lang.percent(year_ago)}",
                ),
            ),
            Tile(
                "bls",
                "jobs",
                lang.signed(paid[pay_month], 1, "%") if pay_month in paid else NONE,
                say("Hourly pay, change in a year", "Pago por hora, cambio en un año"),
                when(PAY, pay_month),
                say(f"{hourly} an hour", f"{hourly} la hora"),
            ),
        ],
    )


def prices(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say, read = lang.say, _read("bls", parts["bls"])
    year, core = change(read[CPI], 12), change(read[CORE], 12)
    month = max(read[CPI])
    known = month if month in year else max(year)
    rose, fell = say("rose", "subieron"), say("fell", "bajaron")
    moved = lang.moved(year[known], rose, fell)
    finding = say(
        f"Consumer prices {moved} in the 12 months to {lang.month(known)}.",
        f"Los precios al consumidor {moved} en los 12 meses hasta {lang.month(known)}.",
    )
    notes = []
    single = change(read[CPI_MONTH], 1)
    if month in single:
        moved = lang.moved(single[month], rose, fell)
        notes.append(
            say(
                f"In {lang.month(month)} alone they {moved}, seasonally adjusted.",
                f"Solo en {lang.month(month)} {moved}, con ajuste estacional.",
            )
        )
    core_month = max(core)
    moved = lang.moved(core[core_month], rose, fell)
    notes.append(
        say(
            f"Without food and energy, prices {moved} in the 12 months to "
            f"{lang.month(core_month)}.",
            f"Sin alimentos ni energía, los precios {moved} en los 12 meses hasta "
            f"{lang.month(core_month)}.",
        )
    )
    return Drawn(
        finding,
        notes,
        chart(
            say(
                "Change in consumer prices over 12 months, %",
                "Cambio de los precios al consumidor en 12 meses, %",
            ),
            [
                Line(say("All prices", "Todos los precios"), year),
                Line(say("Without food and energy", "Sin alimentos ni energía"), core),
            ],
            lang,
            lang.percent,
        ),
        [
            Tile(
                "bls",
                "prices",
                lang.signed(year[month], 1, "%") if month in year else NONE,
                say(
                    "Consumer prices, change in a year",
                    "Precios al consumidor, cambio en un año",
                ),
                lang.month(month),
                say(
                    f"In the month: {lang.signed(single[month], 1, '%')}",
                    f"En el mes: {lang.signed(single[month], 1, '%')}",
                )
                if month in single
                else "",
            )
        ],
    )


def rates(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say = lang.say
    target = _answers(parts["rates"])[0]
    read = _read("rates", parts["rates"])
    daily, monthly = read[YIELD_DAY], read[YIELD_MONTH]
    now = lang.target(target["current_low"], target["current_high"])
    day = max(daily)
    changes = sorted(target["changes"], key=lambda c: c["date"])
    last = changes[-1]
    raised = last["direction"] == "raised"
    step = (last["high"] or last["low"]) - (
        last["previous_high"] or last["previous_low"]
    )
    points = lang.number(abs(step), 2)
    old = lang.target(last["previous_low"], last["previous_high"])

    def target_at(month: str) -> float:
        """The top of the range at the end of a month, or the last day there is."""
        until = [c for c in changes if c["date"][:7] <= month]
        if until:
            return until[-1]["high"] or until[-1]["low"]
        return changes[0]["previous_high"] or changes[0]["previous_low"]

    covered = target["covers_to"][:7]
    fed = {
        m: target_at(m)
        for n in range(SHOWN)
        if (m := month_before(covered, n)) >= min(monthly)
    }
    notes = [
        say(
            f"The Fed last {'raised' if raised else 'lowered'} its target by {points} "
            f"points. Before {lang.day(last['date'])} it was {old}.",
            f"La última vez, la Fed {'subió' if raised else 'bajó'} su objetivo "
            f"{points} puntos. Antes del {lang.day(last['date'])} era de {old}.",
        )
    ]
    # The same day a year earlier, or the last one with a figure before it.
    earlier = [d for d in daily if d <= f"{int(day[:4]) - 1}{day[4:]}"]
    past = ""
    if earlier:
        yielded = lang.percent(daily[max(earlier)], 2)
        past = say(f"A year earlier: {yielded}", f"Un año antes: {yielded}")
        notes.append(
            say(
                f"The 10-year yield was {yielded} on {lang.day(max(earlier))}.",
                f"El rendimiento a 10 años era de {yielded} el {lang.day(max(earlier))}.",
            )
        )
    return Drawn(
        say(
            f"The Fed's target is {now}, and the 10-year Treasury bond yields "
            f"{lang.percent(daily[day], 2)}.",
            f"El objetivo de la Fed es de {now}, y el bono del Tesoro a 10 años rinde "
            f"{lang.percent(daily[day], 2)}.",
        ),
        notes,
        chart(
            say("Interest rates by month, %", "Tasas de interés por mes, %"),
            [
                Line(
                    say("10-year Treasury, average", "Tesoro a 10 años, promedio"),
                    monthly,
                ),
                Line(
                    say(
                        "Fed target, top of the range",
                        "Objetivo de la Fed, tope del rango",
                    ),
                    fed,
                ),
            ],
            lang,
            lambda value: lang.percent(value, 2),
        ),
        [
            Tile(
                "rates",
                "rates",
                now,
                say("Fed target rate", "Tasa objetivo de la Fed"),
                lang.day(target["covers_to"]),
                say(
                    f"Since {lang.day(last['date'])}",
                    f"Desde el {lang.day(last['date'])}",
                ),
            ),
            Tile(
                "rates",
                "rates",
                lang.percent(daily[day], 2),
                say("10-year Treasury yield", "Rendimiento del Tesoro a 10 años"),
                lang.day(day),
                past,
            ),
        ],
    )


def housing(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say = lang.say
    homes = _read("homes", parts["homes"])["country"]
    read = _read("building", parts["building"])
    permits, starts = read[PERMITS], read[STARTS]
    month, start_month, priced = max(permits), max(starts), max(homes)
    yearly, started = change(permits, 12), change(starts, 12)

    def units(thousands: float) -> str:
        return lang.number(thousands * 1000)

    def against(changes: Values, period: str) -> str:
        if period not in changes:
            return ""
        value = lang.signed(changes[period], 1, "%")
        return say(
            f" ({value} from a year earlier)", f" ({value} frente a un año antes)"
        )

    # The error of the starts is a percent of the estimate. Census gives none for their
    # change over a year, so it comes from those of both months.
    series = _series(_answers(parts["building"])[0], STARTS)
    errors = _values(series["observations"], "sampling_error")
    year_ago = month_before(start_month, 12)
    test = ""
    if (
        (series["sampling_error_is"] or "").startswith("Relative Standard Error")
        and start_month in errors
        and start_month in started
        and year_ago in errors
    ):
        # Errors are rounded to a whole percent, so a close call counts as not clear.
        margin = Z90 * math.hypot(
            *(starts[m] * (errors[m] + 0.5) / 100 for m in (start_month, year_ago))
        )
        clear = abs(starts[start_month] - starts[year_ago]) > margin
        shown = lang.number(errors[start_month])
        test = (
            say(
                f" The standard error of that estimate is {shown}%",
                f" El error estándar de esa estimación es de {shown}%",
            )
            + f"{verdict(clear, lang)}."
        )

    moved = lang.moved(homes[priced], say("rose", "subieron"), say("fell", "bajaron"))
    before = month_before(priced, 1)
    return Drawn(
        say(
            f"House prices {moved} in the 12 months to {lang.month(priced)}.",
            f"Los precios de las casas {moved} en los 12 meses hasta "
            f"{lang.month(priced)}.",
        ),
        [
            say(
                f"In {lang.month(month)}, permits to build were issued at a rate of "
                f"{units(permits[month])} homes a year{against(yearly, month)}.",
                f"En {lang.month(month)} se dieron permisos de construcción a un ritmo "
                f"de {units(permits[month])} viviendas al año{against(yearly, month)}.",
            ),
            say(
                f"Builders started homes at a rate of {units(starts[start_month])} a "
                f"year in {lang.month(start_month)}{against(started, start_month)}."
                f"{test}",
                f"Se empezaron a construir viviendas a un ritmo de "
                f"{units(starts[start_month])} al año en {lang.month(start_month)}"
                f"{against(started, start_month)}.{test}",
            ),
        ],
        chart(
            say(
                "New homes, thousands, annual rate",
                "Viviendas nuevas, miles, ritmo anual",
            ),
            [
                Line(say("Permits", "Permisos"), permits),
                Line(say("Started", "Iniciadas"), starts),
            ],
            lang,
            units,
            zero=False,
        ),
        [
            Tile(
                "homes",
                "housing",
                lang.signed(homes[priced], 1, "%"),
                say(
                    "House prices, change in a year",
                    "Precios de las casas, cambio en un año",
                ),
                lang.month(priced),
                say(
                    f"Month before: {lang.signed(homes[before], 1, '%')}",
                    f"Mes anterior: {lang.signed(homes[before], 1, '%')}",
                )
                if before in homes
                else "",
            ),
            Tile(
                "building",
                "housing",
                units(permits[month]),
                say(
                    "Homes a year with a building permit",
                    "Viviendas al año con permiso",
                ),
                lang.month(month),
                say(
                    f"In a year: {lang.signed(yearly[month], 1, '%')}",
                    f"En un año: {lang.signed(yearly[month], 1, '%')}",
                )
                if month in yearly
                else "",
            ),
        ],
    )


def retail(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say = lang.say
    answer = _answers(parts["retail"])[0]
    read = _read("retail", parts["retail"])
    sales, monthly = read[SALES], read[SALES_CHANGE]
    month = max(sales)
    sold = lang.dollars(sales[month] * 1e6)
    yearly = change(sales, 12)
    notes, in_month = [], ""
    if month in monthly:
        value = monthly[month]
        in_month = lang.signed(value, 1, "%")
        series = _series(answer, SALES_CHANGE)
        error = next(
            o["sampling_error"] for o in series["observations"] if o["period"] == month
        )
        test = ""
        if error is not None and (series["sampling_error_is"] or "").startswith("SE "):
            shown = lang.number(error, 1)
            test = say(
                f" Its standard error is {shown} points",
                f" Su error estándar es de {shown} puntos",
            )
            # Both numbers are rounded, so a close call counts as not clear.
            clear = abs(value) - 0.05 > Z90 * (error + 0.05)
            test += f"{verdict(clear, lang)}." if value else "."
        notes.append(
            say(
                f"The change from the month before was {in_month}.{test}",
                f"El cambio frente al mes anterior fue de {in_month}.{test}",
            )
        )
    if month in yearly:
        value = lang.signed(yearly[month], 1, "%")
        notes.append(
            say(
                f"The change from a year earlier was {value}.",
                f"El cambio frente a un año antes fue de {value}.",
            )
        )
    return Drawn(
        say(
            f"Stores and restaurants sold {sold} in {lang.month(month)}.",
            f"Las tiendas y los restaurantes vendieron {sold} en {lang.month(month)}.",
        ),
        notes,
        chart(
            say(
                "Retail and restaurant sales by month, billions of dollars",
                "Ventas de tiendas y restaurantes por mes, miles de millones de dólares",
            ),
            [Line(say("Sales", "Ventas"), {p: v / 1000 for p, v in sales.items()})],
            lang,
            lambda value: lang.dollars(value * 1e9),
            columns=True,
        ),
        [
            Tile(
                "retail",
                "retail",
                sold,
                say("Retail and restaurant sales", "Ventas de tiendas y restaurantes"),
                lang.month(month) + say(", advance estimate", ", dato adelantado"),
                say(f"In a month: {in_month}", f"En un mes: {in_month}")
                if in_month
                else "",
            )
        ],
    )


def trade(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say, read = lang.say, _read("trade", parts["trade"])
    sold, bought = last_12(read["exports"]), last_12(read["imports"])
    month = max(sold.keys() & bought.keys())
    before = month_before(month, 12)
    gap = (bought[month] - sold[month]) * 1e6
    amount, when = lang.dollars(abs(gap)), lang.month(month)

    def flow(values: Values) -> str:
        text = lang.dollars(values[month] * 1e6)
        if before not in values:
            return text
        value = lang.signed((values[month] / values[before] - 1) * 100, 1, "%")
        return f"{text} ({value})"

    than = (
        say(
            " In brackets, the change from the 12 months before.",
            " Entre paréntesis, el cambio frente a los 12 meses anteriores.",
        )
        if before in sold and before in bought
        else ""
    )
    note = ""
    if than:
        old = (bought[before] - sold[before]) * 1e6
        kind = say("deficit", "déficit") if old >= 0 else say("surplus", "superávit")
        note = say(
            f"The 12 months before: {kind} of {lang.dollars(abs(old))}",
            f"Los 12 meses anteriores: {kind} de {lang.dollars(abs(old))}",
        )
    return Drawn(
        say(
            f"In the 12 months to {when}, the US bought {amount} more in goods from "
            "other countries than it sold to them.",
            f"En los 12 meses hasta {when}, EE. UU. compró a otros países {amount} más "
            "en bienes de lo que les vendió.",
        )
        if gap >= 0
        else say(
            f"In the 12 months to {when}, the US sold {amount} more in goods to other "
            "countries than it bought from them.",
            f"En los 12 meses hasta {when}, EE. UU. vendió a otros países {amount} más "
            "en bienes de lo que les compró.",
        ),
        [
            say(
                f"It imported {flow(bought)} and exported {flow(sold)}.{than}",
                f"Importó {flow(bought)} y exportó {flow(sold)}.{than}",
            )
        ],
        chart(
            say(
                "Goods trade, total of the last 12 months, billions of dollars",
                "Comercio de bienes, total de los últimos 12 meses, miles de millones de dólares",
            ),
            [
                Line(
                    say("Exports", "Exportaciones"),
                    {p: v / 1000 for p, v in sold.items()},
                ),
                Line(
                    say("Imports", "Importaciones"),
                    {p: v / 1000 for p, v in bought.items()},
                ),
            ],
            lang,
            lambda value: lang.dollars(value * 1e9),
        ),
        [
            Tile(
                "trade",
                "trade",
                amount,
                say("Trade deficit in goods", "Déficit comercial de bienes")
                if gap >= 0
                else say("Trade surplus in goods", "Superávit comercial de bienes"),
                say(f"12 months to {when}", f"12 meses hasta {when}"),
                note,
            )
        ],
    )


def budget(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say, read = lang.say, _read("treasury", parts["treasury"])
    collected, spent = last_12(read["receipts"]), last_12(read["outlays"])
    month = max(collected.keys() & spent.keys())
    before = month_before(month, 12)
    gaps = {p: spent[p] - collected[p] for p in spent.keys() & collected.keys()}
    gap, when = gaps[month], lang.month(month)
    more, less = say("more", "más"), say("less", "menos")
    note = ""
    if before in gaps:
        kind = (
            say("deficit", "déficit")
            if gaps[before] >= 0
            else say("surplus", "superávit")
        )
        amount = lang.dollars(abs(gaps[before]))
        note = say(
            f"The 12 months before: {kind} of {amount}",
            f"Los 12 meses anteriores: {kind} de {amount}",
        )
    notes = [
        say(
            f"It collected {lang.dollars(collected[month])} and spent "
            f"{lang.dollars(spent[month])}.",
            f"Recaudó {lang.dollars(collected[month])} y gastó "
            f"{lang.dollars(spent[month])}.",
        )
    ]
    if note:
        notes[0] += f" {note}."
    debt = read["debt"]
    day = max(debt)
    owed = lang.dollars(debt[day])
    earlier = [d for d in debt if d <= f"{int(day[:4]) - 1}{day[4:]}"]
    grown = ""
    sentence = say(
        f"The federal debt was {owed} on {lang.day(day)}",
        f"La deuda federal era de {owed} el {lang.day(day)}",
    )
    if earlier:
        rise = debt[day] - debt[max(earlier)]
        amount = lang.dollars(abs(rise))
        grown = (
            say("In a year: ", "En un año: ")
            + ("+" if rise > 0 else "\N{MINUS SIGN}")
            + amount
        )
        sentence += ", " + say(
            f"{amount} {more if rise > 0 else less} than on {lang.day(max(earlier))}",
            f"{amount} {more if rise > 0 else less} que el {lang.day(max(earlier))}",
        )
    notes.append(sentence + ".")
    return Drawn(
        say(
            f"The federal government spent {lang.dollars(abs(gap))} "
            f"{more if gap >= 0 else less} than it collected in the 12 months to {when}.",
            f"El gobierno federal gastó {lang.dollars(abs(gap))} "
            f"{more if gap >= 0 else less} de lo que recaudó en los 12 meses hasta {when}.",
        ),
        notes,
        chart(
            say(
                "Federal deficit, total of the last 12 months, billions of dollars",
                "Déficit federal, total de los últimos 12 meses, miles de millones de dólares",
            ),
            [Line(say("Deficit", "Déficit"), {p: v / 1e9 for p, v in gaps.items()})],
            lang,
            lambda value: lang.dollars(value * 1e9),
            columns=True,
        ),
        [
            Tile(
                "treasury",
                "budget",
                lang.dollars(abs(gap)),
                say("Federal deficit", "Déficit federal")
                if gap >= 0
                else say("Federal surplus", "Superávit federal"),
                say(f"12 months to {when}", f"12 meses hasta {when}"),
                note,
            ),
            Tile(
                "treasury",
                "budget",
                owed,
                say("Federal debt", "Deuda federal"),
                lang.day(day),
                grown,
            ),
        ],
    )


def states(parts: Mapping[str, Part], lang: Words) -> Drawn:
    say = lang.say
    answer = _answers(parts["homes"])[1]
    rows = {row["place_id"]: row for row in answer["rows"]}
    country = answer["united_states"]["change_year"]
    # Washington, D.C. is on the map and in the table, but is not one of the 50 states.
    ranked = sorted(
        (r for code, r in rows.items() if code != "DC"), key=lambda r: -r["change_year"]
    )
    if len(ranked) != 50:
        raise ValueError(f"{len(ranked)} states")
    rose = sum(r["change_year"] > 0 for r in ranked)
    fell = sum(r["change_year"] < 0 for r in ranked)
    flat = 50 - rose - fell
    most, least = ranked[0], ranked[-1]
    period = lang.quarter(answer["period"])
    still = (
        say(f" and did not change in {flat}", f" y no cambiaron en {flat}")
        if flat
        else ""
    )
    joint = say(",", ",") if flat else say(" and", " y")
    finding = say(
        f"House prices rose in {rose} states{joint} fell in {fell}{still} in "
        f"the year to {period}.",
        f"Los precios de las casas subieron en {rose} estados{joint} bajaron en "
        f"{fell}{still} en el año hasta {period}.",
    )
    top = (
        say("largest rise", "La mayor subida")
        if most["change_year"] > 0
        else say("smallest fall", "La menor caída")
    )
    bottom = (
        say("largest fall", "la mayor caída")
        if least["change_year"] < 0
        else say("smallest rise", "la menor subida")
    )
    # Not to be read as the capital, which is on the map too.
    state = {"Washington": say("Washington State", "el estado de Washington")}
    first, last = (state.get(r["name"], lang.name(r["name"])) for r in (most, least))
    above = sum(r["change_year"] > country for r in ranked)
    table = "".join(
        f"<tr><th>{lang.name(row['name'])}</th>"
        f"<td>{lang.signed(row['change_year'], 1, '%')}</td>"
        f"<td>{NONE if row['change_five_years'] is None else lang.signed(row['change_five_years'], 1, '%')}</td></tr>"
        for row in sorted(rows.values(), key=lambda r: -r["change_year"])
    )
    heads = "".join(
        f"<th>{text}</th>"
        for text in (
            say("State", "Estado"),
            say("In a year", "En un año"),
            say("In five years", "En cinco años"),
        )
    )
    return Drawn(
        finding,
        [
            say(
                f"The {top} was in {first} "
                f"({lang.signed(most['change_year'], 1, '%')}) and the {bottom} in "
                f"{last} "
                f"({lang.signed(least['change_year'], 1, '%')}).",
                f"{top} fue en {first} "
                f"({lang.signed(most['change_year'], 1, '%')}) y {bottom}, en "
                f"{last} "
                f"({lang.signed(least['change_year'], 1, '%')}).",
            ),
            say(
                f"The country as a whole: {lang.signed(country, 1, '%')}. "
                f"{above} states are above it.",
                f"El país en conjunto: {lang.signed(country, 1, '%')}. "
                f"{above} estados están por encima.",
            ),
        ],
        f'<figure class="chart"><figcaption>{say("Change in house prices in a year, %", "Cambio de los precios de las casas en un año, %")}</figcaption>'
        f"{state_map(rows, lang)}"
        f"<details><summary>{say('See the figures', 'Ver las cifras')}</summary>"
        f'<div class="figures"><table><thead><tr>{heads}</tr></thead><tbody>{table}'
        "</tbody></table></div></details></figure>",
        [],
    )


def upcoming(parts: Mapping[str, Part], lang: Words, today: date) -> str:
    """The next release of each figure on the page, leaving out those already out."""
    found: dict[str, Any] = {}
    for release in _answers(parts["calendar"])[0]["releases"]:
        start = next((s for s in RELEASES if release["title"].startswith(s)), None)
        if start and release["date"] >= today.isoformat():
            found.setdefault(start, release)
    rows = []
    for start, release in sorted(found.items(), key=lambda item: item[1]["date"]):
        english, spanish, section = RELEASES[start]
        at = f", {release['time']}" if release["time"] else ""
        rows.append(
            f'<li><span>{lang.day(release["date"])}{at}</span> <a href="#{section}">'
            f"{lang.say(english, spanish)}</a></li>"
        )
    if not rows:
        return (
            "<p>"
            + lang.say(
                "The calendar saved here has no later dates.",
                "El calendario guardado aquí no tiene fechas posteriores.",
            )
            + "</p>"
        )
    return f'<ul class="next">{"".join(rows)}</ul>'


SECTIONS: dict[str, tuple[tuple[str, ...], Callable[..., Drawn]]] = {
    "jobs": (("bls",), jobs),
    "prices": (("bls",), prices),
    "rates": (("rates",), rates),
    "housing": (("homes", "building"), housing),
    "retail": (("retail",), retail),
    "trade": (("trade",), trade),
    "budget": (("treasury",), budget),
    "states": (("homes",), states),
}
ORDER = ("jobs", "prices", "rates", "housing", "retail", "trade", "budget")


# %% The page


def captured(part: Part) -> str:
    """The day of the answer, in Washington."""
    return (
        datetime.fromisoformat(part["captured"]).astimezone(EASTERN).date().isoformat()
    )


def _citations(answer: Any) -> list[str]:
    holders = (
        answer.get("series")
        or answer.get("partners")
        or answer.get("places")
        or [answer]
    )
    return [holder["citation"] for holder in holders]


def sources(parts: Mapping[str, Part], names: Sequence[str], lang: Words) -> str:
    """The citation, the warnings and the exact call of each answer."""
    say = lang.say
    lines = []
    for name in names:
        day = lang.day(captured(parts[name]))
        for call in parts[name]["calls"]:
            answer = call["answer"]
            told = [
                *_citations(answer),
                *answer.get("warnings", []),
                answer.get("note"),
            ]
            told.append(answer["provenance"].get("notice"))
            text = "".join(f"<p>{escape(line)}</p>" for line in told if line)
            request = json.dumps(call["arguments"], indent=2, ensure_ascii=False)
            lines.append(
                f"<h3>{say(f'Answer of {day}', f'Respuesta del {day}')}</h3>"
                f'<div class="cite" lang="en">{text}</div>'
                f"<pre data-copy><code>{escape(call['tool'] + chr(10) + request, quote=False)}"
                "</code></pre>"
            )
    summary = say("Sources and exact calls", "Fuentes y consultas exactas")
    return (
        f'<details class="calls"><summary>{summary}</summary><div>{"".join(lines)}</div>'
        "</details>"
    )


def page(parts: Mapping[str, Part], lang: str, today: date) -> dict[str, str]:
    """What fills the blanks of site/pages/barometer.html."""
    say = words(lang)
    days = {name: captured(part) for name, part in parts.items()}
    latest = max(days.values())

    def late(names: Sequence[str]) -> str:
        """Said where a part is older than the rest of the page."""
        old = sorted({days[name] for name in names if days[name] < latest})
        if not old:
            return ""
        when = say.day(old[0])
        return say.say(
            f"Not refreshed since {when}.", f"Sin actualizar desde el {when}."
        )

    found = {name: draw(parts, say) for name, (_, draw) in SECTIONS.items()}
    values = {}
    for name, (used, _) in SECTIONS.items():
        warning = f'<p class="late">{text}</p>' if (text := late(used)) else ""
        drawn = found[name]
        values[f"b_{name}"] = f'<p class="finding">{escape(drawn.finding)}</p>{warning}'
        values[f"b_{name}_chart"] = drawn.chart
        values[f"b_{name}_notes"] = "".join(f"<p>{escape(n)}</p>" for n in drawn.notes)
        values[f"b_{name}_sources"] = sources(parts, used, say)
    tiles = [tile for name in ORDER for tile in found[name].tiles]
    values["b_tiles"] = "".join(
        f'<li><a href="#{tile.section}"><b>{escape(tile.value)}</b>'
        f"<strong>{escape(tile.name)}</strong><span>{escape(tile.period)}</span>"
        + "".join(
            f"<span>{escape(t)}</span>" for t in (tile.note, late([tile.part])) if t
        )
        + "</a></li>"
        for tile in tiles
    )
    values["b_date"] = say.day(latest)
    values["b_next"] = upcoming(parts, say, today)
    if text := late(["calendar"]):
        values["b_next"] += f'<p class="late">{text}</p>'
    values["b_next_sources"] = sources(parts, ["calendar"], say)
    values["b_calls"] = str(sum(len(part["calls"]) for part in parts.values()))
    return values


def values(lang: str) -> dict[str, str]:
    return page(load(), lang, datetime.now(EASTERN).date())
