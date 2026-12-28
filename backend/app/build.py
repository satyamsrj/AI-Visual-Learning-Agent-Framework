"""Turns drafts into a checked lesson. Hand-written and AI drafts take the same path."""

from typing import Literal

from pydantic import BaseModel, Field

from app import subtitles
from app.mathcheck.compile_js import NotPlottable, compile_checked, python_values
from app.mathcheck.expr import Expr, parse, symbol_table
from app.mathcheck.steps import CONFIRMED
from app.mathcheck.tex import name_tex, to_tex
from app.mathcheck.worker import Checker
from app.models import (
    CUES, Beat, Block, Claim, ClaimStatus, DescentStepper, Derivation, Lesson, MatchStatus, NumberLine, Operation,
    Probe, Slider, SourceRef, Step, StepDerivation, Symbol, TangentExplorer, Task, WorkedExample,
)  # fmt: skip


class JumpDraft(BaseModel):
    """A move from one line of the paper to another."""

    symbols: list[Symbol]
    conditions: list[str] = []
    before: str
    after: str
    operation: Operation
    variable: str | None = None
    using: dict[str, str] = {}


class StepDraft(BaseModel):
    after: str
    operation: Operation
    variable: str | None = None
    using: dict[str, str] = {}
    reason: str = Field(max_length=140)


class PathDraft(BaseModel):
    steps: list[StepDraft] = Field(min_length=1, max_length=6)
    example: dict[str, float] = {}


class BeatDraft(BaseModel):
    title: str = Field(max_length=60)
    block_id: str
    quote: str | None = None
    template: Literal["TangentExplorer", "DescentStepper", "StepDerivation"]


class NarrationDraft(BaseModel):
    narration: str
    simple_narration: str
    new_symbols: dict[str, str] = {}
    probe: Probe | None = None


class Functions:
    """The compiled JavaScript for one lesson."""

    def __init__(self):
        self.code: dict[str, str] = {}

    def add(self, name: str, e: Expr, args: list[str], ranges) -> str:
        self.code[name] = compile_checked(e, args, ranges)
        return name

    def module(self) -> str:
        return "".join(f"export const {k} = {v};\n" for k, v in self.code.items())


def default_checker():
    global _checker
    if _checker is None:
        _checker = Checker()
    return _checker


_checker: Checker | None = None


def expand(jump: JumpDraft, path: PathDraft, start: SourceRef, end: SourceRef) -> list[Step]:
    steps, before = [], jump.before
    for i, d in enumerate(path.steps):
        last = i == len(path.steps) - 1
        after = jump.after if last else d.after
        steps.append(Step(**d.model_dump(exclude={"after"}), before=before, after=after,
                          added_by_us=not last, source=end if last else None))  # fmt: skip
        before = after
    return steps


def label_path(steps: list[Step], symbols: list[Symbol], conditions: list[str], checker: Checker) -> bool:
    ok = True
    for i, s in enumerate(steps):
        r = checker.run("step", s, symbols, conditions)
        s.status, s.note = r.status, r.note
        ok = ok and r.status in CONFIRMED and (i == 0 or steps[i - 1].after == s.before)
    return ok


def build_derivation(id: str, jump: JumpDraft, path: PathDraft, start: SourceRef, end: SourceRef,
                     fns: Functions, checker: Checker) -> tuple[Derivation, ClaimStatus, str]:  # fmt: skip
    """Check the paper's own jump, then our filled-in lines. Hide our lines if any of them fails."""
    direct = Step(before=jump.before, after=jump.after, operation=jump.operation, variable=jump.variable,
                  using=jump.using, reason="As written in the paper", added_by_us=False, source=end)  # fmt: skip
    r = checker.run("step", direct, jump.symbols, jump.conditions)
    direct.status, direct.note = r.status, r.note
    steps = expand(jump, path, start, end)
    if not label_path(steps, jump.symbols, jump.conditions, checker):
        steps = [direct]
    table = symbol_table(jump.symbols)
    for s in steps:
        s.before_tex, s.after_tex = to_tex(parse(s.before, table)), to_tex(parse(s.after, table))
    d = Derivation(id=id, symbols=jump.symbols, conditions=jump.conditions, steps=steps)
    if path.example and all(not s.shape for s in jump.symbols):
        d.example = _example(d, path.example, table, fns)
    return d, r.status, r.note


def _example(d: Derivation, inputs: dict[str, float], table, fns: Functions) -> WorkedExample:
    args = sorted(inputs)
    ranges = {k: (min(v, 1) - 5, max(v, 1) + 5) for k, v in inputs.items()}
    results = []
    for i, text in enumerate([d.steps[0].before, *(s.after for s in d.steps)]):
        e = parse(text, table)
        line = NumberLine(tex=to_tex(e, slots=True))
        try:
            line.fn = fns.add(f"{d.id}_line{i}", e, args, ranges)
        except NotPlottable:
            pass  # the player says "No number example for this step"
        results.append(line)
    return WorkedExample(inputs=inputs, results=results)


def _nice_range(values: list[float]) -> tuple[float, float]:
    top = sorted(values)[int(len(values) * 0.9)]
    low = min(values)
    pad = (top - low) * 0.15 or 1
    return round(low - pad, 2), round(top + pad, 2)


def build_visual(beat: BeatDraft, id: str, jump: JumpDraft, status: ClaimStatus, start: dict[str, float],
                 fns: Functions):  # fmt: skip
    """A plot needs a confirmed slope of a number-valued curve. Anything else falls back to steps."""
    fallback = StepDerivation(derivation_id=f"{id}_steps")
    if beat.template == "StepDerivation" or jump.operation != "differentiate" or status not in CONFIRMED:
        return fallback, {}
    table = symbol_table(jump.symbols)
    x = jump.variable
    args = sorted(s.name for s in jump.symbols)
    if any(s.shape for s in jump.symbols) or set(args) - set(start):
        return fallback, {}
    f, g = parse(jump.before, table), parse(jump.after, table)
    lo = {s.name: 0.1 if s.assumption == "positive" else -10.0 for s in jump.symbols}
    box = {a: (max(lo[a], start[a] - 4), start[a] + 4) for a in args}
    try:
        fn, slope = fns.add(f"{id}_f", f, args, box), fns.add(f"{id}_slope", g, args, box)
    except NotPlottable:
        return fallback, {}
    grid = [box[x][0] + (box[x][1] - box[x][0]) * k / 60 for k in range(61)]
    ys = [v for v in python_values(f, args, [[t if a == x else start[a] for a in args] for t in grid]) if v is not None]
    here = [[start[a] for a in args]]
    facts = {"value_at_start": python_values(f, args, here)[0], "slope_at_start": python_values(g, args, here)[0]}
    common = dict(
        fn=fn, slope_fn=slope, args=args, x_symbol=x, x_label=name_tex(x), y_label=to_tex(f), x_range=box[x],
        y_range=_nice_range(ys), point=Slider(name=x, tex=name_tex(x), min=box[x][0], max=box[x][1], default=start[x]),
        sliders=[Slider(name=a, tex=name_tex(a), min=box[a][0], max=box[a][1], default=start[a]) for a in args if a != x][:3],
    )
    if beat.template == "DescentStepper":
        rate = 0.05
        facts["next_x"] = start[x] - rate * facts["slope_at_start"]
        return DescentStepper(**common, rate=Slider(name="rate", min=0.01, max=0.3, default=rate)), facts
    return TangentExplorer(**common), facts


class LessonBuilder:
    def __init__(self, id: str, title: str, blocks: list[Block], checker: Checker | None = None):
        self.lesson = Lesson(id=id, title=title, blocks=blocks, beats=[], claims=[], derivations=[])
        self.fns, self.checker = Functions(), checker or default_checker()
        self.by_id = {b.id: b for b in blocks}

    def prepare(self, beat: BeatDraft, jump: JumpDraft, path: PathDraft, match: MatchStatus):
        """Check the math and choose the visual. Returns what the narrator needs."""
        id = f"beat{len(self.lesson.beats) + 1}"
        src = SourceRef(block_id=beat.block_id, quote=beat.quote)
        if match == MatchStatus.disputed:
            beat = beat.model_copy(update={"template": "StepDerivation"})
        d, status, note = build_derivation(f"{id}_steps", jump, path, src, src, self.fns, self.checker)
        table = symbol_table(jump.symbols)
        kind = {"differentiate": "derivative", "integrate": "integral", "rewrite": "identity"}.get(jump.operation, "other")
        claim = Claim(id=f"{id}_claim", source=src, kind=kind, lhs=jump.before, rhs=jump.after, variable=jump.variable,
                      symbols=jump.symbols, conditions=jump.conditions, match=match, status=status, note=note)  # fmt: skip
        visual, facts = build_visual(beat, id, jump, status, path.example, self.fns)
        parse(jump.after, table)
        return id, src, beat, d, claim, visual, facts

    def add(self, prepared, text: NarrationDraft):
        id, src, beat, d, claim, visual, facts = prepared
        task = None
        if isinstance(visual, TangentExplorer) and visual.template == "TangentExplorer":
            slope = abs(facts["slope_at_start"])
            if slope > 0.5:
                task = Task(prompt="Your turn: move the point to where the slope is zero.", tolerance=min(0.3, slope / 5),
                            hint="If the slope is negative, move right. If it's positive, move left.",
                            done="The slope is zero here. The curve is flat, so this is a turning point.")  # fmt: skip
        self.lesson.claims.append(claim)
        self.lesson.derivations.append(d)
        self.lesson.beats.append(Beat(
            id=id, title=beat.title, source=src, visual=visual, claim_ids=[claim.id], derivation_id=d.id,
            narration=text.narration, simple_narration=text.simple_narration,
            subtitles=subtitles.make(text.narration, facts), simple_subtitles=subtitles.make(text.simple_narration, facts),
            new_symbols=text.new_symbols, probe=text.probe, task=task,
        ))  # fmt: skip


def narration_problems(d: NarrationDraft, template: str, facts: dict[str, float], start: dict[str, float], steps: int = 1) -> list[str]:
    given = {str(k) for k in range(4)} | {f"{v:g}" for v in start.values()}
    out = []
    for name, text in (("narration", d.narration), ("simple_narration", d.simple_narration)):
        out += [f"{name}: {p}" for p in subtitles.problems(text, set(facts), CUES[template], given)]
        if template == "StepDerivation":  # each line appears with the sentence that explains it
            per_sentence = [s.count("[[cue:next_step]]") for s in subtitles.sentences(text)]
            if sum(per_sentence) != steps or max(per_sentence) > 1:
                out.append(f"{name}: use [[cue:next_step]] exactly {steps} times, once per step, each in its own sentence.")
    same = lambda rx: set(rx.findall(d.narration)) == set(rx.findall(d.simple_narration))  # noqa: E731
    if not same(subtitles.FACT):
        out.append("Both versions must use the same facts.")
    return out


