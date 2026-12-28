"""Reads [{expr, symbols, values, x, xs}] and prints Python's value at every x. Used by the browser tests."""

import json
import sys

from app.mathcheck.compile_js import python_values
from app.mathcheck.expr import parse
from app.models import Symbol

out = []
for job in json.load(sys.stdin):
    e = parse(job["expr"], [Symbol(**s) for s in job["symbols"]])
    args = sorted(job["values"])
    out.append(python_values(e, args, [[x if a == job["x"] else job["values"][a] for a in args] for x in job["xs"]]))
print(json.dumps(out))
