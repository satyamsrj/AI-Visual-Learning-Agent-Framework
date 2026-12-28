# Read + Animate: Phase 1 Plan

## 1. Goal

A student opens an introductory machine learning paper written in LaTeX. The paper is on the left. On the right, a short lesson explains its key ideas with visuals the student can move. It also shows the algebra the paper skipped and says which steps it could confirm.

**In one line:** the tool that shows you the steps the paper skipped, and tells you which ones it could confirm.

**First audience:** adult students reading introductory ML papers. Other STEM subjects come later.

**Phase 1 succeeds if** it works reliably on 10 real papers.

### Main design decisions

| Decision | Why |
|---|---|
| The AI fills in typed templates and never writes UI code | No untrusted code to sandbox, compile or repair |
| PydanticAI is the only agent framework | The flow is a straight line, so plain Python functions are enough |
| LaTeX comes first, PDF later | Equations arrive exact, with no recognition errors |
| Derivation steps are checked, not only single equations | Readers usually get stuck between two lines, not on one |
| Two labels: "matches the paper" and "is it true" | A correct formula is no use if it was copied wrongly |
| Math gets an honest label, not a pass/fail gate | Many claims in real papers can't be proved automatically |
| Learners do tasks, not only listen | Acting on an idea should teach more than watching. Not tested with learners in Phase 1 |
| Every calculation can be shown with real numbers | Numbers make symbols easier to follow |
| Subtitles use plain words | Hard ideas shouldn't come with hard sentences |
| Captions first, real voice last | Timing can be tested without paying for or tuning a voice |
| Plot functions are generated from the checked expression | What is plotted is what was checked |
| Narration highlights the source passage, not spoken words | The narration is a new script, so its words aren't in the paper |

### Not in Phase 1

PDF input, tutor chat, subjects other than ML, concept graph, AI-written visual code, Manim, 3D, learner memory, user accounts, and users under 18.

## 2. Existing projects and the gap

Checked in December 2026 from each project's own README, paper or product page. None of them was installed or run. "Not stated" means the source doesn't mention it.

### What already exists

| Project | What it does well | What it leaves open |
|---|---|---|
| [ChatGPT visual explanations](https://openai.com/index/new-ways-to-learn-math-and-science-in-chatgpt) | Interactive formulas and graphs, available to all logged-in users | A set list of 70+ school and college topics. Use with your own paper: not stated |
| [alphaXiv](https://apps.apple.com/us/app/alphaxiv/id6782411985) | Visual blogs and narrated briefs from papers | Interactive visuals and math checking: not stated |
| [OpenMAIC](https://github.com/THU-MAIC/OpenMAIC) (MIT) | Turns a document into a class with slides, quizzes, simulations and speaking AI teachers | A general classroom, not a paper reader. Math checking: not stated |
| [DeepTutor](https://github.com/HKUDS/DeepTutor) (Apache-2.0) | Reads documents with page-level citations, and has interactive visuals | Links to pages, not equations. Math checking: not stated |
| [Explorable Proofs](https://arxiv.org/abs/2604.02598) (paper) | Links written proofs to formally checked Lean code, with live examples | Short single proofs with numeric inputs. Narration and public code: not stated |
| [paper-to-playground](https://github.com/Ahmad860187/paper-to-playground) (no licence) | The closest match. The AI writes a spec and one function, which is tested before the page is built | One concept per page, with no paper pane or narration. Tests are numeric and the AI writes most of them |
| [paper2video](https://github.com/SunandBean/paper2video) (MIT) | Narrated video where on-screen numbers trace back to the paper | A video, so learners can't change anything |
| [Code2Video](https://github.com/showlab/Code2Video) and [TheoremExplainAgent](https://github.com/TIGER-AI-Lab/TheoremExplainAgent) (both MIT) | Manim teaching videos | Video only |
| [FormulaR](https://community.obsidian.md/plugins/formula-r) | Marks wrong or unverifiable steps while you write equations in Obsidian | For writing your own notes, not reading papers |
| [PaperDoctor](https://arxiv.org/abs/2609.16995) (paper) | Feedback for authors on papers in progress | For authors, not learners |
| [ScholarPhi](https://github.com/allenai/scholarphi) (Apache-2.0) | An interactive PDF reader built for scientific papers | No lessons, animation or narration |

### The gap

**1. Interactive visuals often look right but are wrong.** This is the strongest gap. [InteractScience](https://arxiv.org/abs/2510.09724) tested 30 AI models on 150 interactive science demos. Its authors report that the interface worked more than 80% of the time, but the science was correct less than 50% of the time. They trace 53% of failures to the interface being disconnected from the equations ([slides](https://icml.cc/media/icml-2026/Slides/64106.pdf)). Those were 2025 models, so Milestone 0 tests whether this is still true.

**2. No project we found joins all three parts:** a whole paper with equation-level links, interactive visuals, and narration in sync.

**3. No project we found shows learners the skipped steps and how well each was checked.** Explorable Proofs comes closest, but only for short proofs. Research on [mathematical derivations](https://arxiv.org/abs/2307.09998) also notes that published derivations often leave steps out. This was a short search, so Milestone 0 looks again.

Paper-to-video, chat with a paper, and general AI classrooms are already crowded. We don't compete there.

**An honest warning:** the individual parts all exist, and a large company could add synced narration quickly. The part that is hardest to copy is the math checking, together with a growing set of confirmed corrections. That is where most of the effort should go.

### What we combine

| From | We take | How |
|---|---|---|
| KaTeX, SymPy, PydanticAI | Equations, math, agents | Use as libraries |
| Pandoc (GPL) | LaTeX import | Run as a separate program. Check the licence terms before shipping it inside a product |
| Kokoro (Apache-2.0) | Free local voice | Possible later, if voice is wanted |
| InteractScience (Apache-2.0) | Test tasks for interactive science | Reuse the math tasks that fit our templates |
| paper2video (MIT) | Tracing every number to a quote | Adapt the idea or the code, keeping its licence notice |
| paper-to-playground | Numbers in text come from code. Every control must change something. Test the edge values | **Ideas only.** It has no licence, so don't copy its code |
| Explorable Proofs | Let learners try their own values and see where an assumption breaks | Ideas from the paper |
| ScholarPhi | Click a symbol to see its meaning | Idea, after Phase 1 |

### What we build ourselves

1. **The step checker:** finds the jump between two lines, fills in the missing algebra and checks every added line.
2. **The trust layer:** paper equation → restricted expression → check → two labels → plotted function → on-screen check.
3. **The link layer:** every beat, visual and claim tied to an exact block in the paper.
4. **The player:** one clock joining paper, visual and voice.

**Why not fork OpenMAIC or DeepTutor?** Both are large, fast-moving and much broader than this. A fork would mean maintaining features we don't need. Keep the engine separate instead. DeepTutor lists a plugin-based visual catalogue, so a plugin could be a good way to reach its users later.

## 3. How it works

```text
LaTeX source
   │
   ▼
1. Import ────► numbered blocks (paragraphs, equations, headings)
   │
   ▼
2. Plan ──────► beats: which idea, which template, which source block   [AI]
   │
   ▼
3. Translate ─► LaTeX equations to restricted expressions               [AI]
   │
   ▼
4. Fill steps ► propose the algebra missing between two lines           [AI]
   │
   ▼
5. Check ─────► SymPy and NumPy label every claim and step
   │
   ▼
6. Compile ───► checked expression becomes a JavaScript function
   │
   ▼
7. Narrate ───► script with cue markers, then caption timings           [AI]
   │
   ▼
Lesson JSON ──► React player ──► learner corrections ──► test set
```

Only steps 2, 3, 4 and 7 use AI. Each step's result is saved in SQLite, so a failed run resumes from the last good step. The first beat is built straight away, and later beats are built as the learner approaches them.

## 4. Tech stack

| Part | Choice |
|---|---|
| Backend | Python 3.12+, FastAPI, managed with `uv` |
| Agents | PydanticAI 2.x, with `pydantic-evals` for quality tests |
| Math | SymPy for proofs, NumPy for testing vectors and matrices |
| LaTeX import | Pandoc (JSON output) |
| Storage | SQLite |
| Frontend | React, TypeScript, Vite, Tailwind |
| Visuals and equations | Our own SVG plot, KaTeX |
| Shared types | TypeScript generated from the Pydantic models, never written by hand |
| Audio | Timed captions first. Real voice is not part of Phase 1 |
| Tests | pytest, Vitest, Playwright |

Pin exact versions in the lock files. Model names live in `.env`, so changing model needs no code change.

## 5. Project structure

```text
backend/
  app/
    main.py            API routes
    models.py          all shared Pydantic models
    pipeline.py        runs steps 1–7 in order, saves each result
    store.py           SQLite access
    importer/latex.py  Pandoc output to blocks
    agents/
      planner.py
      translator.py
      step_filler.py
      narrator.py
    mathcheck/
      expr.py          safe expression parser
      check.py         labels each claim
      steps.py         checks each derivation step
      matrices.py      tests claims on random matrices
      compile_js.py    expression to JavaScript, with cross-check
    tts/               base.py, mock.py, and one real provider
  tests/
  evals/               papers, wrong-equation generator, corrections, scoring
paper/                 the system paper
frontend/
  src/
    types.gen.ts       generated, do not edit
    player/clock.ts    the single playback clock
    reader/            paper pane
    stage/             visual pane and controls
    templates/         one component per template
    gallery/           ready-made, human-checked lessons
docs/PLAN.md
```

## 6. Data model

These are the shared contracts. Everything else is built around them.

```python
class Block(BaseModel):
    id: str                          # "b012", assigned at import, never changes
    kind: Literal["heading", "paragraph", "equation"]
    tex: str
    label: str | None = None         # the paper's own label, e.g. "eq:loss"

class SourceRef(BaseModel):
    block_id: str
    quote: str | None = None         # exact text from the block; None = whole block

class Slider(BaseModel):
    name: str                        # must be a symbol used in the expression
    min: float
    max: float
    default: float

class Symbol(BaseModel):
    name: str
    shape: list[str] = []            # [] number, ["n"] vector, ["n", "m"] matrix
    assumption: Literal["real", "positive", "integer"] = "real"

class Claim(BaseModel):
    id: str
    source: SourceRef
    kind: Literal["definition", "identity", "derivative", "integral", "other"]
    lhs: str                         # restricted expression, not LaTeX
    rhs: str
    variable: str | None = None      # for derivatives and integrals
    symbols: list[Symbol]
    conditions: list[str] = []       # limits stated in the paper, e.g. "x > 0"
    match: MatchStatus               # does it match the paper?
    status: ClaimStatus              # is it true? set by the checker only
    note: str | None = None          # e.g. the counterexample found

class Step(BaseModel):
    before: str
    after: str
    operation: Literal["rewrite", "substitute", "differentiate", "integrate",
                       "solve", "approximate"]
    reason: str = Field(max_length=140)   # "Expand the square"
    added_by_us: bool                # False = the line is in the paper
    source: SourceRef | None = None  # required when added_by_us is False
    status: ClaimStatus

class WorkedExample(BaseModel):      # the "Show with numbers" view
    inputs: dict[str, float | list[float] | list[list[float]]]
    results: list[str] = []          # one per line, filled in by code only

class Derivation(BaseModel):
    id: str
    symbols: list[Symbol]
    conditions: list[str] = []
    steps: list[Step]
    example: WorkedExample | None = None  # None only if it can't be calculated

class Task(BaseModel):               # something the learner must do
    prompt: str                      # "Drag the point to where the slope is zero"
    goal: str                        # checkable condition, e.g. "abs(2*a*x) < 0.05"
    hint: str

class Correction(BaseModel):         # from the "This looks wrong" button
    target_id: str                   # claim or derivation
    problem: Literal["wrong_copy", "wrong_math", "wrong_visual", "bad_explanation"]
    comment: str
    confirmed: bool = False          # a person must confirm before it becomes a test

class Fact(BaseModel):               # a number the narration may mention
    id: str
    claim_id: str
    side: Literal["lhs", "rhs"]
    at: dict[str, float]             # e.g. {"a": 1, "x": 2}

class Beat(BaseModel):
    id: str
    title: str = Field(max_length=60)
    source: SourceRef
    visual: Visual                   # one of the templates below
    claim_ids: list[str]
    facts: list[Fact] = []
    narration: str                   # has [[cue:show_tangent]] and {{fact:slope_at_2}}
    simple_narration: str            # easier version, same cues and facts
    new_symbols: dict[str, str] = {} # symbol: plain meaning, on first use
    derivation_id: str | None = None
    probe: Probe | None = None       # "predict first" question
    task: Task | None = None

class Probe(BaseModel):
    question: str
    choices: list[str] = Field(min_length=2, max_length=4)
    answer_index: int
    explanation: str

class Lesson(BaseModel):
    id: str
    paper_id: str
    beats: list[Beat]
    claims: list[Claim]
    derivations: list[Derivation]
```

`Visual` is a tagged union, one model per template, so a template can't receive the wrong inputs. Agents return smaller draft models without `status` or `match`, which only our code or a person can set.

**Numbers in narration come from code.** The narrator writes `{{fact:slope_at_2}}` and the backend fills in the calculated value. This stops the voice and the visual from disagreeing.

**Why block IDs and quotes, not character positions:** math characters such as `𝑥` count as 1 in Python and 2 in JavaScript, so shared positions drift.

## 7. Visual templates

Phase 1 starts with **three** hand-built components.

| Template | Shows | Cues |
|---|---|---|
| `StepDerivation` | Equation steps in order. Lines we added look different from the paper's own lines | `next_step` |
| `TangentExplorer` | A curve, a movable point and its slope | `show_curve`, `show_tangent` |
| Third template | Chosen from the Milestone 0 count | Set when chosen |

Candidates for the third:

| Candidate | Shows |
|---|---|
| `DescentStepper` | Gradient descent, one step at a time |
| `LinearMap2D` | A 2×2 matrix acting on a grid |
| `FunctionExplorer` | A curve with up to 3 sliders |
| `CompareFunctions` | 2–3 curves on the same axes |
| `AreaExplorer` | The area under a curve between two limits |

`StepDerivation` is also the honest fallback when nothing can be plotted. Each template publishes its list of valid cues, and narration using any other cue is rejected.

The two plot templates also support:

- **Try your own value:** the learner can type a number as well as drag a slider.
- **Complete a task:** the learner reaches a goal, such as zero slope, and code checks it.
- **Break the assumption:** sliders may go past the paper's stated conditions. The visual then says "Outside the paper's assumptions", so learners see why the condition matters.

A new template is added only when at least 3 test papers need it.

### Show with numbers

Every calculation has a "Show with numbers" button that puts real values beside the symbols. For `(w·x − y)²` with w = 1, x = 2 and y = 6:

| Symbols | Numbers |
|---|---|
| `w·x − y` | 1 × 2 − 6 = −4 |
| `(w·x − y)²` | (−4)² = 16 |
| slope `2x(w·x − y)` | 2 × 2 × (−4) = −16 |

- The AI may suggest the starting values, but code calculates every result.
- Use small whole numbers, and matrices no larger than 2×2.
- Starting values must meet the paper's conditions and avoid results that hide the idea, such as every line being zero.
- When a slider moves, the numbers update too.
- If a line can't be calculated, say "No number example for this step".

### Subtitle rules

- One idea per subtitle, at most 15 words and two lines.
- Everyday words. Explain each symbol and technical term the first time it appears.
- Say what is happening on screen now, and what it means.
- Stay on screen for at least 2 seconds, and never cover the visual.
- "Explain simpler" switches to an easier version of the same beat. It must keep the same facts, cues and meaning.

## 8. The four agents

Each is a PydanticAI `Agent` with a typed `output_type`. None of them has tools, so instructions hidden inside a paper can't make them run anything.

| Agent | Gets | Returns | Rejected and retried when |
|---|---|---|---|
| Planner | Paper blocks, template list | Beat drafts | A block ID doesn't exist, a quote isn't in its block, moving a slider changes nothing, or a task is already solved at the start or can't be solved |
| Translator | One equation and its nearby text | Claim draft with symbol shapes | The expression doesn't parse, shapes don't fit, or a symbol is undeclared |
| Step filler | Two neighbouring lines of a derivation | Up to 5 lines between them, each with a reason, plus example starting values | A line doesn't parse, the first or last line was changed, or the example values break a condition |
| Narrator | One beat, its claims and allowed cues | Normal and simpler narration, and symbol meanings | A sentence is over 15 words, a new symbol isn't explained, the two versions use different cues or facts, a cue or fact is unknown, a required cue is missing, a calculated number is typed by hand, or the length is outside 40–110 words |

- **Retries:** put these checks in `@agent.output_validator` and raise `ModelRetry` with a specific message. Allow at most 2 retries, then return a clear error for that beat only. The other beats still work.
- **Spending cap:** pass `UsageLimits` on every run and record tokens per lesson.
- **Tests:** use `FunctionModel` to return fixed good and bad outputs, so tests never call a paid API. `TestModel` returns minimal placeholder values, which strict validators reject.

**Teaching rules in the planner prompt:** one idea per beat, 15–45 seconds each, simple before complex, labels placed on the visual, one "predict first" question per concept, and one task for every beat with a plot.

## 9. Checking the math

### Two separate labels

**Does it match the paper?**

| `MatchStatus` | Meaning | Learner sees |
|---|---|---|
| `human_confirmed` | A person compared it with the original | "Matches the paper" |
| `ai_only` | Two AI models agreed, but no person checked | "Copied by AI" |
| `disputed` | The two models disagreed | "May not match the paper" |

**Is it true?**

| `ClaimStatus` | Meaning | Learner sees |
|---|---|---|
| `definition` | The paper defines it, so there is nothing to prove | "Defined in the paper" |
| `verified` | SymPy proved both sides equal | "Proved" |
| `numerically_checked` | Both sides agree in 50+ tests, but there is no proof | "Tested, not proved" |
| `unverifiable` | We can't check this kind of claim | "Not checked" |
| `contradicted` | A specific numeric counterexample exists | "Our check disagrees" |

Definitions need the first label most, because a wrong copy is their only risk.

### What the math language covers

| Type | Examples | How it is checked | Best possible label |
|---|---|---|---|
| Numbers | `a*x**2`, derivatives, integrals | SymPy proof, then numeric tests | Proved |
| Sums | `sum(i, 1, n, i)` | SymPy where it can, then tests with small `n` | Proved |
| Vectors and matrices | `X @ w - y`, `transpose(A)`, `norm(v)` | NumPy on 50+ random inputs of different sizes | Tested, not proved |
| Gradients of vector functions | gradient of squared error | Compared with finite differences | Tested, not proved |
| Expectations, bounds, "for large n" | `E[x]`, `O(n)` | Not supported in Phase 1 | Not checked |

Random matrices must include non-square ones, so that a missing transpose is caught. A short prototype of this method accepted the correct squared-error expansion and gradient, and rejected versions with a missing factor of 2.

### Checking derivation steps

This is the main feature, so it gets the most care.

1. Take two neighbouring lines from the paper and check the jump directly.
2. If the jump is larger than one simple operation, the step filler proposes the lines between them.
3. Check every added line separately. One failed line means the whole filled-in path is hidden.
4. Show our lines in a different style, marked "Added by us".
5. If the jump can't be confirmed, say so: "We couldn't confirm this step." Never say that the paper is wrong.
6. Steps marked `approximate` are always "Not checked", with the reason shown.

### Rules

1. **Never change the paper's equation.** The original LaTeX is always what the reader shows.
2. **`contradicted` needs a counterexample.** SymPy failing to simplify is not proof that a claim is wrong.
3. **A contradiction may be our mistake.** Retry the translation once. If it still disagrees, show both versions and say the error could be ours.
4. **Contradicted claims are not animated.** Unverifiable ones may be, with their label showing.
5. **Use safe parsing only.** Never pass text to `sympify`, `eval` or `exec`. Parse with Python's `ast` and allow only numbers, declared symbols, `+ - * / ** @`, comparisons in conditions and goals, and a fixed list of functions.
6. **Respect the conditions.** Pick sample points only where the paper says the claim holds, and include values near the edges.
7. **Use a time limit.** Run each check in a separate process and stop it after 5 seconds. A timeout means `unverifiable`.

### From expression to plot

`sympy.jscode()` turns the checked expression into JavaScript. The backend serves the functions as one module per lesson, so the browser needs no `eval`.

Before saving, compare the JavaScript result with SymPy at 50 points across the slider ranges. This is needed because the two can differ: for negative x, SymPy treats `cbrt(x)` as a complex number, while JavaScript returns a real one. If they differ, or `jscode` doesn't support the function (`erf` and `gamma` fail), use `StepDerivation`.

### Check what is on screen

A correct function can still be drawn wrongly. In a browser test, move each slider, read the points the template actually drew, and compare them with Python's values. This covers the most common failure reported by InteractScience.

### Learner corrections

Every beat has a "This looks wrong" button. A person reviews each report. Once confirmed, it becomes a permanent test, so the same mistake can't return unnoticed. Store only the equation and the comment, not the whole paper.

### Known limit

SymPy checks the translated expression, not whether the translation matches the paper. To reduce that risk:

- translate each equation twice, with two different models, and mark it `disputed` if the results differ
- don't animate `disputed` equations
- show the translated formula beside the original on request
- check translations by hand on the test papers and in the gallery

Two models can make the same mistake, so their agreement is never shown as "Matches the paper".

## 10. Player behaviour

One clock owns the lesson position. Everything else reads from it.

| Learner action | Result |
|---|---|
| Press play | Captions or audio run, and the paper scrolls to the current source |
| Scroll the paper | The lesson continues, auto-scroll turns off, and a "Follow lesson" button appears |
| Click a linked passage | Jump to its beat |
| Move a slider | Narration pauses and the learner explores freely |
| Press play after exploring | Sliders return to the lesson's values and narration continues |
| Start a task | Narration pauses until the goal is reached or skipped |
| Click "Why?" between two equations | The skipped steps open, each with its label |
| Click "Show with numbers" | Real values appear beside each symbol line |
| Click "Explain simpler" | The beat restarts with the easier subtitles |
| Click "This looks wrong" | A short report form opens and the lesson pauses |
| Reach a "predict first" question | Narration pauses until answered or skipped |

Because scrolling never changes the lesson position, auto-scroll can't trigger a jump loop.

**Accessibility:** full keyboard control, captions, reduced-motion support, and status labels that don't rely on colour alone.

## 11. Milestones

Finish each one before starting the next.

### Milestone 0: Prove the gap is real

Do this before writing any product code.

1. Choose 10 introductory ML papers with LaTeX source. Keep 3 of them unseen until Milestone 4.
2. Sort about 100 equations from the other 7 by type: number, sum, matrix, expectation or other. Note which template would suit each one.
3. Pick 10 of those equations, including 4 with a skipped step.
4. Ask ChatGPT, OpenMAIC, DeepTutor and paper-to-playground to explain each one interactively.
5. Record for each result: is the math right, does the visual match the equation, does it explain the skipped step correctly, and does it link to the paper?
6. Search again for tools that check derivation steps in papers.
7. Keep the wrong answers. They become test cases for our checker.

**Done when:** you have a one-page score table and a count of equation types.

**Decide:** if one tool gets 9 or more of the 10 right and links to the source, don't build a rival. Contribute to it or pick another gap. If more than half of the 100 equations are types we can't check, choose different papers or extend the math language first. Otherwise, continue.

### Milestone 1: One beat, end to end

Prove the whole experience on one short LaTeX sample: the slope of the squared error `(w·x − y)²`.

1. Set up the backend and frontend, shared models and generated TypeScript types.
2. Import the sample into blocks with Pandoc.
3. Build the clock, paper pane, `TangentExplorer` and a simple `StepDerivation`, using a hand-written lesson file.
4. Add timed captions at 150 words per minute.
5. Add one task, one "Why?" button with hand-checked steps, "Show with numbers", and normal and simpler subtitles.
6. Replace the hand-written beat with real planner and narrator output.

**Done when:** a Playwright test plays the beat, sees the right passage highlighted, moves the slider, completes the task, opens the skipped steps and sees the correct worked numbers.

### Milestone 2: Math you can trust

1. Build the safe expression parser for numbers, sums, vectors and matrices.
2. Build the checker and both labels.
3. Build the translator and step filler agents.
4. Build the step checker.
5. Generate the JavaScript functions with the cross-check.
6. Generate about 300 wrong equations from correct ones by flipping signs, dropping factors, removing transposes and swapping variables. Some changes leave an equation true, such as swapping `a + b`, so confirm that each one is really wrong before using it.

**Done when:**

- none of the 300 wrong equations is labelled "Proved" or "Tested"
- at least 90% of 50 correct, supported equations are
- none of 50 wrong derivation steps is shown as confirmed
- unsafe inputs such as `__import__('os')` are rejected

### Milestone 3: Better teaching

1. Build the third template and finish `StepDerivation`.
2. Add tasks, "predict first" questions, typed values and broken assumptions.
3. Add the on-screen checks from section 9 and the layout checks from section 12.
4. Add the "This looks wrong" button and the review list.

**Done when:** all three templates pass both kinds of check, and a confirmed correction automatically becomes a test.

### Milestone 4: Real papers and the gallery

1. Accept a `.tex` file or arXiv source archive. Limit its size and block archive paths that escape the target folder.
2. Handle multi-file papers, custom macros and equations inside paragraphs.
3. Run all 10 papers, including the 3 unseen ones.
4. Publish a gallery of 3–5 lessons. Use only papers whose licence allows sharing adapted versions, credit the authors, and have a person check every equation.

**Done when:** all Phase 1 targets in section 12 are met, and every gallery equation is marked "Matches the paper".

### Milestone 5: Write the paper

1. Run every evaluation script and save the results.
2. Write the system paper described in section 15.

**Done when:** every number in the paper can be traced to a saved result file.

## 12. Quality targets

These are starting targets. Review the cost and speed figures after Milestone 1, using real measurements.

| Measure | Target | How |
|---|---|---|
| Beats that build without error | At least 90% | Run on the 10 papers |
| Wrong equations labelled "Proved" or "Tested" | 0 | About 300 generated errors |
| Wrong derivation steps shown as confirmed | 0 | 50 wrong steps |
| Drawn points that match Python | 100% | Browser test |
| Skipped steps explained and confirmed | Set after Milestone 2 | Counted on the 10 papers |
| Translations that match the paper | At least 95% | Checked by hand |
| Beats that explain their source correctly | At least 90% | Scored by a person, not an AI |
| Worked numbers that match Python | 100% | Automatic test |
| Subtitles that follow the length rules | 100% | Automatic test |
| Simpler subtitles that keep the meaning | At least 95% | Scored by a person |
| Overlapping or cut-off labels | 0 | Playwright |
| Time to first beat | Under 30 seconds | Measured per paper |
| Cost per lesson | Set after Milestone 1 | Recorded per run |

**Why 300:** missing none out of 20 could still hide a true miss rate of about 14%. Missing none out of 300 lowers that to about 1% (95% confidence, for errors like the ones tested).

**Track quality from the start.** Save every agent run, and rerun the test set with `pydantic-evals` whenever a prompt or model changes.

**Layout checks** run on each template in CI, using the longest allowed labels:

- at pane widths of 480, 640 and 960 px
- with every slider at its minimum, default and maximum
- after every cue

Compare labels only with other labels and the pane edges. A curve's bounding rectangle covers much of the plot, so including curves causes false alarms.

**Who marks the work:** you choose the papers, approve the wrong equations and score the explanations. Whoever writes the code shouldn't also write its final exam.

## 13. Risks

| Risk | Plan |
|---|---|
| A large product adds the same features | Put the effort into checking and test data, and keep the engine usable as a plugin |
| Three templates aren't enough | Count the beats where a plot would help but none fits. Above 30%, add the next candidate |
| Skipped steps are too hard to fill in | Say "We couldn't confirm this step". If this happens for most steps, narrow to simpler papers |
| Learners read "Proved" as "the whole paper is right" | Explain the labels on first use |
| Most claims end up "Not checked" | Show it honestly, and count equation types in Milestone 0 before building |
| Unusual LaTeX breaks Pandoc | Show the failed block as plain source and continue |
| The AI explains something the paper doesn't say | Every beat needs a real quote, and a person scores the samples |
| Paper copyright | arXiv's terms don't allow hosting its papers unless the licence permits it. Keep imports private to the user and link back to arXiv |
| Unpublished papers | Tell users that text is sent to an AI provider before they import |

## 14. After Phase 1

Continue only if Milestone 4 meets its targets. The README asks for 25 test papers, so grow the set from 10 to 25 first. Suggested order after that:

1. PDF input with MinerU, tested against papers whose LaTeX is known
2. Click a symbol to see its meaning
3. Tutor chat that knows the current beat and passage
4. Concept graph linking ideas across sections
5. Subtitles in Hindi and other languages, each checked by a fluent speaker
6. More templates and other STEM subjects, then 3D
7. Manim video for long derivations
8. AI-written visuals, which would need a proper sandbox
9. Under-18 users, with the legal and safety work done first

## 15. The paper

One **system paper** about this project. There is no student study and no large benchmark, so the paper makes no claim that the tool improves learning.

**Main point:** the tool fills in the steps a paper skipped, checks each one, and shows the reader how far each was confirmed.

| Section | Evidence it uses |
|---|---|
| Problem and related work | Published papers and tools, including Explorable Proofs and FaithSieve |
| System | The working code in this repository |
| Checker accuracy | Correct steps and generated wrong steps, run by script |
| Coverage | Equations from real, openly licensed papers |
| On-screen accuracy | Drawn points compared with Python in a browser test |
| Limits | What it can't check, and what was not tested |

**Rules**

- Every number comes from a script in `backend/evals/`, with its result file saved.
- A result that hasn't been measured is not in the paper.
- Say plainly that nobody has tested learning, and that AI helped build the system and write the draft.
- Don't claim to be the first checked, explorable math or the first SymPy check of written math.

## 16. First steps

1. Choose the 10 papers.
2. Run Milestone 0: the equation count and the score table.
3. If the gap holds, choose AI providers and put the keys in `.env`, which must be in `.gitignore`.
4. Start Milestone 1 with the hand-written lesson, before adding any AI.
