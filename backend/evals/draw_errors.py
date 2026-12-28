"""Counts why equation lines of the unseen papers couldn't be drawn. Writes results/draw_errors.json."""

import json
import re
import subprocess
from collections import Counter

from evals.run_import import CACHE, KATEX, OUT, ROOT


def main():
    rows = []
    for p in json.loads((CACHE / "papers_unseen.json").read_text(encoding="utf-8"))["papers"]:
        blocks = json.loads((CACHE / f"{p['id'].replace('/', '_')}.json").read_text(encoding="utf-8"))
        rows += [(p["id"], b["tex"]) for b in blocks if b["kind"] == "equation"]
    run = subprocess.run(["node", "-e", KATEX], input=json.dumps([t for _, t in rows]).encode(), capture_output=True, cwd=ROOT.parent / "frontend", check=True)
    kinds, papers = Counter(), Counter()
    for (paper, _), e in zip(rows, json.loads(run.stdout)):
        if e:
            kinds[re.sub(r" at position.*", "", e.replace("KaTeX parse error: ", ""), flags=re.S)[:80]] += 1
            papers[paper] += 1
    out = {"lines": len(rows), "failed": sum(kinds.values()), "kinds": kinds.most_common(), "papers": papers.most_common()}
    (OUT / "draw_errors.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
