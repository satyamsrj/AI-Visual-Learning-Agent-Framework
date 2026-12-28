import subprocess
import sys

import pytest

from app.mathcheck.check import check_claim
from app.mathcheck.expr import ExprError, parse, parse_condition
from app.mathcheck.steps import check_path, check_step
from app.mathcheck.worker import Checker
from app.models import Step, Symbol

S = lambda text: [Symbol(name=n) for n in text.split()]  # noqa: E731
ML = [
    Symbol(name="X", shape=["n", "m"]), Symbol(name="w", shape=["m"]), Symbol(name="y", shape=["n"]),
    Symbol(name="A", shape=["m", "m"]), Symbol(name="B", shape=["m", "m"]), Symbol(name="P", shape=["m", "m"], assumption="posdef"),
    Symbol(name="v", shape=["m"]), Symbol(name="lam", assumption="positive"),
]  # fmt: skip


@pytest.mark.parametrize("bad", [
    "__import__('os').system('x')", "x.__class__", "(lambda: 1)()", "[x for x in y]", "y + 1", "open('f')",
    "x if x else 1", "9**99999", "2**2**2**2", "x" * 700, "'a'*3", "x[0]", "f'{x}'", "exp(x, y=1)", "True",
])  # fmt: skip
def test_unsafe_or_unknown_text_is_rejected(bad):
    with pytest.raises(ExprError):
        parse(bad, S("x"))


@pytest.mark.parametrize("bad", ["X @ y", "X + w", "w @ X", "inv(X)", "w / w", "w ** 2", "grad(X @ w, w)"])
def test_shapes_must_fit(bad):
    with pytest.raises(ExprError):
        parse(bad, ML)


@pytest.mark.parametrize("name", ["sin", "pi", "lambda", "_x", "a b", "a.b"])
def test_bad_symbol_names(name):
    with pytest.raises(ExprError):
        parse("1", [Symbol(name=name)])


def test_condition():
    assert [c[1] for c in parse_condition("0 < x <= 1", S("x"))] == ["<", "<="]
    with pytest.raises(ExprError):
        parse_condition("x == 1", S("x"))


@pytest.mark.parametrize("kind,lhs,rhs,sym,cond,var,want", [
    ("identity", "(a+b)**2", "a**2+2*a*b+b**2", S("a b"), [], None, "verified"),
    ("identity", "(a+b)**2", "a**2+b**2", S("a b"), [], None, "contradicted"),
    ("identity", "sin(x)**2+cos(x)**2", "1", S("x"), [], None, "verified"),
    ("derivative", "a*x**2", "2*a*x", S("a x"), [], "x", "verified"),
    ("derivative", "a*x**2", "a*x", S("a x"), [], "x", "contradicted"),
    ("derivative", "sigmoid(x)", "sigmoid(x)*(1-sigmoid(x))", S("x"), [], "x", "verified"),
    ("integral", "x*exp(x)", "(x-1)*exp(x)", S("x"), [], "x", "verified"),
    ("identity", "sum(i,1,n,i)", "n*(n+1)/2", [Symbol(name="n", assumption="integer")], [], None, "verified"),
    ("identity", "abs(x)", "x", S("x"), [], None, "contradicted"),
    ("identity", "abs(x)", "x", S("x"), ["x > 0"], None, "numerically_checked"),
    ("identity", "sqrt(x**2)", "x", S("x"), [], None, "contradicted"),
    ("identity", "cbrt(x)", "-cbrt(-x)", S("x"), [], None, "numerically_checked"),
    ("definition", "x", "y", S("x y"), [], None, "definition"),
    ("other", "x", "y", S("x y"), [], None, "unverifiable"),
    ("identity", "log(-x**2)", "1", S("x"), [], None, "unverifiable"),
    ("identity", "(X@w-y)@(X@w-y)", "w@transpose(X)@X@w-2*y@X@w+y@y", ML, [], None, "numerically_checked"),
    ("identity", "(X@w-y)@(X@w-y)", "w@transpose(X)@X@w-y@X@w+y@y", ML, [], None, "contradicted"),
    ("derivative", "(X@w-y)@(X@w-y)", "2*transpose(X)@(X@w-y)", ML, [], "w", "numerically_checked"),
    ("derivative", "(X@w-y)@(X@w-y)", "transpose(X)@(X@w-y)", ML, [], "w", "contradicted"),
    ("derivative", "w@A@w", "2*A@w", ML, [], "w", "contradicted"),
    ("derivative", "w@P@w", "2*P@w", ML, [], "w", "numerically_checked"),
    ("identity", "transpose(A@B)", "transpose(B)@transpose(A)", ML, [], None, "numerically_checked"),
    ("identity", "transpose(A@B)", "transpose(A)@transpose(B)", ML, [], None, "contradicted"),
    ("derivative", "log(det(P))", "inv(P)", ML, [], "P", "numerically_checked"),
    ("identity", "sum(i,1,m,w[i]*v[i])", "dot(w,v)", ML, [], None, "numerically_checked"),
    ("identity", "integral(exp(-x**2),x,0,1)", "sqrt(pi)*erf(1)/2", S("x"), [], None, "verified"),
])  # fmt: skip
def test_claims(kind, lhs, rhs, sym, cond, var, want):
    r = check_claim(kind, lhs, rhs, sym, cond, var)
    assert r.status == want, r.note


def test_slopes_next_to_a_singularity():
    """Found by the evaluation: a fixed step size wrongly rejected this."""
    r = check_claim("derivative", "log(p/(1-p))", "1/(p*(1-p))", S("p"), ["0 < p < 1"], "p")
    assert r.status == "verified" and "one side" not in r.note
    r = check_claim("derivative", "log(p/(1-p))", "1.001/(p*(1-p))", S("p"), ["0 < p < 1"], "p")
    assert r.status == "contradicted"


def test_narrow_conditions_still_get_enough_points():
    lhs, rhs = "p*log(p/q) + (1-p)*log((1-p)/(1-q))", "(q-p)/(q*(1-q))"
    r = check_claim("derivative", lhs, rhs, S("p q"), ["0 < p < 1", "0 < q < 1"], "q")
    assert r.status in ("verified", "numerically_checked")


def test_different_domains_are_mentioned():
    r = check_claim("identity", "log(x**2)", "2*log(x)", S("x"))
    assert r.status == "numerically_checked" and "only one side is defined" in r.note


def st(before, after, op="rewrite", **k):
    return Step(before=before, after=after, operation=op, reason="r", added_by_us=True, **k)


@pytest.mark.parametrize("step,want", [
    (st("(w*x-y)**2", "2*x*(w*x-y)", "differentiate", variable="w"), "verified"),
    (st("(w*x-y)**2", "2*(w*x-y)", "differentiate", variable="w"), "contradicted"),
    (st("2*x*(w*x-y)", "y/x", "solve", variable="w"), "verified"),
    (st("2*x*(w*x-y)", "x/y", "solve", variable="w"), "contradicted"),
    (st("w**2+b", "(x+y)**2+b", "substitute", using={"w": "x+y"}), "verified"),
    (st("w**2", "x", "approximate"), "unverifiable"),
    (st("w**2", "x", "solve"), "unverifiable"),
])  # fmt: skip
def test_steps(step, want):
    assert check_step(step, S("w x y b")).status == want


def test_least_squares_solution():
    s = st("2*transpose(X)@(X@w-y) + 2*lam*w", "inv(transpose(X)@X + lam*eye(m))@transpose(X)@y", "solve", variable="w")
    assert check_step(s, ML).status == "numerically_checked"
    s.after = "inv(transpose(X)@X - lam*eye(m))@transpose(X)@y"
    assert check_step(s, ML).status == "contradicted"


def test_one_bad_step_fails_the_whole_path():
    good = [st("(a+b)**2", "(a+b)*(a+b)"), st("(a+b)*(a+b)", "a**2+2*a*b+b**2")]
    assert check_path(good, S("a b"))
    assert not check_path([good[0], st("(a+b)*(a+b)", "a**2+b**2")], S("a b"))
    assert not check_path([good[0], st("(b+a)*(a+b)", "a**2+2*a*b+b**2")], S("a b")), "gap between lines"


def test_worker_stops_slow_checks_and_recovers():
    c = Checker(timeout=0.01)
    try:
        assert c.run("claim", "integral", "exp(sin(x)*x**3)*log(x)", "x**x", S("x")).status == "unverifiable"
        c.timeout = 20
        assert c.run("claim", "identity", "x+x", "2*x", S("x")).status == "verified"
    finally:
        c.close()


def test_a_worker_that_cannot_start_is_reported_quickly():
    """A script read from stdin can't start worker processes on Windows. That used to wait 60 s for every check."""
    code = "from app.mathcheck.worker import Checker\nChecker().run('claim', 'identity', '1', '1', [])\n"
    r = subprocess.run([sys.executable, "-"], input=code, capture_output=True, text=True, timeout=50)
    assert r.returncode == 0 or "couldn't start" in r.stderr


def test_a_killed_worker_is_not_a_confirmation():
    c = Checker()
    assert c.run("claim", "identity", "1", "1", []).status == "verified"
    c._proc.kill()
    c._proc.join()
    c._proc.is_alive = lambda: True  # it died in the moment after we looked
    assert c.run("claim", "identity", "1", "1", []).status == "unverifiable"
    assert c.run("claim", "identity", "1", "1", []).status == "verified"
    c.close()
