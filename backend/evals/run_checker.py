"""Measures the checker on correct steps and on generated wrong steps. Writes results/<name>.json.

python -m evals.run_checker              the first set
python -m evals.run_checker held_out     steps written after the checker was last changed
"""

import hashlib
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import sympy as sp

from app.mathcheck.check import wrap
from app.mathcheck.expr import parse, substitute, symbol_table
from app.mathcheck.symbolic import NotSymbolic, to_sympy
from app.mathcheck.worker import Checker
from evals.mutate import mutants, oracle
from evals import held_out_steps, true_steps

OUT = Path(__file__).parent / "results"
SURE = {"verified", "numerically_checked"}
WORKERS = 4


def kind_of(symbols):
    return "vectors and matrices" if any(s.shape for s in symbols) else "numbers"


def sympy_only(step, symbols, conditions):
    """Baseline: simplify(before - after). Zero means right, anything else means wrong."""
    table = symbol_table(symbols)
    a, b = parse(step.before, table), parse(step.after, table)
    if step.operation == "differentiate":
        a = wrap("diff", a, step.variable)
    elif step.operation == "integrate":
        a, b = wrap("diff", b, step.variable), a
    elif step.operation == "solve":
        a, b = substitute(a, step.variable, b), parse("0", table)
    try:
        return "right" if sp.simplify((to_sympy(a) - to_sympy(b)).doit()) == 0 else "wrong"
    except NotSymbolic:
        return "can't check"




def checker_version() -> str:
    """A fingerprint of the files that decide a label, to show which version a result belongs to."""
    folder = Path(__file__).parents[1] / "app" / "mathcheck"
    files = [folder / f"{n}.py" for n in ("expr", "numeric", "symbolic", "check", "steps", "worker")]
    return hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in files)).hexdigest()[:12]


def main(name: str):
    started = time.time()
    steps = true_steps.load(held_out_steps.RAW if name == "held_out" else true_steps.RAW)
    items = [("correct", None, i, s, sym, c) for i, (s, sym, c) in enumerate(steps)]
    truth = Counter()
    for i, (s, sym, cond) in enumerate(steps):
        for k, (kind, text) in enumerate(mutants(s.after, sym)):
            verdict = oracle(s.after, text, sym, cond, i * 1000 + k)
            truth[verdict] += 1
            if verdict == "wrong":
                items.append(("wrong", kind, i, s.model_copy(update={"after": text}), sym, cond))
    made = time.time()

    checkers = [Checker(timeout=8) for _ in range(WORKERS)]

    def run(n):
        out = []
        for item in items[n::WORKERS]:
            t = time.time()
            r = checkers[n].run("step", item[3], item[4], item[5])
            out.append((item, r, time.time() - t))
        return out

    with ThreadPoolExecutor(WORKERS) as pool:
        rows = [x for part in pool.map(run, range(WORKERS)) for x in part]
    for c in checkers:
        c.close()
    checked = time.time()

    table, misses, doubts = {}, [], []
    for (truth_, kind, i, s, sym, _), r, _t in rows:
        table.setdefault(truth_, {}).setdefault(kind_of(sym), Counter())[r.status.value] += 1
        record = {"before": s.before, "after": s.after, "operation": s.operation, "kind": kind, "status": r.status.value, "note": r.note}
        if truth_ == "wrong" and r.status.value in SURE:
            misses.append(record)
        if (truth_ == "correct") != (r.status.value in SURE) and not (truth_ == "wrong" and r.status.value in SURE):
            if truth_ == "correct" or r.status.value == "unverifiable":
                doubts.append(record)
    times = sorted(t for *_, t in rows)
    base = Counter(sympy_only(*x) for x in steps)
    result = {
        "checker_version": checker_version(),
        "correct_steps": len(steps), "wrong_steps": sum(1 for x in items if x[0] == "wrong"),
        "generated": dict(truth), "labels": table,
        "wrong_by_kind": Counter(x[1] for x in items if x[0] == "wrong"),
        "wrong_shown_as_confirmed": misses, "not_decided": doubts,
        "sympy_only_on_correct_steps": base,
        "seconds_per_step": {"median": round(times[len(times) // 2], 3), "p95": round(times[int(len(times) * 0.95)], 3), "max": round(times[-1], 2)},
        "run_seconds": {"make": round(made - started, 1), "check": round(checked - made, 1)},
    }  # fmt: skip
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("not_decided",)}, indent=1, ensure_ascii=False)[:6000])
    print("NOT DECIDED", json.dumps(doubts, ensure_ascii=False, indent=0)[:3500])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "checker")
