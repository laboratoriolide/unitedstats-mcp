"""Charts of real answers, cut short in chart_answers.json."""

import asyncio
import copy
import json
from pathlib import Path

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.tools.base import Tool, ToolResult

from unitedstats.chart.points import read, title_of, when
from unitedstats.chart.shapes import NOT_DRAWN, SHAPES
from unitedstats.chart.tools import make_chart
from unitedstats.core.messages import ClearErrorsMiddleware
from unitedstats.core.search import ToolSearch
from unitedstats.planner.tools import plan_query
from unitedstats.reproduce.tools import BUILDERS
from unitedstats.server import mcp

FILE = Path(__file__).with_name("chart_answers.json")
ANSWERS = json.loads(FILE.read_text(encoding="utf-8"))
PROVENANCE = ANSWERS["budget"]["answer"]["provenance"]


class Stub(Tool):
    """A data tool that gives a saved answer."""

    answer: dict

    async def run(self, arguments):
        return ToolResult(content="x", structured_content=self.answer)


def chart(tool, answer, arguments=None, **options):
    server = FastMCP("test")
    parameters = {"type": "object", "properties": {"start": {}, "top": {}}}
    server.add_tool(Stub(name=tool, parameters=parameters, answer=answer))
    server.add_tool(make_chart)
    server.add_middleware(ClearErrorsMiddleware([tool, "make_chart"]))
    server.add_transform(ToolSearch())
    given = {"tool_name": tool, "arguments": arguments or {}, **options}

    async def run():
        async with Client(server) as session:
            result = await session.call_tool(
                "call_tool", {"name": "make_chart", "arguments": given}
            )
            return result.structured_content

    return asyncio.run(run())


def saved(name, change=None, **options):
    case = copy.deepcopy(ANSWERS[name])
    if change:
        change(case["answer"])
    return chart(case["tool"], case["answer"], case["arguments"], **options)


def refusal(name, change=None, **options):
    with pytest.raises(ToolError) as error:
        saved(name, change, **options)
    return str(error.value)


def body(result):
    return result["spec"]["vconcat"][0]


def values(result):
    return body(result)["data"]["values"]


def caption(result):
    return " ".join(result["spec"]["vconcat"][1]["mark"]["text"])


def series(points, units="Percent", title="Rate", **more):
    observations = [{"period": p, "value": v} | more for p, v in points]
    return {"title": title, "units": units, "observations": observations}


def lines(*many):
    return {"series": list(many), "provenance": PROVENANCE, "citation": "C."}


def test_a_line_says_what_when_and_from_where():
    result = saved("budget")
    title = result["spec"]["title"]
    assert result["chart"] == "line" and result["figure"] == "deficit"
    assert title["text"] == ["Federal deficit (a negative number is a surplus)"]
    assert title["subtitle"] == ["Fiscal year 2024 to fiscal year 2027"]
    y = body(result)["layer"][0]["encoding"]["y"]
    assert y["axis"]["title"] == ["U.S. dollars"] and y["scale"]["zero"]
    assert body(result)["encoding"]["x"]["axis"]["title"] == "Fiscal year"
    assert "Source: U.S. Department of the Treasury" in caption(result)
    assert result["spec"]["usermeta"]["tool"] == "treasury_get_budget"
    assert result["other_figures"] == ["receipts", "outlays"]


def test_a_year_that_is_not_over_is_marked_and_not_joined():
    result = saved("budget")
    *_, gap, last = values(result)
    assert last["period"] == "FY2027" and last["status"] == "incomplete period"
    assert gap["value"] is None
    assert "Hollow points: incomplete period." in result["notes"]


def test_the_first_count_of_medicaid_is_not_joined():
    result = saved("medicaid")
    assert values(result)[-1]["status"].startswith("preliminary")
    assert values(result)[-2]["value"] is None
    # Every month of this figure is a first count, so they compare.
    first = saved("medicaid", figure="preliminary_total")
    assert not any("status" in row or row["value"] is None for row in values(first))


def test_a_missing_value_breaks_the_line_and_is_never_zero():
    points = [("2026-01", 3.0), ("2026-02", None), ("2026-04", 4.0), ("2026-05", 4.1)]
    points += [("2026-06", 4.0), ("2026-07", 4.2), ("2026-08", 4.2)]
    result = chart("bls_get_series", lines(series(points)))
    rows = values(result)
    assert [row["value"] for row in rows[:4]] == [3.0, None, None, 4.0]
    assert "period" not in rows[2]  # March is not in the answer at all
    assert any("The line stops" in note for note in result["notes"])


def test_an_axis_without_zero_says_so():
    points = [(f"2026-{month:02d}", 100.0 + month) for month in range(1, 9)]
    result = chart("bls_get_series", lines(series(points)))
    scale = body(result)["layer"][0]["encoding"]["y"]["scale"]
    assert not scale["zero"]
    assert "The vertical axis does not start at zero." in caption(result)


def test_standard_errors_become_intervals():
    result = saved("naep")
    assert result["spec"]["title"]["text"] == [
        "NAEP mathematics, grade 8: average score"
    ]
    row = values(result)[-1]
    # 274, with a standard error of 0.34.
    texas, us = (
        [r for r in values(result) if r["series"] == name and r["value"]]
        for name in ("Texas", "United States")
    )
    assert us[-1]["value"] == 274
    assert us[-1]["low"] == pytest.approx(274 - 1.96 * 0.34)
    assert len(texas) and row["low"] < row["value"] < row["high"]
    assert "computed as 1.96 standard errors" in caption(result)
    colors = body(result)["layer"][0]["encoding"]["color"]["scale"]
    assert colors["range"] == ["#0072B2", "#D55E00"]


@pytest.mark.parametrize(
    "name, error, low",
    [
        ("CV of Sales - Monthly", 1.0, 200 - 1.96 * 2),
        ("Relative Standard Error for Total Units", 1.0, 200 - 1.96 * 2),
        ("Confidence Interval for Homeownership Rate", 0.5, 199.5),
        ("Something new", 0.5, None),
    ],
)
def test_each_census_indicator_names_its_error(name, error, low):
    points = [("2026-01", 200.0), ("2026-02", 200.0), ("2026-03", 200.0)]
    one = series(points, sampling_error=error) | {"sampling_error_is": name}
    result = chart("census_get_indicators", lines(one))
    assert values(result)[0].get("low") == (low and pytest.approx(low))


def test_bars_are_ranked_from_zero_with_their_margins():
    result = saved("acs_states")
    rows = values(result)
    assert result["chart"] == "ranked bars"
    assert [r["value"] for r in rows] == sorted(
        (r["value"] for r in rows), reverse=True
    )
    assert all(row["low"] < row["value"] < row["high"] for row in rows)
    assert body(result)["layer"][0]["encoding"]["x"]["scale"]["zero"]
    assert body(result)["layer"][0]["encoding"]["x"]["axis"]["title"] == ["Dollars"]
    assert "90% margin of error" in caption(result)


def test_acs_years_are_not_called_dollars_of_the_newest_year():
    def two_years(answer):
        answer["observations"] = [
            answer["observations"][0] | {"period": year} for year in ("2024", "2025")
        ]

    result = saved("acs_states", two_years)
    assert result["spec"]["title"]["text"] == [
        "Median household income in the past 12 months"
    ]
    y = body(result)["layer"][0]["encoding"]["y"]
    assert "not adjusted for inflation" in " ".join(y["axis"]["title"])


def test_a_series_without_a_margin_is_named():
    points = [("2026-01", 200.0), ("2026-02", 210.0), ("2026-03", 220.0)]
    name = {"sampling_error_is": "CV of Sales - Monthly"}
    one = series(points, title="Homes, started", sampling_error=1.0) | name
    other = series(points, title="Homes, permitted", sampling_error=None)
    result = chart("census_get_indicators", lines(one, other | name))
    assert "No margin of error for: permitted." in result["notes"]


def test_a_place_with_no_figure_stays_in_the_ranking():
    def hide(answer):
        answer["observations"][1]["estimate"] = None

    result = saved("acs_states", hide)
    last = values(result)[-1]
    assert last["value"] is None and last["label"] == "no figure"
    assert "low" not in last


def test_bars_take_the_newest_period():
    result = saved("homes", chart="bar", figure="denial_rate")
    assert {row["period"] for row in values(result)} == {"2025"}
    assert "Shows 2025, of 2 periods in the answer." in result["notes"]


def test_a_measure_named_in_the_arguments_is_drawn():
    result = saved("homes")
    assert result["figure"] == "originated"
    case = copy.deepcopy(ANSWERS["homes"])
    arguments = case["arguments"] | {"measure": "denial_rate"}
    result = chart(case["tool"], case["answer"], arguments)
    assert result["figure"] == "denial_rate"


def test_many_series_get_a_panel_each_on_one_scale():
    many = [
        series([(f"{y}", y / 100 + n) for y in range(2015, 2026)], title=f"Rate, P{n}")
        for n in range(6)
    ]
    result = chart("bls_get_series", lines(*many))
    assert result["chart"] == "one panel for each series"
    assert body(result)["facet"]["sort"] == [f"P{n}" for n in range(6)]
    assert "resolve" not in body(result) or "scale" not in body(result)["resolve"]
    assert result["spec"]["title"]["text"] == ["Rate"]


def test_drought_and_removals_name_their_levels():
    result = saved("drought")
    assert result["figure"] == "d1_or_worse"
    assert result["spec"]["title"]["text"] == ["Moderate drought or worse (D1)"]
    # The citation holds the notice, which is not written twice.
    assert caption(result).count("jointly produced") == 1
    result = saved("removals", figure="enforcement_returns")
    assert result["spec"]["title"]["text"][0].endswith("enforcement returns")


def test_refuses_what_no_chart_fits():
    assert "one figure, which needs no chart" in refusal("small_areas")
    assert "has no figure 'x'. It has: estimate" in refusal("acs_states", figure="x")
    assert "at least two periods" in refusal("acs_states", chart="line")
    assert "answer has one" in refusal("budget", chart="bar")

    def empty(answer):
        for row in answer["rows"]:
            row["deficit"] = None

    text = refusal("budget", empty)
    assert "publishes no deficit" in text and "receipts, outlays" in text

    def twice(answer):
        answer["rows"] += answer["rows"]

    assert "has 2 figures for" in refusal("budget", twice)


def test_refuses_two_units_on_one_scale():
    years = [("2024", 1.0), ("2025", 2.0)]
    answer = lines(series(years), series(years, units="Dollars", title="Wage"))
    with pytest.raises(ToolError, match="different units: Dollars; Percent"):
        chart("bls_get_series", answer)


def test_says_what_to_narrow():
    days = [f"{y}-{m:02d}-{d:02d}" for y in range(2020, 2024) for m in range(1, 13)
            for d in range(1, 29)]  # fmt: skip
    with pytest.raises(ToolError, match=r"1,344 figures.*with start, top"):
        chart("frb_get_series", lines(series([(day, 1.0) for day in days])))
    many = [series([("2025", n)], title=f"Rate, P{n}") for n in range(61)]
    with pytest.raises(ToolError, match="61 places or groups"):
        chart("bls_get_series", lines(*many))


def test_refuses_tools_that_give_no_series():
    for tool in ("bls_search_series", "nothing"):
        with pytest.raises(ToolError, match="No chart is made of"):
            chart("bls_get_series", {}, tool_name=tool)
    for tool, reason in NOT_DRAWN.items():
        with pytest.raises(ToolError) as error:
            chart("bls_get_series", {}, tool_name=tool)
        assert reason in str(error.value)


@pytest.mark.parametrize(
    "tool", ["make_chart", "Make-Chart", "export_excel", "call_tool", "reproduce_code"]
)
def test_never_runs_itself_or_another_tool_that_runs_tools(tool):
    nested = {"tool_name": "bls_get_series", "arguments": {}}
    with pytest.raises(ToolError, match="No chart is made of"):
        chart("bls_get_series", lines(), nested, tool_name=tool)


@pytest.mark.parametrize(
    "titles, title, names",
    [
        (["Rate, Texas", "Rate, Ohio"], "Rate", ["Texas", "Ohio"]),
        (["A", "B"], "A; B", ["A", "B"]),
        (["A", "A"], "A", ["", ""]),
    ],
)
def test_titles_split_into_what_is_shared(titles, title, names):
    assert title_of(titles) == (title, names)


@pytest.mark.parametrize(
    "period, day, kind",
    [
        ("2026-11", "2026-11-01", "M"),
        ("2026-Q3", "2026-07-01", "Q"),
        ("FY2027", "2027-01-01", "F"),
        ("2026-12-22", "2026-12-22", "D"),
    ],
)
def test_periods_on_the_axis(period, day, kind):
    found = when(period)
    assert (found.first_day.isoformat(), found.kind) == (day, kind)


def _properties(schema, part):
    """The fields of a part of an output schema, whichever way it is written."""
    if "$ref" in part:
        part = schema["$defs"][part["$ref"].rsplit("/", 1)[-1]]
    for option in part.get("anyOf", []):
        if option.get("type") != "null":
            return _properties(schema, option)
    if part.get("type") == "array":
        return _properties(schema, part["items"])
    return part.get("properties", {})


@pytest.mark.parametrize("name", SHAPES)
def test_every_shape_matches_its_tool(name):
    tool = asyncio.run(mcp.get_tool(name))
    schema = tool.output_schema
    found = dict(_properties(schema, schema))
    part = schema
    shape = SHAPES[name]
    for step in shape.rows.split("."):
        part = _properties(schema, part)[step]
        found |= _properties(schema, part)
    made = {"kind", "amount"} if shape.melt else {"line"} if "acs" in name else set()
    asked = {*shape.names, shape.period, shape.split, shape.melt, shape.of} - {
        "",
        *made,
    }
    if isinstance(shape.figures, dict):
        for figure in shape.figures.values():
            fields = (figure.field, figure.low, figure.high, figure.margin)
            asked |= {field.split(".")[0] for field in fields if field} - made
    # Rankings and tables with one period may not have a column for it.
    missing = asked - found.keys()
    assert not missing


def test_every_data_tool_is_drawn_or_has_a_reason():
    assert not BUILDERS.keys() - SHAPES.keys() - NOT_DRAWN.keys()
    assert not SHAPES.keys() & NOT_DRAWN.keys()


@pytest.mark.parametrize("name", ANSWERS)
def test_saved_answers_are_read(name):
    case = ANSWERS[name]
    drawing = read(case["answer"], SHAPES[case["tool"]], None, case["arguments"])
    assert drawing.title and drawing.units and drawing.points
    assert "{" not in drawing.title + drawing.units


def test_a_plan_points_to_the_tool_only_when_asked_for_a_chart():
    asked = (
        "Make a chart of unemployment in Texas",
        "Un gráfico del desempleo en Texas",
    )
    for question in asked:
        assert "make_chart" in " ".join(plan_query(question).guidance)
    notes = plan_query("What is the unemployment rate in Texas?").guidance
    assert "make_chart" not in " ".join(notes)
