"""Safe parser for the restricted math language.

Text is parsed with `ast` and walked against an allowlist. Nothing is ever
passed to eval, exec or sympify.
"""

import ast
import keyword
from dataclasses import dataclass, field

from app.models import Symbol

ELEMENTWISE = {"sin", "cos", "tan", "exp", "log", "sqrt", "cbrt", "abs", "tanh", "erf", "sigmoid", "relu"}
SCALAR2 = {"max", "min"}
MATRIX = {"transpose", "trace", "inv", "det", "norm", "dot", "diag", "outer", "eye", "ones"}
BINDERS = {"sum", "prod", "diff", "integral", "grad"}
FUNCTIONS = ELEMENTWISE | SCALAR2 | MATRIX | BINDERS
CONSTANTS = {"pi", "E"}
MAX_LENGTH, MAX_NODES, MAX_EXPONENT, MAX_NUMBER = 600, 250, 64, 1e12

Shape = tuple[str, ...]


class ExprError(ValueError):
    """The text is outside the restricted language."""


@dataclass
class Expr:
    text: str
    tree: ast.expr
    symbols: dict[str, Symbol]
    shape: Shape
    used: set[str] = field(default_factory=set)

    @property
    def scalar_only(self) -> bool:
        """True when SymPy can handle it: no vectors, indexing or matrix functions."""
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Name) and n.id in self.symbols and self.symbols[n.id].shape:
                return False
            if isinstance(n, ast.Subscript) or (isinstance(n, ast.BinOp) and isinstance(n.op, ast.MatMult)):
                return False
            if isinstance(n, ast.Call) and n.func.id in MATRIX | {"grad"}:
                return False
        return True


def dims_of(symbols: dict[str, Symbol]) -> set[str]:
    return {d for s in symbols.values() for d in s.shape}


class _Shapes:
    def __init__(self, symbols: dict[str, Symbol]):
        self.symbols, self.dims, self.used = symbols, dims_of(symbols), set()

    def walk(self, n: ast.AST, bound: frozenset[str] = frozenset()) -> Shape:
        w = lambda m: self.walk(m, bound)  # noqa: E731
        if isinstance(n, ast.Constant):
            if type(n.value) not in (int, float) or abs(n.value) > MAX_NUMBER:
                raise ExprError(f"number not allowed: {n.value!r}")
            return ()
        if isinstance(n, ast.Name):
            if n.id in bound or n.id in CONSTANTS:
                return ()
            if n.id in self.symbols:
                self.used.add(n.id)
                return tuple(self.symbols[n.id].shape)
            if n.id in self.dims:
                return ()
            raise ExprError(f"undeclared symbol: {n.id}")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return w(n.operand)
        if isinstance(n, ast.BinOp):
            return self._binop(n, w(n.left), w(n.right))
        if isinstance(n, ast.Subscript):
            return self._subscript(n, w)
        if isinstance(n, ast.Call):
            return self._call(n, bound)
        raise ExprError(f"not allowed: {type(n).__name__}")

    def _binop(self, n: ast.BinOp, a: Shape, b: Shape) -> Shape:
        if isinstance(n.op, (ast.Add, ast.Sub)):
            if a != b:
                raise ExprError(f"shapes don't fit: {a} and {b}")
            return a
        if isinstance(n.op, ast.Mult):
            if a and b and a != b:
                raise ExprError(f"shapes don't fit for elementwise product: {a} and {b}")
            return a or b
        if isinstance(n.op, ast.Div):
            if b:
                raise ExprError("can only divide by a number")
            return a
        if isinstance(n.op, ast.Pow):
            if a or b:
                raise ExprError("powers are only allowed for numbers")
            if isinstance(n.right, ast.Constant) and abs(n.right.value) > MAX_EXPONENT:
                raise ExprError("exponent too large")
            if any(isinstance(m, ast.Pow) for m in ast.walk(n.right)):
                raise ExprError("nested exponents are not allowed")
            return ()
        if isinstance(n.op, ast.MatMult):
            if not a or not b or a[-1] != b[0]:
                raise ExprError(f"shapes don't fit for @: {a} and {b}")
            return a[:-1] + b[1:]
        raise ExprError(f"operator not allowed: {type(n.op).__name__}")

    def _subscript(self, n: ast.Subscript, w) -> Shape:
        base = w(n.value)
        index = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        if len(index) != len(base):
            raise ExprError("wrong number of indexes")
        if any(w(i) for i in index):
            raise ExprError("an index must be a number")
        return ()

    def _call(self, n: ast.Call, bound: frozenset[str]) -> Shape:
        if not isinstance(n.func, ast.Name) or n.func.id not in FUNCTIONS or n.keywords:
            raise ExprError("function not allowed")
        f, args = n.func.id, n.args
        w = lambda m: self.walk(m, bound)  # noqa: E731

        def need(k: int, *more: int):
            if len(args) not in (k, *more):
                raise ExprError(f"wrong number of inputs for {f}")

        if f in ELEMENTWISE:
            need(1)
            return w(args[0])
        if f in SCALAR2:
            need(2)
            if w(args[0]) or w(args[1]):
                raise ExprError(f"{f} needs numbers")
            return ()
        if f in ("sum", "prod"):
            need(4)
            if not isinstance(args[0], ast.Name) or args[0].id in self.symbols:
                raise ExprError(f"{f} needs a new index name")
            if w(args[1]) or w(args[2]):
                raise ExprError("limits must be numbers")
            return self.walk(args[3], bound | {args[0].id})
        if f in ("diff", "integral", "grad"):
            need(2, 4) if f == "integral" else need(2)
            var = args[1]
            if not isinstance(var, ast.Name) or var.id not in self.symbols:
                raise ExprError(f"{f} needs a declared variable")
            self.used.add(var.id)
            if w(args[0]):
                raise ExprError(f"{f} needs a number-valued expression")
            for limit in args[2:]:
                if w(limit):
                    raise ExprError("limits must be numbers")
            shape = tuple(self.symbols[var.id].shape)
            if f != "grad" and shape:
                raise ExprError(f"{f} needs a number variable; use grad for vectors")
            return shape if f == "grad" else ()
        if f in ("eye", "ones"):
            need(1)
            if not isinstance(args[0], ast.Name) or args[0].id not in self.dims:
                raise ExprError(f"{f} needs a dimension name")
            d = args[0].id
            return (d, d) if f == "eye" else (d,)
        shapes = [w(a) for a in args]
        if f in ("dot", "outer"):
            need(2)
            if len(shapes[0]) != 1 or len(shapes[1]) != 1 or (f == "dot" and shapes[0] != shapes[1]):
                raise ExprError(f"{f} needs two matching vectors")
            return () if f == "dot" else shapes[0] + shapes[1]
        need(1)
        s = shapes[0]
        if f == "norm":
            if len(s) != 1:
                raise ExprError("norm needs a vector")
            return ()
        if f == "diag":
            if len(s) != 1:
                raise ExprError("diag needs a vector")
            return s * 2
        if len(s) != 2:
            raise ExprError(f"{f} needs a matrix")
        if f == "transpose":
            return s[::-1]
        if s[0] != s[1]:
            raise ExprError(f"{f} needs a square matrix")
        return s if f == "inv" else ()


def _tree(text: str) -> ast.expr:
    if len(text) > MAX_LENGTH:
        raise ExprError("expression too long")
    try:
        tree = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise ExprError(f"can't read expression: {text[:60]!r}") from e
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ExprError("expression too complex")
    return tree


def symbol_table(symbols: list[Symbol]) -> dict[str, Symbol]:
    table = {s.name: s for s in symbols}
    if len(table) != len(symbols):
        raise ExprError("symbol declared twice")
    for name in set(table) | dims_of(table):
        if not name.isidentifier() or name.startswith("_") or keyword.iskeyword(name):
            raise ExprError(f"bad name: {name}")
        if name in FUNCTIONS | CONSTANTS:
            raise ExprError(f"name is reserved: {name}")
    for s in symbols:
        square = len(s.shape) == 2 and s.shape[0] == s.shape[1]
        if len(s.shape) > 2 or (s.assumption in ("symmetric", "posdef", "orthogonal") and not square):
            raise ExprError(f"bad shape for {s.name}")
    return table


def from_tree(tree: ast.expr, table: dict[str, Symbol]) -> Expr:
    sh = _Shapes(table)
    shape = sh.walk(tree)
    return Expr(ast.unparse(tree), tree, table, shape, sh.used)


def parse(text: str, symbols: list[Symbol] | dict[str, Symbol]) -> Expr:
    table = symbols if isinstance(symbols, dict) else symbol_table(symbols)
    return from_tree(_tree(text), table)


def parse_condition(text: str, symbols: list[Symbol] | dict[str, Symbol]) -> list[tuple[Expr, str, Expr]]:
    """Read "0 < x < 1" into [(0, "<", x), (x, "<", 1)]."""
    table = symbols if isinstance(symbols, dict) else symbol_table(symbols)
    tree = _tree(text)
    if not isinstance(tree, ast.Compare):
        raise ExprError("a condition needs a comparison")
    ops = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.NotEq: "!="}
    sides = [from_tree(t, table) for t in [tree.left, *tree.comparators]]
    if any(s.shape for s in sides) or any(type(o) not in ops for o in tree.ops):
        raise ExprError("condition not allowed")
    return [(sides[i], ops[type(o)], sides[i + 1]) for i, o in enumerate(tree.ops)]


class _Sub(ast.NodeTransformer):
    def __init__(self, name: str, new: ast.expr):
        self.name, self.new = name, new

    def visit_Name(self, n: ast.Name):
        return self.new if n.id == self.name else n


def substitute(e: Expr, name: str, new: Expr) -> Expr:
    if e.symbols.get(name) is None or tuple(e.symbols[name].shape) != new.shape:
        raise ExprError(f"can't replace {name}")
    for n in ast.walk(e.tree):
        if isinstance(n, ast.Call) and n.func.id in ("diff", "integral", "grad") and n.args[1].id == name:
            raise ExprError(f"can't replace {name} inside {n.func.id}")
    import copy

    return from_tree(_Sub(name, new.tree).visit(copy.deepcopy(e.tree)), e.symbols)
