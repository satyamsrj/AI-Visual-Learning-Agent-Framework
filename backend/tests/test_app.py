import json
import subprocess
import tarfile

import pytest
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from app import demo, subtitles
from app.build import LessonBuilder, PathDraft, StepDraft, narration_problems
from app.importer.latex import ImportError_, definitions, equation_rows, flatten, safe_extract, to_blocks
from app.mathcheck.expr import parse
from app.mathcheck.tex import to_tex
from app.models import MatchStatus, Symbol
from app.pipeline import Models, build_lesson
from evals import held_out_steps, true_steps

TEX = open("app/sample.tex", encoding="utf-8").read()


@pytest.fixture(scope="module")
def built():
    return demo.demo_lesson()


# --- import ---


def test_import_keeps_order_labels_and_macros():
    b = to_blocks(TEX)
    assert [x.label for x in b if x.kind == "equation"] == ["eq:loss", "eq:grad", "eq:update", "eq:sigmoid", "eq:matrix"]
    assert "\\loss" not in "".join(x.tex for x in b)
    assert [x.id for x in b] == [f"b{i:03d}" for i in range(len(b))]


def test_rows_split_only_at_the_top_level():
    rows = equation_rows(r"\begin{aligned} a &= \begin{pmatrix}1\\2\end{pmatrix} \label{q} \\[2pt] &= c \nonumber \end{aligned}")
    assert rows == [(r"a = \begin{pmatrix}1\\2\end{pmatrix}", "q"), ("= c", None)]


def test_paper_cannot_read_local_files(tmp_path):
    secret = tmp_path / "secret.tex"
    secret.write_text("TOPSECRET")
    p = secret.as_posix()
    for cmd in ("input", "include", "lstinputlisting", "verbatiminput", "subfile"):
        text = f"\\documentclass{{article}}\\begin{{document}}Hi \\{cmd}{{{p}}} there\\end{{document}}"
        assert "TOPSECRET" not in str(to_blocks(text)), cmd
    assert "TOPSECRET" not in str(to_blocks(f"\\documentclass{{article}}\\begin{{document}}\\input {p}\n\nx\\end{{document}}"))
    root = tmp_path / "paper"
    root.mkdir()
    (root / "main.tex").write_text(r"a \input{../secret} \input{part} b")
    (root / "part.tex").write_text("PART")
    text = flatten(root / "main.tex", root)
    assert "PART" in text and "TOPSECRET" not in text


def test_include_without_braces_and_own_style_files(tmp_path):
    (tmp_path / "main.tex").write_text(r"\documentclass{article}\usepackage{amsmath,sty/my}\begin{document}\input parts/one" + "\nAfter.\\end{document}")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "one.tex").write_text(r"First \[ \loss{w} = 1 \]")
    (tmp_path / "sty").mkdir()
    (tmp_path / "sty" / "my.sty").write_text("\\ProvidesPackage{my}\n\\newcommand{\\loss}[1]{L_{#1}}\n\\newcolumntype{C}[1]{>{x}p{#1}}\n\\def\\RR{\\mathbb{R}}")
    b = to_blocks(flatten(tmp_path / "main.tex", tmp_path))
    assert [x.tex for x in b] == ["First", "L_{w} = 1", "After."]


def test_files_that_include_each_other_are_stopped(tmp_path):
    names = [f"s{i}" for i in range(12)]
    every = "\\usepackage{" + ",".join(names) + "}"
    for n in names:
        (tmp_path / f"{n}.sty").write_text(every + f"\n\\newcommand{{\\{n.replace('s', 'q')}x}}{{1}}")
    (tmp_path / "main.tex").write_text(every + "\n\\input{main}\\input{big}")
    (tmp_path / "big.tex").write_text("ok")
    assert flatten(tmp_path / "main.tex", tmp_path).count("newcommand") == 12
    (tmp_path / "big.tex").write_text("\\input{b2}" * 3000)
    (tmp_path / "b2.tex").write_text("x" * 100_000)
    with pytest.raises(ImportError_):
        flatten(tmp_path / "main.tex", tmp_path)


def test_macros_that_use_themselves_are_left_out():
    tex = r"\renewcommand{\vec}[1]{\mathbf{\vec #1}} \newcommand{\vecs}{\vec{x}} \def\a#1{\b{#1}} \DeclareMathOperator*{\argmin}{arg\,min}"
    assert definitions(tex + r" \def\x{\y@z}").splitlines() == [r"\newcommand{\vecs}{\vec{x}}", r"\def\a#1{\b{#1}}", r"\DeclareMathOperator*{\argmin}{arg\,min}"]


def test_a_command_only_takes_its_own_file_name():
    b = to_blocks(r"\documentclass{article}\begin{document}\input{x}Kept words.\end{document}")
    assert b[0].tex == "Kept words."


def test_one_unreadable_section_does_not_lose_the_paper():
    text = (r"\documentclass{article}\newcommand{\loss}{L}\begin{document}\section{One}\[ \loss = 1 \]"
            r"\section{Broken}\begin{center} x \section{Three}\[ \loss = 3 \]\end{document}")  # fmt: skip
    problems = []
    b = to_blocks(text, problems)
    assert [x.tex for x in b if x.kind == "equation"] == ["L= 1", "L= 3"]
    assert len(problems) == 1 and "Broken" in problems[0]


def test_archive_cannot_escape(tmp_path):
    (tmp_path / "x").write_text("x")
    with tarfile.open(tmp_path / "a.tar", "w") as t:
        t.add(tmp_path / "x", arcname="../evil.tex")
    (tmp_path / "out").mkdir()
    with pytest.raises(tarfile.TarError):
        safe_extract(tmp_path / "a.tar", tmp_path / "out")
    assert not (tmp_path / "evil.tex").exists()


# --- lesson ---


def test_demo_labels(built):
    lesson, _ = built
    assert [c.status for c in lesson.claims] == ["verified"] * 4 + ["numerically_checked"]
    assert [b.visual.template for b in lesson.beats] == [
        "TangentExplorer", "StepDerivation", "DescentStepper", "StepDerivation", "StepDerivation"]  # fmt: skip
    assert all([s.added_by_us for s in d.steps] == [True, True, False] for d in lesson.derivations)


def test_calculated_numbers_reach_the_subtitles(built):
    text = " ".join(s.text for s in built[0].beats[0].subtitles)
    assert "the error is 16." in text and "slope here is −16." in text
    assert "moves w to 1.8." in " ".join(s.text for s in built[0].beats[2].subtitles)


def test_subtitle_rules(built):
    for b in built[0].beats:
        for s in b.subtitles + b.simple_subtitles:
            assert len(s.text.split()) <= 15 and s.end - s.start > 1.999 and "{{" not in s.text and "[[" not in s.text
    bad = subtitles.problems("The error is 16. [[cue:nope]] {{fact:zzz}} " + "word " * 16, {"a"}, ["go"], {"1"})
    assert len(bad) == 5


def test_one_wrong_line_hides_everything_we_added():
    blocks = to_blocks(TEX)
    path = PathDraft(steps=[StepDraft(after="w**2*x**2 - w*x*y + y**2", operation="rewrite", reason="wrong"), *demo.GRAD_PATH.steps[1:]])
    b = LessonBuilder("t", "t", blocks)
    beat = demo.BEATS[1][0].model_copy(update={"block_id": blocks[0].id})
    d = b.prepare(beat, demo.GRAD, path, MatchStatus.ai_only)[3]
    assert len(d.steps) == 1 and not d.steps[0].added_by_us and d.steps[0].status == "verified"


def test_wrong_or_disputed_claims_are_never_plotted():
    blocks = to_blocks(TEX)
    beat = demo.BEATS[0][0].model_copy(update={"block_id": blocks[0].id})
    wrong = demo.GRAD.model_copy(update={"after": "x*(w*x - y)"})
    *_, claim, visual, _ = LessonBuilder("t", "t", blocks).prepare(beat, wrong, demo.GRAD_PATH, MatchStatus.ai_only)
    assert claim.status == "contradicted" and visual.template == "StepDerivation"
    *_, visual, _ = LessonBuilder("t", "t", blocks).prepare(beat, demo.GRAD, demo.GRAD_PATH, MatchStatus.disputed)
    assert visual.template == "StepDerivation"


def test_each_step_needs_its_own_sentence():
    text = demo.BEATS[1][3]
    assert not narration_problems(text, "StepDerivation", {}, {}, 3)
    assert narration_problems(text, "StepDerivation", {}, {}, 2)
    both = text.model_copy(update={"narration": "[[cue:next_step]] One [[cue:next_step]] two. [[cue:next_step]] Three."})
    assert len(narration_problems(both, "StepDerivation", {}, {}, 3)) == 1


# --- agents, with fixed fake responses ---


def fake(*outputs):
    """A model that gives these outputs in turn, then repeats the last one."""
    left = list(outputs)

    def reply(_, info):
        out = left.pop(0) if len(left) > 1 else left[0]
        data = out if isinstance(out, dict) else json.loads(out.model_dump_json())
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, data)])

    return FunctionModel(reply)


def models(**change):
    ids = {b.label: b.id for b in to_blocks(TEX)}
    beat = demo.BEATS[0][0].model_copy(update={"block_id": ids["eq:grad"]})
    base = dict(planner=fake({"beats": [beat.model_dump()]}), translator=fake(demo.GRAD), second_translator=fake(demo.GRAD),
                step_filler=fake(demo.GRAD_PATH), narrator=fake(demo.BEATS[0][3]))  # fmt: skip
    return Models(**(base | change))


@pytest.mark.anyio
async def test_pipeline_builds_a_lesson():
    lesson, js, failures = await build_lesson("x", "X", TEX, models())
    assert not failures and lesson.beats[0].visual.template == "TangentExplorer" and "beat1_f" in js
    assert lesson.claims[0].match == "ai_only"


@pytest.mark.anyio
async def test_bad_outputs_are_retried():
    plan = {"beats": [{"title": "t", "block_id": "b999", "template": "StepDerivation"}]}
    ids = {b.label: b.id for b in to_blocks(TEX)}
    good = {"beats": [{"title": "t", "block_id": ids["eq:grad"], "template": "TangentExplorer"}]}
    unsafe = demo.GRAD.model_copy(update={"before": "__import__('os')"})
    typed = demo.BEATS[0][3].model_copy(update={"narration": "The error is 16."})
    lesson, _, failures = await build_lesson("x", "X", TEX, models(
        planner=fake(plan, good), translator=fake(unsafe, demo.GRAD), narrator=fake(typed, demo.BEATS[0][3])))  # fmt: skip
    assert not failures and len(lesson.beats) == 1


@pytest.mark.anyio
async def test_translators_that_disagree_are_disputed():
    other = demo.GRAD.model_copy(update={"after": "2*(w*x - y)"})
    step_text = demo.BEATS[1][3]
    lesson, _, failures = await build_lesson("x", "X", TEX, models(second_translator=fake(other), narrator=fake(step_text)))
    assert not failures and lesson.claims[0].match == "disputed" and lesson.beats[0].visual.template == "StepDerivation"


@pytest.mark.anyio
async def test_a_failed_beat_is_reported_not_hidden():
    unsafe = demo.GRAD.model_copy(update={"before": "open('f')"})
    lesson, _, failures = await build_lesson("x", "X", TEX, models(translator=fake(unsafe)))
    assert not lesson.beats and len(failures) == 1


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.sqlite"))
    from fastapi.testclient import TestClient

    from app import main

    monkeypatch.setattr(main, "store", main.Store(tmp_path / "t.sqlite"))
    for k in ("DEFAULT_MODEL", "PLANNER_MODEL"):
        monkeypatch.delenv(k, raising=False)
    with TestClient(main.app) as c:
        assert c.get("/api/lessons").json()[0]["id"] == "demo"
        assert "export const beat1_f" in c.get("/api/lessons/demo/functions.js").text
        assert c.get("/api/lessons/none").status_code == 404
        assert c.post("/api/lessons", json={"title": "x", "tex": TEX}).status_code == 503
        body = {"lesson_id": "demo", "target_id": "beat1", "problem": "wrong_math", "comment": "x", "confirmed": True}
        assert c.post("/api/corrections", json=body).status_code == 201
        assert c.get("/api/corrections").json()[0]["confirmed"] is False


# --- LaTeX printing ---

ML = [Symbol(name="X", shape=["n", "m"]), Symbol(name="A", shape=["m", "m"]), Symbol(name="w", shape=["m"]), Symbol(name="y", shape=["n"])]


@pytest.mark.parametrize(("text", "tex"), [
    ("w @ A @ w", r"w^\top A w"),
    ("w @ transpose(X) @ X @ w", r"w^\top X^\top X w"),
    ("y @ X", r"X^\top y"),
    ("y @ transpose(X @ A) ", None),
    ("w @ transpose(X)", r"X w"),
    ("transpose(transpose(X))", "X"),
    ("(X @ w - y) @ (X @ w - y)", r"\left(X w - y\right)^\top \left(X w - y\right)"),
    ("(X @ w) @ y", r"\left(X w\right)^\top y"),
])  # fmt: skip
def test_matrix_products_are_printed_correctly(text, tex):
    if tex is None:
        with pytest.raises(ValueError):
            parse(text, ML)
    else:
        assert to_tex(parse(text, ML)) == tex


def test_katex_can_draw_every_line_we_print(built):
    lines = [t for d in built[0].derivations for s in d.steps for t in (s.before_tex, s.after_tex)]
    for raw in (true_steps.RAW, held_out_steps.RAW):
        for step, symbols, _ in true_steps.load(raw):
            lines += [to_tex(parse(t, symbols)) for t in (step.before, step.after)]
    code = "const k=require('katex');for(const t of JSON.parse(require('fs').readFileSync(0,'utf8')))k.renderToString(t,{throwOnError:true})"
    r = subprocess.run(["node", "-e", code], input=json.dumps(lines).encode(), capture_output=True, cwd="../frontend")
    assert r.returncode == 0, r.stderr.decode()[-600:]
