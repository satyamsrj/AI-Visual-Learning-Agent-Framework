"""Paper in, checked lesson out. Plain functions, one after another."""

import json
from dataclasses import dataclass, field

from app.agents import agents as a
from app.build import JumpDraft, LessonBuilder
from app.importer.latex import to_blocks
from app.mathcheck.check import check_equal
from app.mathcheck.expr import ExprError, parse, symbol_table
from app.models import Block, MatchStatus
from app.mathcheck.steps import CONFIRMED


@dataclass
class Models:
    """Real model names, or test models."""

    planner: object = field(default_factory=lambda: a.model("PLANNER"))
    translator: object = field(default_factory=lambda: a.model("TRANSLATOR"))
    second_translator: object = field(default_factory=lambda: a.model("SECOND_TRANSLATOR"))
    step_filler: object = field(default_factory=lambda: a.model("STEP_FILLER"))
    narrator: object = field(default_factory=lambda: a.model("NARRATOR"))


def same_copy(x: JumpDraft, y: JumpDraft) -> bool:
    """Two copies match if they declare the same symbols and both lines are equal."""
    key = lambda j: {(s.name, tuple(s.shape)) for s in j.symbols}  # noqa: E731
    if key(x) != key(y) or (x.operation, x.variable) != (y.operation, y.variable):
        return False
    try:
        t = symbol_table(x.symbols)
        pairs = [(parse(p, t), parse(q, t)) for p, q in ((x.before, y.before), (x.after, y.after))]
        return all(p.text == q.text or check_equal(p, q).status in CONFIRMED for p, q in pairs)
    except ExprError:
        return False


def _context(blocks: list[Block], i: int, around: int = 4) -> str:
    return "\n".join(f"[{b.id}] {b.tex}" for b in blocks[max(0, i - around) : i + 2])


async def build_lesson(id: str, title: str, tex: str, models: Models | None = None):
    models = models or Models()
    problems: list[str] = []
    blocks = to_blocks(tex, problems)
    index = {b.id: i for i, b in enumerate(blocks)}
    builder, failures = LessonBuilder(id, title, blocks), [{"error": p} for p in problems]
    run = dict(usage_limits=a.LIMITS)
    plan = await a.planner.run(
        "\n".join(f"[{b.id}] ({b.kind}) {b.tex[:600]}" for b in blocks)[:60_000],
        model=models.planner, deps=a.PlanDeps({b.id: b for b in blocks}), **run,
    )  # fmt: skip
    for beat in plan.output.beats:
        try:
            ask = f"Copy the move that ends at [{beat.block_id}].\n\n{_context(blocks, index[beat.block_id])}"
            first = (await a.translator.run(ask, model=models.translator, **run)).output
            second = (await a.translator.run(ask, model=models.second_translator, **run)).output
            match = MatchStatus.ai_only if same_copy(first, second) else MatchStatus.disputed
            path = (await a.step_filler.run(
                first.model_dump_json(), model=models.step_filler, deps=a.PathDeps(first), **run)).output  # fmt: skip
            prepared = builder.prepare(beat, first, path, match)
            _, _, _, d, claim, visual, facts = prepared
            deps = a.NarrationDeps(visual.template, facts, path.example, len(d.steps))
            text = (await a.narrator.run(json.dumps({
                "title": beat.title, "template": visual.template, "cues": a.cues_for(visual.template),
                "facts": facts, "start_values": path.example, "status": claim.status,
                "steps": [{"to": s.after, "why": s.reason} for s in d.steps],
            }), model=models.narrator, deps=deps, **run)).output  # fmt: skip
            builder.add(prepared, text)
        except Exception as e:  # one failed beat never stops the others
            failures.append({"beat": beat.title, "block": beat.block_id, "error": f"{type(e).__name__}: {e}"[:400]})
    return builder.lesson, builder.fns.module(), failures
