"""A hand-written lesson about app/sample.tex. It takes the same path as AI drafts."""

from pathlib import Path

from app.build import BeatDraft, JumpDraft, LessonBuilder, NarrationDraft, PathDraft, StepDraft, narration_problems
from app.importer.latex import to_blocks
from app.models import MatchStatus, Probe, Symbol

N = lambda *names: [Symbol(name=n) for n in names]  # noqa: E731
GRAD = JumpDraft(symbols=N("w", "x", "y"), before="(w*x - y)**2", after="2*x*(w*x - y)", operation="differentiate", variable="w")
START = {"w": 1.0, "x": 2.0, "y": 6.0}
GRAD_PATH = PathDraft(example=START, steps=[
    StepDraft(after="w**2*x**2 - 2*w*x*y + y**2", operation="rewrite", reason="Expand the square"),
    StepDraft(after="2*w*x**2 - 2*x*y", operation="differentiate", variable="w", reason="Take the slope of each part with respect to w"),
    StepDraft(after="2*x*(w*x - y)", operation="rewrite", reason="Take out the common factor 2x"),
])  # fmt: skip
XWY = [Symbol(name="X", shape=["n", "m"]), Symbol(name="w", shape=["m"]), Symbol(name="y", shape=["n"])]

BEATS = [
    (
        BeatDraft(title="How wrong is the model?", block_id="eq:grad", template="TangentExplorer"), GRAD, GRAD_PATH,
        NarrationDraft(
            narration="[[cue:show_curve]] This curve shows how wrong the model is. The letter w is the weight we can change. "
            "[[cue:show_point]] We start at w = 1, where the error is {{fact:value_at_start}}. "
            "[[cue:show_tangent]] The slope here is {{fact:slope_at_start}}. A negative slope means a bigger w lowers the error.",
            simple_narration="[[cue:show_curve]] Higher on this curve means a bigger mistake. We can move w to make it smaller. "
            "[[cue:show_point]] We begin at w = 1. The mistake is {{fact:value_at_start}}. "
            "[[cue:show_tangent]] The line tilts down. Its slope is {{fact:slope_at_start}}. So move right to go down.",
            new_symbols={"w": "the weight we can change", "x": "the input", "y": "the correct answer"},
            probe=Probe(question="Which way should w move to lower the error?", choices=["Left", "Right"], answer_index=1,
                        explanation="The curve goes down to the right of the starting point."),
        ),
    ),
    (
        BeatDraft(title="Where does that slope come from?", block_id="eq:grad", template="StepDerivation"), GRAD, GRAD_PATH,
        NarrationDraft(
            narration="The paper jumps straight to the answer. We put back the steps it skipped. "
            "[[cue:next_step]] First we expand the square. [[cue:next_step]] Then we take the slope of each part. "
            "[[cue:next_step]] Last, we take out the common factor.",
            simple_narration="The paper skipped some algebra. We put it back, one line at a time. "
            "[[cue:next_step]] Multiply out the bracket. [[cue:next_step]] Find the slope of each piece. [[cue:next_step]] Then tidy up.",
        ),
    ),
    (
        BeatDraft(title="Walking downhill", block_id="eq:update", template="DescentStepper"), GRAD, GRAD_PATH,
        NarrationDraft(
            narration="[[cue:show_curve]] This is the same error curve. [[cue:show_point]] We start at w = 1. "
            "[[cue:take_step]] One step against the slope moves w to {{fact:next_x}}. "
            "The learning rate sets how big each step is.",
            simple_narration="[[cue:show_curve]] Think of the curve as a valley. [[cue:show_point]] We stand at w = 1. "
            "[[cue:take_step]] One step downhill takes us to {{fact:next_x}}. The learning rate is our step size.",
            new_symbols={"\\eta": "the learning rate, or step size"},
        ),
    ),
    (
        BeatDraft(title="The slope of the sigmoid", block_id="eq:sigmoid", template="StepDerivation"),
        JumpDraft(symbols=N("z"), before="1/(1 + exp(-z))", after="1/(1 + exp(-z)) * (1 - 1/(1 + exp(-z)))",
                  operation="differentiate", variable="z"),
        PathDraft(example={"z": 0.0}, steps=[
            StepDraft(after="exp(-z)/(1 + exp(-z))**2", operation="differentiate", variable="z", reason="Use the chain rule"),
            StepDraft(after="1/(1 + exp(-z)) * (exp(-z)/(1 + exp(-z)))", operation="rewrite", reason="Split into two fractions"),
            StepDraft(after="1/(1 + exp(-z)) * (1 - 1/(1 + exp(-z)))", operation="rewrite",
                      reason="The second fraction is one minus the sigmoid"),
        ]),
        NarrationDraft(
            narration="The sigmoid turns any number z into a value between 0 and 1. "
            "[[cue:next_step]] The chain rule gives its slope. [[cue:next_step]] Now split that into two fractions. "
            "[[cue:next_step]] The second fraction is one minus the sigmoid.",
            simple_narration="The sigmoid squashes any number to between 0 and 1. [[cue:next_step]] First we find its slope. "
            "[[cue:next_step]] Then we split it into two parts. [[cue:next_step]] The sigmoid appears again.",
            new_symbols={"z": "any number", "\\sigma": "the sigmoid function"},
        ),
    ),
    (
        BeatDraft(title="Many weights at once", block_id="eq:matrix", template="StepDerivation"),
        JumpDraft(symbols=XWY, before="(X @ w - y) @ (X @ w - y)", after="2*transpose(X) @ (X @ w - y)",
                  operation="differentiate", variable="w"),
        PathDraft(steps=[
            StepDraft(after="w @ transpose(X) @ X @ w - 2*y @ X @ w + y @ y", operation="rewrite", reason="Multiply out the product"),
            StepDraft(after="2*transpose(X) @ X @ w - 2*transpose(X) @ y", operation="differentiate", variable="w",
                      reason="Take the gradient of each part"),
            StepDraft(after="2*transpose(X) @ (X @ w - y)", operation="rewrite", reason="Take out the common factor"),
        ]),
        NarrationDraft(
            narration="Now w holds many weights, and X holds all the inputs. [[cue:next_step]] We multiply out the product. "
            "[[cue:next_step]] We take the gradient of each part. [[cue:next_step]] Then we take out the common factor. "
            "We tested these lines on random matrices. That is strong evidence, but not a proof.",
            simple_narration="Now there are many weights, not one. [[cue:next_step]] Multiply everything out. "
            "[[cue:next_step]] Find the slope of each piece. [[cue:next_step]] Then tidy up. "
            "We tried them on random tables of numbers. They matched every time, but that isn't a proof.",
            new_symbols={"X": "a table with one row per example", "\\top": "transpose: swap rows and columns"},
        ),
    ),
]  # fmt: skip


def demo_lesson(checker=None):
    blocks = to_blocks((Path(__file__).parent / "sample.tex").read_text(encoding="utf-8"))
    ids = {b.label: b.id for b in blocks if b.label}
    builder = LessonBuilder("demo", "Why gradient descent works", blocks, checker)
    for beat, jump, path, text in BEATS:
        beat = beat.model_copy(update={"block_id": ids[beat.block_id]})
        p = builder.prepare(beat, jump, path, MatchStatus.ai_only)
        if bad := narration_problems(text, p[5].template, p[6], path.example, len(p[3].steps)):
            raise ValueError(bad)
        builder.add(p, text)
    return builder.lesson, builder.fns.module()
