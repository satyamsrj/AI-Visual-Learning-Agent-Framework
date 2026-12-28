"""Imports the collected papers and measures what survives. Writes results/import.json.

For each paper: did the import work, how many lines of display math in the source became equation blocks,
and how many of those can KaTeX draw without an error?
"""

import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from app.importer.latex import equation_rows, find_main, flatten, safe_extract, to_blocks

ROOT = Path(__file__).parents[1]
CACHE, OUT = ROOT / "research_cache", ROOT / "evals" / "results"
ENVS = r"equation|align|gather|multline|eqnarray|flalign|alignat|displaymath"
DISPLAY = re.compile(rf"\\begin\{{({ENVS})(\*?)\}}.*?\\end\{{\1\2\}}|\\\[.*?\\\]|(?<!\\)\$\$.*?\$\$", re.S)
KATEX = """
const katex = require('katex'), macros = require('./src/katex-macros.json');
const rows = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(rows.map((t) => { try { katex.renderToString(t, { displayMode: true, throwOnError: true, strict: false, maxExpand: 200, macros: { ...macros } }); return null; } catch (e) { return String(e.message).slice(0, 160); } })));
"""


def _plain(display: str) -> str:
    """One display equation without its outer $$, \\[ \\] or equation environment."""
    display = re.sub(r"^\$\$|\$\$$|^\\\[|\\\]$", "", display.strip())
    return re.sub(r"^\\begin\{(equation\*?|displaymath)\}|\\end\{(equation\*?|displaymath)\}$", "", display)


def _expand(tex: str) -> str:
    """The body, with shorthand such as \\be for \\begin{equation} written out, so those equations are counted too."""
    head, _, body = tex.partition("\\begin{document}")
    for name, full in re.findall(r"\\(?:newcommand\*?|renewcommand|def)\s*\{?(\\[A-Za-z]+)\}?\s*\{\s*(\\(?:begin|end)\s*\{[a-z]+\*?\})\s*\}", head):
        body = re.sub(re.escape(name) + r"(?![A-Za-z])", lambda _: re.sub(r"\s", "", full), body)
    return body


def read(source: Path, folder: Path) -> str:
    try:
        safe_extract(source, folder)
    except Exception as e:
        if type(e).__name__ != "ReadError":
            raise
        (folder / "main.tex").write_bytes(gzip.decompress(source.read_bytes()))  # a single gzipped file
    main = find_main(folder)
    return flatten(main, main.parent)


def main(name: str, result: str):
    papers, all_rows = json.loads((CACHE / f"{name}.json").read_text())["papers"], []
    for p in papers:
        started = time.time()
        with tempfile.TemporaryDirectory() as d:
            try:
                tex = read(CACHE / (p["id"].replace("/", "_") + ".src"), Path(d))
                body = _expand(tex)
                found = [m[0] for m in DISPLAY.finditer(body)]
                p["source_equations"], p["source_rows"] = len(found), sum(len(equation_rows(_plain(f))) for f in found)
                p["lost_sections"] = []
                blocks = to_blocks(tex, p["lost_sections"])
                rows = [b.tex for b in blocks if b.kind == "equation"]
                p |= {"ok": True, "blocks": len(blocks), "equation_rows": len(rows)}
                (CACHE / (p["id"].replace("/", "_") + ".json")).write_text(json.dumps([b.model_dump() for b in blocks]), encoding="utf-8")
                all_rows.append((p, rows))
            except Exception as e:
                p |= {"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
        p["seconds"] = round(time.time() - started, 1)
        print(p["id"], p.get("source_equations"), p.get("equation_rows"), p["seconds"], p.get("error", ""), flush=True)
    flat = [r for _, rows in all_rows for r in rows]
    run = subprocess.run(["node", "-e", KATEX], input=json.dumps(flat).encode(), capture_output=True, cwd=ROOT.parent / "frontend", check=True)
    errors = iter(json.loads(run.stdout))
    for p, rows in all_rows:
        bad = [e for e in (next(errors) for _ in rows) if e]
        p["drawn"] = len(rows) - len(bad)
        p["draw_errors"] = sorted(set(bad))[:8]
    ok = [p for p in papers if p["ok"]]
    code = (ROOT / "app" / "importer" / "latex.py").read_bytes().replace(b"\r\n", b"\n")
    total = {
        "importer_version": hashlib.sha256(code).hexdigest()[:12],
        "papers": len(papers), "imported": len(ok), "source_equations": sum(p.get("source_equations", 0) for p in papers),
        "source_rows": sum(p.get("source_rows", 0) for p in papers), "papers_with_lost_sections": sum(bool(p.get("lost_sections")) for p in ok),
        "equation_rows": sum(p["equation_rows"] for p in ok), "drawn": sum(p["drawn"] for p in ok),
    }  # fmt: skip
    OUT.mkdir(exist_ok=True)
    (OUT / f"{result}.json").write_text(json.dumps({"total": total, "papers": papers}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(total)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "papers", a[1] if len(a) > 1 else "import")
