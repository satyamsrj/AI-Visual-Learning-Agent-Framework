"""57 random display lines with an = sign (3 per paper) from the first paper set. What are they, and can we check them?

An AI (Claude) read each line with the text before it, sorted it, and translated the claims our language can hold.
No person has checked the sorting or the translations. The sample is made by sample(), with a fixed seed.

define   a definition, a model, a condition or a goal: there is nothing to prove
outside  a claim, but it needs something we don't have (named after the colon)
part     part of the claim is translated and checked (what is left out is named)
full     the whole claim is translated and checked
"""

import json
import random
from collections import Counter
from pathlib import Path

from app.mathcheck.worker import Checker
from evals.run_checker import checker_version
from evals.true_steps import load

ROOT = Path(__file__).parents[1]
CACHE = ROOT / "research_cache"

LABELS = """
0 part: the infinity norm and the inequality
1 outside: value functions
2 full
3 define
4 define
5 full
6 define
7 define
8 full
9 define
10 outside: integrals over a manifold
11 define
12 define
13 define
14 full
15 outside: probability rules
16 full
17 outside: sums over sets
18 outside: integrals with a general measure
19 outside: an inequality
20 outside: sums over sets
21 define
22 define
23 define
24 outside: expectations
25 part: the entry with the digamma function
26 outside: expectations
27 define
28 define
29 define
30 define
31 define
32 define
33 outside: probability rules
34 define
35 define
36 define
37 define
38 define
39 define
40 outside: integrals over matrices
41 outside: expectations
42 define
43 define
44 define
45 define
46 define
47 define
48 define
49 define
50 full
51 define
52 outside: general functions
53 define
54 outside: integrals to infinity
55 part: the expectation, which is the same on both sides
56 outside: integrals to infinity
"""

STEPS = {
    0: ["(r+g*(A@u))-(r+g*(A@v)) | g*(A@(u-v)) | rewrite | A[n,n] r[n] u[n] v[n] g"],
    2: ["sum(i,1,t,(g*l)**(t-i)*y[i]) | g*l*sum(i,1,t-1,(g*l)**(t-1-i)*y[i])+y[t] | rewrite | y[t] g l"],
    5: ["(1-b0)*sqrt(a)/(1-b)*x+sqrt(b0)*c/(1-b)*((x-sqrt(1-b)*e)/sqrt(b)) | (1-b0)*sqrt(a)/(1-b)*x+sqrt(b0)*c/(1-b)*(1/sqrt(b)*(x-sqrt(1-b)*e)) | rewrite | a+ b+ b0+ c+ x e | b < 1 ; b0 < 1"],
    8: ["(y-X@t)@(y-X@t) | -2*transpose(X)@(y-X@t) | differentiate:t | X[n,m] y[n] t[m]"],
    14: ["-log(1/Z*exp(Q))+C | -Q+log(Z)+C | rewrite | Q C Z+"],
    16: ["k/p-n | k/n | solve:p | k+ n+ p+"],
    25: [
        "-log(s)/2-(m-u)**2/(2*s) | (m-u)/s | differentiate:u | m u s+",
        "-log(s)/2-(m-u)**2/(2*s) | -1/(2*s)+(m-u)**2/(2*s**2) | differentiate:s | m u s+",
        "a*log(b)-(a+1)*log(v)-b/v | a/b-1/v | differentiate:b | a+ b+ v+",
    ],
    50: ["min(a,b) | (a+b)/2-abs(a-b)/2 | rewrite | a b"],
    55: ["-(-log(1/sqrt(6))-1/2+(1/6+m**2)/2)-log(2*pi) | -log(2*sqrt(6)*pi)+5/12-m**2/2 | rewrite | m"],
}  # fmt: skip


def sample() -> list[dict]:
    rng, out = random.Random(2026), []
    for p in json.loads((CACHE / "papers.json").read_text())["papers"]:
        b = json.loads((CACHE / f"{p['id']}.json").read_text(encoding="utf-8"))
        rows = [x for x in b if x["kind"] == "equation" and "=" in x["tex"]]
        for i in sorted(rng.sample(range(len(rows)), min(3, len(rows)))):
            out.append({"paper": p["id"], "block": rows[i]["id"], "tex": rows[i]["tex"]})
    return out


def main():
    picked, checker = json.loads((CACHE / "sampled_equations.json").read_text(encoding="utf-8")), Checker(timeout=8)
    again = sample()
    assert [(e["paper"], e["tex"]) for e in picked] == [(e["paper"], e["tex"]) for e in again], "the sample changed"
    rows, counts, results = [], Counter(), Counter()
    for line in LABELS.strip().splitlines():
        n, _, text = line.partition(" ")
        label, _, why = text.partition(": ")
        e = picked[int(n)]
        counts[label] += 1
        checks = []
        for raw in STEPS.get(int(n), []):
            [(step, symbols, conditions)] = load(raw)
            r = checker.run("step", step, symbols, conditions)
            results[r.status.value] += 1
            checks.append({"step": raw, "status": r.status.value, "note": r.note})
        assert bool(checks) == (label in ("full", "part")), n
        rows.append({"paper": e["paper"], "block": e["block"], "tex": e["tex"][:300], "label": label, "why": why, "checks": checks})
    checker.close()
    assert len(rows) == len(picked)
    out = {"checker_version": checker_version(), "lines": len(rows), "labels": counts, "check_results": results, "rows": rows}
    (ROOT / "evals" / "results" / "real_equations.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print({k: v for k, v in out.items() if k != "rows"})
    print([(r["why"], c["status"], c["note"]) for r in rows for c in r["checks"]])


if __name__ == "__main__":
    main()
