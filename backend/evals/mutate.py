"""Makes wrong versions of correct steps, and confirms that each is wrong without using the checker.

The oracle compares the changed line with the original correct line. It has its own evaluator (plain
Python run on our own trusted strings), its own random numbers and its own tolerance.
"""

import ast
import copy
import math

import numpy as np

from app.mathcheck.expr import ExprError, from_tree, parse, symbol_table
from app.models import Symbol

SWAP = {"sin": "cos", "cos": "sin", "exp": "sigmoid", "sigmoid": "tanh", "tanh": "sigmoid", "sqrt": "abs", "log": "sqrt"}


def _sites(tree):
    return list(ast.walk(tree))


def mutants(text: str, symbols: list[Symbol]):
    """Yield (kind, new text) for every single small change that still parses with the same shape."""
    table = symbol_table(symbols)
    original = parse(text, table)
    seen = {original.text}
    for i, node in enumerate(_sites(original.tree)):
        for kind, new in _changes(node, table):
            tree = copy.deepcopy(original.tree)
            tree = _replace(tree, i, new)
            try:
                e = from_tree(ast.parse(ast.unparse(tree), mode="eval").body, table)
            except (ExprError, SyntaxError):
                continue
            if e.shape == original.shape and e.text not in seen:
                seen.add(e.text)
                yield kind, e.text


def _replace(tree, index, new):
    target = _sites(tree)[index]
    if target is tree:
        return new

    class R(ast.NodeTransformer):
        def visit(self, n):
            return new if n is target else super().generic_visit(n)

    return R().visit(tree)


def _changes(n, table):
    if isinstance(n, ast.BinOp):
        flip = {ast.Add: ast.Sub, ast.Sub: ast.Add}.get(type(n.op))
        if flip:
            yield "flipped sign", ast.BinOp(n.left, flip(), n.right)
            yield "dropped term", n.left
            yield "dropped term", n.right
        if isinstance(n.op, (ast.Mult, ast.MatMult)):
            yield "dropped factor", n.left
            yield "dropped factor", n.right
        if isinstance(n.op, ast.MatMult):
            yield "swapped order", ast.BinOp(n.right, ast.MatMult(), n.left)
        if isinstance(n.op, ast.Div):
            yield "dropped factor", n.left
        if isinstance(n.op, ast.Pow):
            yield "dropped power", n.left
    elif isinstance(n, ast.UnaryOp):
        yield "flipped sign", n.operand
    elif isinstance(n, ast.Constant):
        yield "changed number", ast.Constant(n.value + 1)
        if n.value > 1:
            yield "changed number", ast.Constant(n.value - 1)
    elif isinstance(n, ast.Name) and n.id in table:
        for s in table.values():
            if s.name != n.id and s.shape == table[n.id].shape:
                yield "swapped symbol", ast.Name(s.name, ast.Load())
    elif isinstance(n, ast.Call):
        if n.func.id in SWAP:
            yield "changed function", ast.Call(ast.Name(SWAP[n.func.id], ast.Load()), n.args, [])
        if n.func.id in ("transpose", "inv"):
            yield f"dropped {n.func.id}", n.args[0]


# --- the independent oracle ---


class _Python(ast.NodeTransformer):
    def visit_Call(self, n):
        self.generic_visit(n)
        if n.func.id in ("sum", "prod", "integral"):
            v, body = (n.args[0], n.args[3]) if n.func.id != "integral" else (n.args[1], n.args[0])
            lam = ast.Lambda(ast.arguments([], [ast.arg(v.id)], None, [], [], None, []), body)
            rest = n.args[1:3] if n.func.id != "integral" else n.args[2:]
            return ast.Call(ast.Name("_" + n.func.id, ast.Load()), [lam, *rest], [])
        if n.func.id in ("eye", "ones", "max", "min", "abs"):
            n.func.id = "_" + n.func.id
        return n

    def visit_Subscript(self, n):
        self.generic_visit(n)
        idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        return ast.Call(ast.Name("_at", ast.Load()), [n.value, *idx], [])


def _total(f, a, b):
    out = 0.0
    for i in range(round(a), round(b) + 1):
        out = out + f(i)
    return out


def _product(f, a, b):
    return math.prod(f(i) for i in range(round(a), round(b) + 1))


def _simpson(f, a, b, k=400):
    h = (b - a) / k
    return h / 3 * (f(a) + f(b) + 4 * sum(f(a + h * i) for i in range(1, k, 2)) + 2 * sum(f(a + h * i) for i in range(2, k, 2)))


SPACE = dict(
    sin=np.sin, cos=np.cos, tan=np.tan, exp=np.exp, log=np.log, sqrt=np.sqrt, cbrt=np.cbrt, _abs=np.abs, tanh=np.tanh,
    erf=np.vectorize(math.erf), sigmoid=lambda z: np.exp(z) / (1 + np.exp(z)), relu=lambda z: z * (z > 0), _max=np.maximum,
    _min=np.minimum, transpose=np.transpose, trace=np.trace, inv=np.linalg.inv, det=np.linalg.det, norm=lambda v: np.sqrt(np.sum(v * v)),
    dot=lambda a, b: np.sum(a * b), diag=np.diag, outer=lambda a, b: a[:, None] * b[None, :], _eye=lambda n: np.identity(int(n)),
    _ones=lambda n: np.full(int(n), 1.0), pi=math.pi, E=math.e, _sum=_total, _prod=_product, _integral=_simpson,
    _at=lambda a, *i: a[tuple(round(k) - 1 for k in i)], __builtins__={},
)  # fmt: skip


def _code(text: str):
    return compile(ast.fix_missing_locations(ast.Expression(_Python().visit(ast.parse(text, mode="eval").body))), "oracle", "eval")


def _draw(symbols, rng):
    names = sorted({d for s in symbols for d in s.shape})
    env = {d: int(v) for d, v in zip(names, rng.permutation([2, 3, 4, 5, 6])[: len(names)])}
    for s in symbols:
        shape = tuple(env[d] for d in s.shape)
        v = rng.normal(0, 1.5, shape)
        if s.assumption == "positive":
            v = rng.gamma(2.0, 0.8, shape) + 0.05
        elif s.assumption == "integer":
            v = rng.integers(1, 9, shape)
        elif s.assumption == "symmetric":
            v = v + v.T
        elif s.assumption == "posdef":
            v = v.T @ v + 0.5 * np.identity(shape[0])
        elif s.assumption == "orthogonal":
            v = np.linalg.svd(v)[0]
        env[s.name] = v
    return env


def oracle(correct: str, changed: str, symbols: list[Symbol], conditions: list[str], seed: int, need: int = 60) -> str:
    """"wrong", "still true" or "unclear"."""
    a, b, conds = _code(correct), _code(changed), [_code(c) for c in conditions]
    rng, used, differ = np.random.default_rng(10_000 + seed), 0, 0
    with np.errstate(all="ignore"):
        for _ in range(4000):
            env = _draw(symbols, rng)
            space = SPACE | env
            if not all(eval(c, space) for c in conds):  # noqa: S307 - our own strings, no builtins
                continue
            try:
                x, y = np.asarray(eval(a, space), float), np.asarray(eval(b, space), float)  # noqa: S307
            except (ArithmeticError, np.linalg.LinAlgError, ValueError):
                continue
            if not (np.isfinite(x).all() and np.isfinite(y).all()):
                continue
            used += 1
            differ += bool(np.max(np.abs(x - y)) > 1e-3 * (1e-3 + np.max(np.abs(x))))
            if used >= need:
                break
    if used < need:
        return "unclear"
    return "wrong" if differ >= need // 2 else "still true" if differ == 0 else "unclear"
