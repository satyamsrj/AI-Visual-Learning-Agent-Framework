"""SymPy side: proofs, for number-valued expressions only."""

import ast

import sympy as sp

from app.mathcheck.expr import Expr


class NotSymbolic(ValueError):
    pass


FUNCS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "exp": sp.exp, "log": sp.log, "sqrt": sp.sqrt,
    "cbrt": sp.cbrt, "abs": sp.Abs, "tanh": sp.tanh, "erf": sp.erf, "max": sp.Max, "min": sp.Min,
    "sigmoid": lambda x: 1 / (1 + sp.exp(-x)), "relu": lambda x: sp.Max(x, 0),
}  # fmt: skip


def sympy_symbols(e: Expr) -> dict[str, sp.Symbol]:
    kinds = {"positive": {"positive": True}, "integer": {"integer": True, "positive": True}}
    return {n: sp.Symbol(n, **kinds.get(s.assumption, {"real": True})) for n, s in e.symbols.items()}


def to_sympy(e: Expr) -> sp.Expr:
    if not e.scalar_only:
        raise NotSymbolic("vectors and matrices are only tested, not proved")
    table = sympy_symbols(e)

    def w(n: ast.expr, bound: dict[str, sp.Symbol]) -> sp.Expr:
        if isinstance(n, ast.Constant):
            return sp.Integer(n.value) if isinstance(n.value, int) else sp.nsimplify(n.value, rational=True)
        if isinstance(n, ast.Name):
            return bound.get(n.id) or table.get(n.id) or {"pi": sp.pi, "E": sp.E}[n.id]
        if isinstance(n, ast.UnaryOp):
            v = w(n.operand, bound)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = w(n.left, bound), w(n.right, bound)
            match n.op:
                case ast.Add(): return a + b
                case ast.Sub(): return a - b
                case ast.Mult(): return a * b
                case ast.Div(): return a / b
                case _: return a**b
        f, args = n.func.id, n.args
        if f in ("sum", "prod"):
            i = sp.Symbol(args[0].id, integer=True)
            limits = (i, w(args[1], bound), w(args[2], bound))
            return (sp.Sum if f == "sum" else sp.Product)(w(args[3], bound | {args[0].id: i}), limits)
        if f == "diff":
            return sp.Derivative(w(args[0], bound), table[args[1].id])
        if f == "integral":
            x = table[args[1].id]
            return sp.Integral(w(args[0], bound), (x, *(w(v, bound) for v in args[2:])) if args[2:] else x)
        return FUNCS[f](*(w(v, bound) for v in args))

    return w(e.tree, {})


def proves_equal(a: Expr, b: Expr) -> bool:
    """True only when SymPy reduces the difference to exactly zero."""
    try:
        d = (to_sympy(a) - to_sympy(b)).doit()
        for simplify in (sp.expand, sp.simplify, lambda v: sp.simplify(sp.expand_log(v, force=False)), sp.factor):
            if simplify(d) == 0:
                return True
    except (NotSymbolic, KeyError):
        raise
    except Exception as e:  # SymPy can fail in many ways; none of them is a proof
        raise NotSymbolic(str(e)) from e
    return False
