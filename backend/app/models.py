"""Shared contracts. The TypeScript types are generated from these models."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel as PydanticModel
from pydantic import ConfigDict, Field


class BaseModel(PydanticModel):
    # Output always includes every field, so the generated TypeScript types aren't optional.
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class ClaimStatus(StrEnum):
    definition = "definition"
    verified = "verified"
    numerically_checked = "numerically_checked"
    unverifiable = "unverifiable"
    contradicted = "contradicted"


class MatchStatus(StrEnum):
    human_confirmed = "human_confirmed"
    ai_only = "ai_only"
    disputed = "disputed"


class Block(BaseModel):
    id: str
    kind: Literal["heading", "paragraph", "equation"]
    tex: str
    label: str | None = None


class SourceRef(BaseModel):
    block_id: str
    quote: str | None = None


class Symbol(BaseModel):
    name: str
    shape: list[str] = Field(default=[], description='[] number, ["n"] vector, ["n","m"] matrix')
    assumption: Literal["real", "positive", "integer", "symmetric", "posdef", "orthogonal"] = "real"


ClaimKind = Literal["definition", "identity", "derivative", "integral", "other"]
Operation = Literal["rewrite", "substitute", "differentiate", "integrate", "solve", "approximate"]


class Claim(BaseModel):
    id: str
    source: SourceRef
    kind: ClaimKind
    lhs: str
    rhs: str
    variable: str | None = None
    symbols: list[Symbol]
    conditions: list[str] = []
    match: MatchStatus = MatchStatus.ai_only
    status: ClaimStatus = ClaimStatus.unverifiable
    note: str | None = None


class Step(BaseModel):
    before: str
    after: str
    operation: Operation
    variable: str | None = None
    using: dict[str, str] = Field(default={}, description="symbol -> expression, for substitute")
    reason: str = Field(max_length=140)
    added_by_us: bool
    source: SourceRef | None = None
    status: ClaimStatus = ClaimStatus.unverifiable
    note: str | None = None
    before_tex: str = ""
    after_tex: str = ""


class NumberLine(BaseModel):
    """One line of the "Show with numbers" view. Filled in by code only."""

    tex: str
    fn: str | None = None


class WorkedExample(BaseModel):
    inputs: dict[str, float]
    results: list[NumberLine] = []


class Derivation(BaseModel):
    id: str
    symbols: list[Symbol]
    conditions: list[str] = []
    steps: list[Step]
    example: WorkedExample | None = None


class Slider(BaseModel):
    name: str
    tex: str = Field(default="", description="how the name is drawn, such as \\lambda")
    min: float
    max: float
    default: float


class TangentExplorer(BaseModel):
    template: Literal["TangentExplorer"] = "TangentExplorer"
    fn: str = Field(description="name of the compiled curve function")
    slope_fn: str = Field(description="name of the compiled slope function")
    args: list[str] = Field(description="argument order of both functions")
    x_symbol: str
    x_label: str
    y_label: str
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    point: Slider
    sliders: list[Slider] = Field(default=[], max_length=3)


class DescentStepper(TangentExplorer):
    template: Literal["DescentStepper"] = "DescentStepper"  # type: ignore[assignment]
    rate: Slider
    max_steps: int = 20


class StepDerivation(BaseModel):
    template: Literal["StepDerivation"] = "StepDerivation"
    derivation_id: str


Visual = Annotated[TangentExplorer | DescentStepper | StepDerivation, Field(discriminator="template")]

CUES: dict[str, list[str]] = {
    "TangentExplorer": ["show_curve", "show_point", "show_tangent"],
    "DescentStepper": ["show_curve", "show_point", "take_step"],
    "StepDerivation": ["next_step"],
}


class Probe(BaseModel):
    question: str
    choices: list[str] = Field(min_length=2, max_length=4)
    answer_index: int
    explanation: str


class Task(BaseModel):
    prompt: str
    goal_fn: Literal["slope_is_zero"] = "slope_is_zero"
    tolerance: float
    hint: str
    done: str


class Subtitle(BaseModel):
    text: str
    start: float
    end: float
    cues: list[str] = []


class Beat(BaseModel):
    id: str
    title: str = Field(max_length=60)
    source: SourceRef
    visual: Visual
    claim_ids: list[str] = []
    derivation_id: str | None = None
    narration: str
    simple_narration: str
    subtitles: list[Subtitle] = []
    simple_subtitles: list[Subtitle] = []
    new_symbols: dict[str, str] = {}
    probe: Probe | None = None
    task: Task | None = None


class Lesson(BaseModel):
    id: str
    title: str
    blocks: list[Block]
    beats: list[Beat]
    claims: list[Claim]
    derivations: list[Derivation]


class Correction(BaseModel):
    lesson_id: str
    target_id: str
    problem: Literal["wrong_copy", "wrong_math", "wrong_visual", "bad_explanation"]
    comment: str = Field(max_length=1000)
    confirmed: bool = False
