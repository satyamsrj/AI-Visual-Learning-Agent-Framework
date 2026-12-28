"""Prints every number used in paper/paper.md, from the saved result files and the demo lesson."""

import json
from pathlib import Path

from app.demo import demo_lesson

R = Path(__file__).parent / "results"


def load(name):
    return json.loads((R / f"{name}.json").read_text(encoding="utf-8"))


def checker(name):
    d = load(name)
    ok, bad = d["labels"]["correct"], d["labels"]["wrong"]
    add = lambda t, *keys: sum(v.get(k, 0) for v in t.values() for k in keys)  # noqa: E731
    n, wrong = d["correct_steps"], d["wrong_steps"]
    print(f"\n{name}: correct {n}, proved {add(ok, 'verified')}, tested {add(ok, 'numerically_checked')}, "
          f"not checked {add(ok, 'unverifiable')}, rejected {add(ok, 'contradicted')}")  # fmt: skip
    print(f"  wrong {wrong}: rejected {add(bad, 'contradicted')}, not checked {add(bad, 'unverifiable')}, "
          f"confirmed {len(d['wrong_shown_as_confirmed'])}; changes that stayed true and were left out: {d['generated'].get('still true', 0)}, unclear {d['generated'].get('unclear', 0)}")  # fmt: skip
    print(f"  95% bound on misses if the errors were independent: {1 - 0.05 ** (1 / wrong):.2%}")
    print(f"  SymPy alone on correct steps: {d['sympy_only_on_correct_steps']}; seconds {d['seconds_per_step']}")
    print(f"  kinds {d['wrong_by_kind']}")


def main():
    for name in ("checker_first_run", "checker", "held_out"):
        checker(name)
    for name in ("import_first_run", "import", "import_unseen"):
        t = load(name)["total"]
        print(f"\n{name}: {t}  drawn {t['drawn'] / t['equation_rows']:.1%}")
    d = load("real_equations")
    print("\nreal equations:", d["lines"], d["labels"], d["check_results"])
    print("on screen:", load("on_screen"))
    lesson, js = demo_lesson()
    subs = [s for b in lesson.beats for s in b.subtitles]
    print(f"demo: {len(lesson.beats)} beats, {len(subs)} subtitles, {max(len(s.text.split()) for s in subs)} words at most, "
          f"{sum(b.subtitles[-1].end for b in lesson.beats):.0f} s, {len(lesson.derivations)} derivations, "
          f"{sum(s.added_by_us for x in lesson.derivations for s in x.steps)} added lines, {js.count('export const')} functions")  # fmt: skip


if __name__ == "__main__":
    main()
