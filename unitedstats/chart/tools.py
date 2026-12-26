import json
from typing import Any, Literal

from fastmcp import Context
from fastmcp.tools import tool

from unitedstats.chart import vega
from unitedstats.chart.points import Drawing, read
from unitedstats.chart.schemas import ChartResult, Kind
from unitedstats.chart.shapes import NOT_DRAWN, SHAPES
from unitedstats.core.errors import InvalidInput
from unitedstats.core.messages import find_name
from unitedstats.export.workbook import citations

# Below the limit on answers, which cannot say what to narrow.
MAX_KB = 80
NARROW = "Ask for fewer places, groups or periods{with_}."
# Arguments that make an answer smaller, in the tools that have them.
NARROWING = (
    "start", "start_year", "start_date", "start_fiscal_year", "years", "frequency",
    "rank_by", "top", "limit", "places", "states", "geographies", "partners",
    "countries", "nationalities", "citizenships",
)  # fmt: skip


def _how_to_narrow(parameters: dict[str, Any]) -> str:
    known = [name for name in NARROWING if name in parameters.get("properties", {})]
    return NARROW.format(with_=f", with {', '.join(known)}" if known else "")


def _pick(drawing: Drawing) -> Kind:
    several, periods = len(drawing.series), len(drawing.periods)
    if several > 1 and (periods < 3 or several > vega.MAX_PANELS):
        return "bar"
    if periods > 1:
        return "line"
    raise InvalidInput(
        "The answer has one figure, which needs no chart. Write it with its unit, "
        "period and citation."
    )


@tool(annotations={"readOnlyHint": True, "openWorldHint": True})
async def make_chart(
    tool_name: str,
    arguments: dict[str, Any],
    ctx: Context,
    chart: Literal["auto", "line", "bar"] = "auto",
    figure: str | None = None,
) -> ChartResult:
    """Draw the result of a data tool as a chart (graph, plot): lines over time or bars.

    Pass the name of the data tool and the arguments you called it with. It fetches the
    figures itself, so never type them, and returns a finished Vega-Lite chart in
    `spec`, with its data, unit, source, margins of error and preliminary figures
    marked. Give `spec` unchanged to whatever draws Vega-Lite. `chart` is line (up to 12
    series, one panel each if over 3) or bar (ranks up to 60 places in the newest
    period); auto chooses. `figure` picks another figure of the answer, listed in
    other_figures. It refuses an answer that no honest chart fits, and says why.
    Keywords: draw, visualize, line chart, bar chart, time series graph, trend.
    """
    name = find_name(tool_name, NOT_DRAWN)
    if name:
        raise InvalidInput(f"No chart is made of {name}. {NOT_DRAWN[name]}")
    name = find_name(tool_name, SHAPES)
    if name is None:
        raise InvalidInput(
            f"No chart is made of {tool_name[:80]!r}: it returns no series or ranking, "
            f"or there is no such tool. Tools with charts: {', '.join(SHAPES)}."
        )
    result = await ctx.fastmcp.call_tool(
        "call_tool", {"name": name, "arguments": arguments}
    )
    data = result.structured_content or {}
    drawing = read(data, SHAPES[name], figure, arguments)
    kind = _pick(drawing) if chart == "auto" else chart
    if kind == "line" and len(drawing.periods) < 2:
        raise InvalidInput(
            "A line needs at least two periods, and the answer has one. Ask for more "
            "of them, or use chart 'bar' to compare places."
        )

    parameters = {}
    if source := await ctx.fastmcp.get_tool(name):
        parameters = source.parameters
    if kind == "line" and len(drawing.points) > vega.MAX_POINTS:
        raise InvalidInput(
            f"The answer has {len(drawing.points):,} figures, and a chart holds "
            f"{vega.MAX_POINTS:,}. {_how_to_narrow(parameters)}"
        )
    provenance = data["provenance"]
    provenance = provenance if isinstance(provenance, list) else [provenance]
    notices = dict.fromkeys(p["notice"] for p in provenance if p.get("notice"))
    cited = citations(data)
    made = {"made_with": "UnitedStats", "tool": name, "arguments": arguments}
    form, spec = vega.build(drawing, kind, cited, list(notices), made)
    size = len(json.dumps(spec, ensure_ascii=False).encode()) / 1024
    if size > MAX_KB:
        raise InvalidInput(
            f"The chart would take {size:,.0f} KB, and the limit is {MAX_KB} KB. "
            f"{_how_to_narrow(parameters)}"
        )
    return ChartResult(
        chart=form,
        figure=drawing.figure,
        other_figures=drawing.others,
        spec=spec,
        notes=drawing.notes,
        citations=cited,
        warnings=data.get("warnings", []),
        provenance=provenance,
    )
