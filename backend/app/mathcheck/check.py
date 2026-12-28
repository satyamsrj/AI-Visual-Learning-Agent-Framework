"""Labels a claim. Only this module may set a status."""

import ast
from dataclasses import dataclass

import numpy as np

from app.mathcheck.expr import Expr, ExprError, from_tree, parse, parse_condition, symbol_table
from app.mathcheck.numeric import Evaluator, Undefined, random_point
from app.mathcheck.symbolic import NotSymbolic, proves_equal
from app.models import ClaimKind, ClaimStatus, Symbol

POINTS_NEEDED, MAX_TRIES, COUNTEREXAMPLES_NEEDED = 50, 1500, 2
MAX_DRAWS = 40_000  # points that miss the conditions are cheap to skip, so draw many
OPS = {
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b, "!=": lambda a, b: a != b,
}  # fmt: skip
DOMAIN = " For some inputs, only one side is defined."


@dataclass
class Result:
    status: ClaimStatus
    note: str = ""
    points: int = 0


def _uses_slopes(*exprs: Expr) -> bool:
    return any(
        isinstance(n, ast.Call) and n.func.id in ("diff", "grad", "integral") for e in exprs for n in ast.walk(e.tree)
    )


def _value(ev: Evaluator, e: Expr) -> np.ndarray | None:
    try:
        return np.asarray(ev(e))
    except (Undefined, np.linalg.LinAlgError):
        return None


def _show(env: dict) -> str:
    return ", ".join(f"{k} = {float(v):.3g}" for k, v in env.items() if np.ndim(v) == 0)


def compare_numerically(a: Expr, b: Expr, conditions, seed: int = 0) -> Result:
    if a.shape != b.shape:
        return Result(ClaimStatus.unverifiable, "The two sides have different shapes.")
    rng = np.random.default_rng(seed)
    agree_tol, differ_tol = (1e-6, 1e-4) if _uses_slopes(a, b) else (1e-9, 1e-6)
    table = {k: v for k, v in a.symbols.items()}
    good, bad, one_sided, first, tried = 0, 0, 0, "", 0
    for _ in range(MAX_DRAWS):
        if tried >= MAX_TRIES:
            break
        env, dims = random_point(table, rng)
        ev = Evaluator(env, dims)
        try:
            if not all(OPS[op](float(ev(x)), float(ev(y))) for x, op, y in conditions):
                continue
        except (Undefined, np.linalg.LinAlgError):
            continue
        tried += 1
        va, vb = _value(ev, a), _value(ev, b)
        if va is None or vb is None:
            one_sided += (va is None) != (vb is None) and not ev.unsure
            continue
        gap = float(np.max(np.abs(va - vb)))
        size = max(float(np.max(np.abs(va))), float(np.max(np.abs(vb))))
        rounding = 1e-11 * ev.largest if agree_tol == 1e-9 else 1e-9 * ev.largest
        if gap <= agree_tol * size + rounding:
            good += 1
        elif gap > differ_tol * size + 100 * rounding:
            bad += 1
            if not first:
                values = f"{float(va):.4g} and {float(vb):.4g}" if va.ndim == 0 else "different values"
                first = f"At {_show(env) or 'random inputs'} the two sides give {values}."
            if bad >= COUNTEREXAMPLES_NEEDED:
                return Result(ClaimStatus.contradicted, first, good + bad)
        if good >= POINTS_NEEDED and bad == 0:
            note = f"Agreed at {good} random points."
            return Result(ClaimStatus.numerically_checked, note + (DOMAIN if one_sided else ""), good)
    return Result(ClaimStatus.unverifiable, f"Only {good} usable test points were found.", good)


def check_equal(a: Expr, b: Expr, conditions=()) -> Result:
    result = compare_numerically(a, b, conditions)
    if result.status != ClaimStatus.numerically_checked:
        return result
    try:
        if proves_equal(a, b):
            note = "Proved wherever both sides are defined."
            return Result(ClaimStatus.verified, note + (DOMAIN if DOMAIN in result.note else ""), result.points)
    except NotSymbolic:
        pass
    return result


def wrap(f: str, e: Expr, var: str) -> Expr:
    """Build diff(e, var), or grad(e, var) when var is a vector or matrix."""
    if var not in e.symbols:
        raise ExprError(f"undeclared variable: {var}")
    f = "grad" if f == "diff" and e.symbols[var].shape else f
    call = ast.Call(func=ast.Name(f, ast.Load()), args=[e.tree, ast.Name(var, ast.Load())], keywords=[])
    return from_tree(call, e.symbols)


def check_claim(
    kind: ClaimKind, lhs: str, rhs: str, symbols: list[Symbol],
    conditions: list[str] | None = None, variable: str | None = None,
) -> Result:  # fmt: skip
    try:
        table = symbol_table(symbols)
        a, b = parse(lhs, table), parse(rhs, table)
        conds = [c for text in conditions or [] for c in parse_condition(text, table)]
        if kind == "definition":
            return Result(ClaimStatus.definition, "Defined in the paper.")
        if kind == "other":
            return Result(ClaimStatus.unverifiable, "We can't check this kind of claim.")
        if kind in ("derivative", "integral"):
            if not variable:
                raise ExprError("a variable is needed")
            a, b = (wrap("diff", a, variable), b) if kind == "derivative" else (wrap("diff", b, variable), a)
        return check_equal(a, b, conds)
    except ExprError as e:
        return Result(ClaimStatus.unverifiable, f"Not supported: {e}")
