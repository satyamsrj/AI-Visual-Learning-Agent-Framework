"""Checks a derivation one step at a time."""

from app.mathcheck.check import Result, check_equal, wrap
from app.mathcheck.expr import ExprError, parse, parse_condition, substitute, symbol_table
from app.models import ClaimStatus, Step, Symbol

CONFIRMED = {ClaimStatus.verified, ClaimStatus.numerically_checked}


def check_step(step: Step, symbols: list[Symbol], conditions: list[str] | None = None) -> Result:
    if step.operation == "approximate":
        return Result(ClaimStatus.unverifiable, "An approximation, so the two lines aren't equal.")
    try:
        table = symbol_table(symbols)
        a, b = parse(step.before, table), parse(step.after, table)
        conds = [c for text in conditions or [] for c in parse_condition(text, table)]
        if step.operation == "substitute":
            for name, value in step.using.items():
                a = substitute(a, name, parse(value, table))
        elif step.operation in ("differentiate", "integrate", "solve"):
            if not step.variable:
                raise ExprError("a variable is needed")
            if step.operation == "differentiate":
                a = wrap("diff", a, step.variable)
            elif step.operation == "integrate":
                a, b = wrap("diff", b, step.variable), a
            else:  # `before` equals zero when the variable takes the value `after`
                a, b = substitute(a, step.variable, b), None
                b = parse("0", table) if not a.shape else _zero_like(a, table)
        return check_equal(a, b, conds)
    except ExprError as e:
        return Result(ClaimStatus.unverifiable, f"Not supported: {e}")


def _zero_like(a, table):
    from app.mathcheck.expr import from_tree
    import ast

    return from_tree(ast.BinOp(ast.Constant(0), ast.Mult(), a.tree), table)


def check_path(steps: list[Step], symbols: list[Symbol], conditions: list[str] | None = None) -> bool:
    """Label every step. True only if all are confirmed and each starts where the last one ended."""
    joined = True
    for i, s in enumerate(steps):
        r = check_step(s, symbols, conditions)
        s.status, s.note = r.status, r.note
        if i and steps[i - 1].after != s.before:
            joined = False
    return joined and all(s.status in CONFIRMED for s in steps)
