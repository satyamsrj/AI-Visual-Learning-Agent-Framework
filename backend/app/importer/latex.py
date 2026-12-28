"""LaTeX to numbered blocks, using Pandoc."""

import json
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from app.models import Block

MAX_BYTES = 20_000_000
INCLUDE = re.compile(r"\\(?:input|include|subfile)\b\s*(?:\{([^}]+)\}|([^\s{}\\]+))")
PACKAGE = re.compile(r"\\usepackage\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
# Pandoc can read local files for these, so uploaded text must never reach it with them in place.
READS_FILES = re.compile(
    r"\\(?:input|include|subfile|import|subimport|verbatiminput|VerbatimInput|lstinputlisting|inputminted|usepackage"
    r"|RequirePackage|bibliography|addbibresource|includestandalone)\b\s*(?:\[[^\]]*\])?\s*(?:(?:\{[^}]*\}\s*)+|[^\s{}\\]+)?"
)
# Lessons never show figures or tables, and these are what Pandoc most often fails on.
NOT_SHOWN = re.compile(r"\\begin\{(tikzpicture|figure\*?|wrapfigure|table\*?|algorithm\*?|algorithmic|lstlisting)\}.*?\\end\{\1\}", re.S)
DEFINES = re.compile(r"\\(?:(?:re)?newcommand|providecommand|DeclareMathOperator|newtheorem|def)(?![A-Za-z])\*?")
SECTION = re.compile(r"(?=\\(?:chapter|section)\*?\s*[\[{])")
ROWS = re.compile(r"\\begin\{(aligned|align\*?|split|gathered|gather\*?|eqnarray\*?|multlined)\}")


class ImportError_(ValueError):
    pass


def safe_extract(archive: Path, target: Path) -> None:
    with tarfile.open(archive) as t:
        if sum(m.size for m in t.getmembers()) > MAX_BYTES * 5:
            raise ImportError_("archive too large")
        t.extractall(target, filter="data")  # refuses links and paths that leave the folder


def flatten(main: Path, root: Path, open_files: tuple[Path, ...] = (), used: dict | None = None) -> str:
    """The paper as one text. Files that include themselves, or that grow without limit, are stopped."""
    used = used if used is not None else {"bytes": 0, "styles": set()}
    open_files += (main.resolve(),)
    text = main.read_text(encoding="utf-8", errors="replace")
    used["bytes"] += len(text)
    if used["bytes"] > MAX_BYTES:
        raise ImportError_("paper too large")
    text = re.sub(r"(?<!\\)%.*", "", text)

    def inside(name: str, suffix: str) -> Path | None:
        for p in (root / name.strip(), root / (name.strip() + suffix)):
            if p.is_file() and p.resolve().is_relative_to(root.resolve()) and p.resolve() not in open_files:
                return p
        return None

    def put(m: re.Match) -> str:
        p = inside(m[1] or m[2], ".tex")
        return flatten(p, root, open_files, used) if p else ""

    def package(m: re.Match) -> str:
        """The paper's own style files often define its symbols."""
        out = []
        for name in m[1].split(","):
            p = inside(name, ".sty")
            if p and p.resolve() not in used["styles"]:
                used["styles"].add(p.resolve())
                out.append(definitions(flatten(p, root, open_files, used)))
        return "\n".join(out)

    return PACKAGE.sub(package, INCLUDE.sub(put, text))


def definitions(tex: str) -> str:
    """Only the macro definitions, such as \\newcommand{\\loss}{L}."""
    out = []
    for m in DEFINES.finditer(tex):
        groups = 1 if m[0].startswith("\\def") else 2
        i, bare = m.end(), re.match(r"\s*\\(?:[A-Za-z@]+|.)[^{\[\n]*", tex[m.end() :])
        if bare:
            i, groups = i + bare.end(), 1
        while groups and i < len(tex):
            if tex[i] == "{":
                end = _close(tex, i)
                if end is None:
                    break
                i, groups = end, groups - 1
            elif tex[i] == "[":
                end = tex.find("]", i)
                if end < 0:
                    break
                i = end + 1
            elif tex[i].isspace():
                i += 1
            else:
                break
        text = tex[m.start() : i]
        name = re.search(r"\\(?:[A-Za-z@]+|.)", tex[m.end() : i])
        # A macro that uses itself would make Pandoc run forever. Names with @ are LaTeX internals it can't read.
        if not groups and name and "@" not in text and len(re.findall(re.escape(name[0]) + r"(?![A-Za-z@])", text)) == 1:
            out.append(text)
    return "\n".join(out)


def _close(tex: str, start: int) -> int | None:
    """The position after the bracket that closes the one at start."""
    depth, i = 0, start
    while i < len(tex):
        if tex[i] == "\\":
            i += 2
            continue
        depth += {"{": 1, "}": -1}.get(tex[i], 0)
        i += 1
        if not depth:
            return i
    return None


def find_main(root: Path) -> Path:
    files = [p for p in root.rglob("*.tex") if "\\documentclass" in p.read_text(encoding="utf-8", errors="replace")]
    if not files:
        raise ImportError_("no main .tex file found")
    return max(files, key=lambda p: (p.stem.lower() in ("main", "paper", "ms"), p.stat().st_size))


def _split_rows(tex: str) -> list[str]:
    """Split on \\\\ only outside braces and nested environments."""
    rows, cur, braces, envs, i = [], "", 0, 0, 0
    while i < len(tex):
        if tex.startswith("\\begin{", i):
            envs += 1
        elif tex.startswith("\\end{", i):
            envs -= 1
        if tex.startswith("\\\\", i) and not braces and not envs:
            rows.append(cur)
            cur, i = "", i + 2
            if m := re.match(r"\*?\s*\[[^\]]*\]", tex[i:]):
                i += m.end()
            continue
        if tex[i] == "\\" and i + 1 < len(tex):
            cur, i = cur + tex[i : i + 2], i + 2
            continue
        braces += {"{": 1, "}": -1}.get(tex[i], 0)
        cur, i = cur + tex[i], i + 1
    return [r for r in [*rows, cur] if r.strip()]


def equation_rows(tex: str) -> list[tuple[str, str | None]]:
    tex = tex.strip()
    if m := ROWS.match(tex):
        end = tex.rfind(f"\\end{{{m[1]}}}")
        rows = _split_rows(tex[m.end() : end if end > 0 else None])
    else:
        rows = [tex]
    out = []
    for r in rows:
        label = re.search(r"\\label\{([^}]*)\}", r)
        r = re.sub(r"\\label\{[^}]*\}|\\nonumber\b|\\notag\b|(?<!\\)&", " ", r)
        if r := re.sub(r"\s+", " ", r).strip():
            out.append((r, label[1] if label else None))
    return out


def _inline(items: list) -> list[tuple[str, str]]:
    """Text and display equations, in order."""
    out: list[tuple[str, str]] = [("text", "")]

    def add(s: str):
        if out[-1][0] == "text":
            out[-1] = ("text", out[-1][1] + s)
        else:
            out.append(("text", s))

    def walk(xs):
        for x in xs:
            t, c = x["t"], x.get("c")
            if t == "Str":
                add(c)
            elif t in ("Space", "SoftBreak", "LineBreak"):
                add(" ")
            elif t == "Math":
                out.append(("equation", c[1])) if c[0]["t"] == "DisplayMath" else add(f"${c[1]}$")
            elif t == "Code":
                add(c[1])
            elif t == "Quoted":
                add('"'); walk(c[1]); add('"')  # noqa: E702
            elif t in ("Link", "Span", "Cite"):
                walk(c[1])
            elif t in ("Emph", "Strong", "SmallCaps", "Underline", "Superscript", "Subscript", "Strikeout"):
                walk(c)

    walk(items)
    return out


def _pandoc(tex: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as empty:
        try:
            run = subprocess.run(
                ["pandoc", "-f", "latex", "-t", "json"], input=tex.encode(), capture_output=True, timeout=20, cwd=empty
            )
        except subprocess.TimeoutExpired as e:
            raise ImportError_("Pandoc took too long to read this file.") from e
    if run.returncode:
        message = run.stderr.decode(errors="replace")
        raise ImportError_("Pandoc couldn't read it: " + " ".join(message[max(message.find("Error at"), 0) :].split())[:200])
    return json.loads(run.stdout)["blocks"]


def _parse(tex: str, problems: list[str]) -> list[dict]:
    """The whole paper at once if Pandoc can read it, then without figures, then section by section."""
    simpler = NOT_SHOWN.sub("", tex)
    for text in (tex, simpler):
        try:
            return _pandoc(text)
        except ImportError_ as e:
            error = e
    head, found, body = simpler.partition("\\begin{document}")
    if not found:
        raise error
    macros, out, read = definitions(head), [], 0
    for part in SECTION.split(body.partition("\\end{document}")[0]):
        if not part.strip():
            continue
        try:
            out += _pandoc(f"{macros}\n\n{part}")
            read += 1
        except ImportError_ as e:
            title = re.search(r"\{([^{}]*)\}", part)
            problems.append(f"Couldn't read the section {title[1] if title else '(untitled)'!r}. {e}"[:300])
    if not read:
        raise ImportError_("Pandoc couldn't read any section of this file. " + problems[0])
    return out


def to_blocks(tex: str, problems: list[str] | None = None) -> list[Block]:
    """Sections that can't be read are left out and described in problems."""
    if len(tex) > MAX_BYTES:
        raise ImportError_("file too large")
    parsed = _parse(READS_FILES.sub(" ", tex), problems if problems is not None else [])
    blocks: list[Block] = []

    def new(kind, text, label=None):
        blocks.append(Block(id=f"b{len(blocks):03d}", kind=kind, tex=text, label=label))

    def inline(items):
        for kind, text in _inline(items):
            if kind == "equation":
                for row, label in equation_rows(text):
                    new("equation", row, label)
            elif text.strip():
                new("paragraph", re.sub(r"\s+", " ", text).strip())

    def walk(bs):
        for b in bs:
            t, c = b["t"], b.get("c")
            if t == "Header":
                new("heading", "".join(x for _, x in _inline(c[2])).strip(), c[1][0] or None)
            elif t in ("Para", "Plain"):
                inline(c)
            elif t == "BlockQuote":
                walk(c)
            elif t == "Div":
                walk(c[1])
            elif t == "BulletList":
                for item in c:
                    walk(item)
            elif t == "OrderedList":
                for item in c[1]:
                    walk(item)

    walk(parsed)
    return blocks
