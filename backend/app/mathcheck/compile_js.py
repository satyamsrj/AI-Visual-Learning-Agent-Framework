"""Turns a checked expression into a JavaScript function, then tests it against Python."""

import json
import subprocess

import numpy as np
import sympy as sp

from app.mathcheck.expr import Expr
from app.mathcheck.numeric import Evaluator, Undefined
from app.mathcheck.symbolic import NotSymbolic, to_sympy


class NotPlottable(ValueError):
    pass


def to_js(e: Expr, args: list[str]) -> str:
    """Return "(v0, v1) => ...". Argument names are ours, so paper symbols can't clash with JavaScript."""
    if missing := e.used - set(args):
        raise NotPlottable(f"no value for {sorted(missing)}")
    try:
        value = to_sympy(e).doit()
        names = {s: sp.Symbol(f"v{args.index(s.name)}") for s in value.free_symbols}
        body = sp.jscode(value.xreplace(names))
    except (NotSymbolic, NotImplementedError, KeyError, ValueError, TypeError) as err:
        raise NotPlottable(str(err).splitlines()[0]) from err
    if "\n" in body or "//" in body:
        raise NotPlottable("no single-line JavaScript for this expression")
    return f"({', '.join(f'v{i}' for i in range(len(args)))}) => {body}"


def python_values(e: Expr, args: list[str], points: list[list[float]]) -> list[float | None]:
    out: list[float | None] = []
    for p in points:
        try:
            out.append(float(Evaluator(dict(zip(args, map(np.asarray, p))), {})(e)))
        except Undefined:
            out.append(None)
    return out


def js_values(js: str, points: list[list[float]]) -> list[float | None]:
    code = (
        "const d=JSON.parse(require('fs').readFileSync(0,'utf8'));const f=" + js + ";"
        "console.log(JSON.stringify(d.map(p=>{const v=f(...p);return Number.isFinite(v)?v:null})))"
    )
    run = subprocess.run(["node", "-e", code], input=json.dumps(points), capture_output=True, text=True, timeout=20)
    if run.returncode:
        raise NotPlottable("the JavaScript function failed")
    return json.loads(run.stdout)


def compile_checked(e: Expr, args: list[str], ranges: dict[str, tuple[float, float]], n: int = 50) -> str:
    """Compile, then require JavaScript and Python to agree at n points across the ranges."""
    js = to_js(e, args)
    rng = np.random.default_rng(1)
    pts = [[float(rng.uniform(*ranges[a])) for a in args] for _ in range(n)]
    pts += [[ranges[a][0] for a in args], [ranges[a][1] for a in args]]
    slope = "diff(" in e.text or "integral(" in e.text
    for p, a, b in zip(pts, python_values(e, args, pts), js_values(js, pts)):
        if (a is None) != (b is None) or (a is not None and abs(a - b) > (1e-5 if slope else 1e-9) * max(1, abs(a), abs(b))):
            raise NotPlottable(f"JavaScript and Python disagree at {dict(zip(args, p))}")
    return js
