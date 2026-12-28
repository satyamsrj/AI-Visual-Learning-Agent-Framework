"""Prints an expression as LaTeX. Symbols can be left as slots like ⟦w⟧ for live numbers."""

import ast

from app.mathcheck.expr import Expr

GREEK = {"alpha", "beta", "gamma", "delta", "eta", "theta", "mu", "sigma", "phi", "rho", "tau", "omega", "epsilon"}
NAMES = {"lam": r"\lambda", "yhat": r"\hat{y}", "pi": r"\pi", "E": "e", "eps": r"\epsilon"}
ADD, MUL, POW, ATOM = 1, 2, 3, 4


def name_tex(n: str) -> str:
    if n in NAMES:
        return NAMES[n]
    head, _, tail = n.partition("_")
    head = NAMES.get(head) or ("\\" + head if head in GREEK else head if len(head) == 1 else rf"\mathrm{{{head}}}")
    return f"{head}_{{{tail}}}" if tail else head


def to_tex(e: Expr, slots: bool = False) -> str:
    def paren(p: tuple[str, int], level: int) -> str:
        return p[0] if p[1] >= level else rf"\left({p[0]}\right)"

    def transposed(n: ast.expr) -> str:
        if isinstance(n, ast.Call) and n.func.id == "transpose":
            return paren(w(n.args[0]), MUL)
        return rf"{paren(w(n), ATOM)}^\top"

    def row(n: ast.expr) -> str:
        """A vector shown as a row, such as w^T A for w @ A."""
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.MatMult) and _is_vector(n.left, e):
            return f"{row(n.left)} {paren(w(n.right), MUL)}"
        return transposed(n)

    def w(n: ast.expr) -> tuple[str, int]:
        if isinstance(n, ast.Constant):
            return f"{n.value:g}" if isinstance(n.value, float) else str(n.value), ATOM
        if isinstance(n, ast.Name):
            return (f"⟦{n.id}⟧" if slots and n.id in e.symbols else name_tex(n.id)), ATOM
        if isinstance(n, ast.UnaryOp):
            return "-" + paren(w(n.operand), MUL), ADD
        if isinstance(n, ast.Subscript):
            idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
            return f"{w(n.value)[0]}_{{{','.join(w(i)[0] for i in idx)}}}", ATOM
        if isinstance(n, ast.BinOp):
            a, b = w(n.left), w(n.right)
            match n.op:
                case ast.Add(): return f"{a[0]} + {paren(b, MUL) if b[0].startswith('-') else b[0]}", ADD
                case ast.Sub(): return f"{a[0]} - {paren(b, MUL)}", ADD
                case ast.Div(): return rf"\frac{{{a[0]}}}{{{b[0]}}}", MUL
                case ast.Pow(): return f"{{{paren(a, ATOM)}}}^{{{b[0]}}}", POW
                case ast.MatMult():
                    if not _is_vector(n.left, e):
                        return f"{paren(a, MUL)} {paren(b, MUL)}", MUL
                    if _is_vector(n.right, e):
                        return f"{row(n.left)} {paren(b, MUL)}", MUL
                    return f"{transposed(n.right)} {paren(a, MUL)}", MUL  # a vector is always shown as a column
            dot = r" \cdot " if slots or b[0][:1].isdigit() else r" \, "
            return paren(a, MUL) + dot + paren(b, POW if isinstance(n.right, ast.UnaryOp) else MUL), MUL
        f, args = n.func.id, n.args
        if f in ("sum", "prod"):
            op = "\\sum" if f == "sum" else "\\prod"
            return rf"{op}_{{{args[0].id}={w(args[1])[0]}}}^{{{w(args[2])[0]}}} {paren(w(args[3]), MUL)}", ADD
        if f in ("diff", "grad"):
            v = name_tex(args[1].id)
            op = rf"\frac{{\partial}}{{\partial {v}}}" if f == "diff" else rf"\nabla_{{{v}}}"
            return rf"{op} \left[{w(args[0])[0]}\right]", MUL
        if f == "integral":
            lim = rf"_{{{w(args[2])[0]}}}^{{{w(args[3])[0]}}}" if len(args) == 4 else ""
            return rf"\int{lim} {paren(w(args[0]), MUL)} \, d{name_tex(args[1].id)}", ADD
        a = [w(x) for x in args]
        match f:
            case "sqrt": return rf"\sqrt{{{a[0][0]}}}", ATOM
            case "cbrt": return rf"\sqrt[3]{{{a[0][0]}}}", ATOM
            case "abs": return rf"\left|{a[0][0]}\right|", ATOM
            case "norm": return rf"\left\|{a[0][0]}\right\|", ATOM
            case "transpose": return transposed(args[0]), POW
            case "inv": return rf"{paren(a[0], ATOM)}^{{-1}}", POW
            case "eye": return "I", ATOM
            case "ones": return r"\mathbf{1}", ATOM
            case "dot": return rf"{paren(a[0], MUL)} \cdot {paren(a[1], MUL)}", MUL
            case "outer": return rf"{paren(a[0], ATOM)} {paren(a[1], ATOM)}^\top", MUL
            case "sigmoid": return rf"\sigma\left({a[0][0]}\right)", ATOM
            case "trace": return rf"\operatorname{{tr}}\left({a[0][0]}\right)", ATOM
            case "relu" | "erf" | "diag":
                return rf"\operatorname{{{f}}}\left({a[0][0]}\right)", ATOM
        return rf"\{f}\left({', '.join(x[0] for x in a)}\right)", ATOM

    return w(e.tree)[0]


def _is_vector(n: ast.expr, e: Expr) -> bool:
    from app.mathcheck.expr import from_tree

    try:
        return len(from_tree(n, e.symbols).shape) == 1
    except ValueError:
        return False
