"""Evaluates expressions on real numbers and random matrices, without SymPy.

This is a separate path from the symbolic prover, so each can catch the
other's mistakes.
"""

import ast
import math

import numpy as np

from app.mathcheck.expr import Expr, dims_of


class Undefined(ArithmeticError):
    """Not a real, finite number at this point."""


def _erf(x):
    return np.vectorize(math.erf)(x)


ELEMENT = {
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "exp": np.exp, "log": np.log, "sqrt": np.sqrt,
    "cbrt": np.cbrt, "abs": np.abs, "tanh": np.tanh, "erf": _erf,
    "sigmoid": lambda x: 1 / (1 + np.exp(-x)), "relu": lambda x: np.maximum(x, 0.0),
}  # fmt: skip
_GL_X, _GL_W = np.polynomial.legendre.leggauss(60)
H = 1e-3  # step for slopes, scaled down close to zero, where functions such as log change fast
SLOPE_ERROR = 1e-6


class Evaluator:
    """Remembers the largest value seen, to judge rounding error."""

    def __init__(self, env: dict, dims: dict[str, int]):
        self.env, self.dims, self.largest, self.unsure = dict(env), dims, 1.0, False

    def __call__(self, e: Expr):
        with np.errstate(all="ignore"):
            return self._ev(e.tree)

    def _ok(self, v):
        v = np.asarray(v, dtype=float)
        if not np.all(np.isfinite(v)):
            raise Undefined
        self.largest = max(self.largest, float(np.max(np.abs(v))) if v.size else 0.0)
        return v

    def _with(self, name: str, value, node: ast.expr):
        old = self.env.get(name)
        self.env[name] = value
        try:
            return self._ev(node)
        finally:
            if old is None:
                del self.env[name]
            else:
                self.env[name] = old

    def _slope(self, f, x: float) -> float:
        def at(h):
            return (f(x - 2 * h) - 8 * f(x - h) + 8 * f(x + h) - f(x + 2 * h)) / (12 * h)

        h = H * min(1.0, max(abs(x), 1e-2))
        wide, narrow = at(h), at(h / 2)
        # Two step sizes that disagree mean the estimate can't be trusted, so the point isn't used.
        if np.max(np.abs(wide - narrow)) > SLOPE_ERROR * max(1.0, float(np.max(np.abs(narrow)))):
            self.unsure = True
            raise Undefined
        return narrow

    def _ev(self, n: ast.expr):
        if isinstance(n, ast.Constant):
            return np.asarray(float(n.value))
        if isinstance(n, ast.Name):
            if n.id in self.env:
                return np.asarray(self.env[n.id], dtype=float)
            if n.id in self.dims:
                return np.asarray(float(self.dims[n.id]))
            return np.asarray({"pi": math.pi, "E": math.e}[n.id])
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left), self._ev(n.right)
            match n.op:
                case ast.Add(): v = a + b
                case ast.Sub(): v = a - b
                case ast.Mult(): v = a * b
                case ast.Div(): v = a / b
                case ast.Pow(): v = np.power(a, b)
                case _: v = a @ b
            return self._ok(v)
        if isinstance(n, ast.Subscript):
            idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
            pos = tuple(int(round(float(self._ev(i)))) - 1 for i in idx)
            base = self._ev(n.value)
            if any(p < 0 or p >= base.shape[k] for k, p in enumerate(pos)):
                raise Undefined
            return base[pos]
        return self._ok(self._call(n.func.id, n.args))

    def _call(self, f: str, a: list[ast.expr]):
        ev = self._ev
        if f in ELEMENT:
            return ELEMENT[f](ev(a[0]))
        if f in ("sum", "prod"):
            lo, hi = (int(round(float(ev(x)))) for x in a[1:3])
            if hi - lo > 400:
                raise Undefined
            terms = [self._with(a[0].id, float(i), a[3]) for i in range(lo, hi + 1)]
            if f == "sum":
                return sum(terms, np.asarray(0.0))
            return np.prod(np.asarray(terms, dtype=float), axis=0) if terms else np.asarray(1.0)
        if f == "diff":
            var = a[1].id
            return self._slope(lambda t: self._with(var, t, a[0]), float(self.env[var]))
        if f == "grad":
            var, base = a[1].id, np.array(self.env[a[1].id], dtype=float)
            out = np.zeros_like(base)
            for i in np.ndindex(base.shape):
                def moved(t, i=i):
                    p = base.copy()
                    p[i] = t
                    return self._with(var, p, a[0])
                out[i] = self._slope(moved, float(base[i]))
            return out
        if f == "integral":
            if len(a) == 2:
                raise Undefined  # an antiderivative is checked by differentiating it instead
            lo, hi = float(ev(a[2])), float(ev(a[3]))
            mid, half = (lo + hi) / 2, (hi - lo) / 2
            vals = [float(self._with(a[1].id, mid + half * t, a[0])) for t in _GL_X]
            return half * float(np.dot(_GL_W, vals))
        if f in ("eye", "ones"):
            return np.eye(self.dims[a[0].id]) if f == "eye" else np.ones(self.dims[a[0].id])
        v = [ev(x) for x in a]
        match f:
            case "max": return np.maximum(*v)
            case "min": return np.minimum(*v)
            case "transpose": return v[0].T
            case "trace": return np.trace(v[0])
            case "det": return np.linalg.det(v[0])
            case "norm": return np.linalg.norm(v[0])
            case "dot": return np.dot(*v)
            case "diag": return np.diag(v[0])
            case "outer": return np.outer(*v)
            case "inv":
                if np.linalg.cond(v[0]) > 1e6:
                    raise Undefined
                return np.linalg.inv(v[0])
        raise Undefined


def random_point(symbols: dict, rng: np.random.Generator):
    """Random values. Dimensions differ from each other so a missing transpose shows up."""
    names = sorted(dims_of(symbols))
    dims = {d: int(k) for d, k in zip(names, rng.permutation(np.arange(2, 3 + max(len(names), 3))))}
    env = {}
    for s in symbols.values():
        shape = tuple(dims[d] for d in s.shape)
        if s.assumption == "integer":
            v = rng.integers(1, 7, size=shape or None)
        elif s.assumption == "positive":
            v = np.exp(rng.uniform(-1.6, 1.4, size=shape or None))
        else:
            v = rng.uniform(-3, 3, size=shape or None)
            if s.assumption == "symmetric":
                v = (v + v.T) / 2
            elif s.assumption == "posdef":
                v = v @ v.T + np.eye(shape[0])
            elif s.assumption == "orthogonal":
                v = np.linalg.qr(v)[0]
        env[s.name] = np.asarray(v, dtype=float)
    return env, dims
