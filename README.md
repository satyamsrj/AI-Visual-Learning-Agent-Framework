# AI Visual Learning Agent Framework

**Read + Animate** turns a research paper into short visual lessons with subtitles. It shows the steps the paper skipped, and tells you which ones it could check.

![The lesson player: the paper on the left, the lesson on the right](docs/images/player.png)

## Version 1

- **Lesson player.** The paper is on one side and the lesson on the other, with subtitles, sliders and a question before each answer.
- **Skipped steps.** Lines the tool added are marked, and you can see each line with real numbers.
- **Simple words.** "Explain simpler" keeps the same picture and uses easier language.
- **Math checker.** Every step is labelled *proved*, *tested, not proved*, *not checked*, or *our check disagrees*. The AI never sets the label.
- **LaTeX import.** It reads the LaTeX source of a paper.

![Skipped steps, shown with numbers](docs/images/steps.png)

### Measured results

| Test | Result |
|---|---|
| 56 correct steps the checker had not seen | 56 confirmed |
| 580 wrong steps made from them | 0 confirmed |
| 20 arXiv papers the importer had not seen | 20 read, 2 with sections missing |

### Limits

- The AI agents have only been tested with fake answers, not with a live model.
- The demo lesson was written by hand.
- Most probability math can't be checked yet. In a sample of real papers, 9 of 24 claims could be checked fully or in part.
- We haven't tested whether it helps people learn.

## Run it

You need Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 24 and Pandoc.

```powershell
cd frontend; npm install; npm run build
```

```powershell
cd backend; uv run uvicorn app.main:app
```

Run both from the project folder, then open http://127.0.0.1:8000. The demo needs no AI key. [RUNNING.md](docs/RUNNING.md) explains how to use your own paper and run the tests.

## Folders

| Folder | What is in it |
|---|---|
| `backend/app` | Import, math checker, AI agents (PydanticAI) and API |
| `backend/evals` | Scripts and results behind the numbers above |
| `frontend` | Lesson player (React and TypeScript) |
| `docs` | Plans, running guide and the original brief |

## Next: version 2

Open a PDF, and the tool finds its main ideas and explains them in simple words, with smooth math animation in the style of 3Blue1Brown. This is planned and not built yet.
