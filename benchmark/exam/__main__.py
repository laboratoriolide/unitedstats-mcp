"""Run the examination. Each score has its own command, and they are never added.

plan          does plan_query name the right tools? No network.
data          do the tools return the figure, unit, period and warning? Asks the
              agencies. BLS and USDA are asked only with --ask.
sheet FILE    write the questions, without answers, for an assistant to fill in.
reply FILE    grade what an assistant wrote. With --without FILE2, the replies of the same
              assistant without the server, it shows what the server adds.
"""

import argparse
import asyncio
from pathlib import Path

from benchmark.exam import data, plan, reply
from benchmark.exam.questions import load
from benchmark.exam.table import report

parser = argparse.ArgumentParser(
    prog="python -m benchmark.exam",
    description=__doc__,
    formatter_class=argparse.RawDescriptionHelpFormatter,
)
parser.add_argument("score", choices=("plan", "data", "sheet", "reply"))
parser.add_argument("file", type=Path, nargs="?")
parser.add_argument("--ask", nargs="+", choices=("BLS", "USDA"), default=[])
parser.add_argument("--without", type=Path, metavar="FILE2")
options = parser.parse_args()
if (options.file is None) == (options.score in ("sheet", "reply")):
    parser.error("sheet and reply need a FILE, plan and data take none")

TITLES = {
    "plan": "The plan",
    "data": "The data",
    "reply": "The reply",
}
if options.score == "sheet":
    reply.write_sheet([*load("open"), *load("held_out")], options.file)
else:
    for part in ("open", "held_out"):
        questions = load(part)
        if options.score == "plan":
            results = plan.judge(questions)
        elif options.score == "data":
            results = asyncio.run(data.judge(questions, frozenset(options.ask)))
        else:
            results = reply.judge(questions, reply.read(options.file))
        is_open = part == "open"
        name = "open part" if is_open else "held-out part, total only"
        print(report(f"{TITLES[options.score]}: {name}", results, is_open), end="\n\n")
        if options.score == "reply" and options.without:
            others = reply.judge(questions, reply.read(options.without))
            print(reply.contribution(results, others), end="\n\n")
