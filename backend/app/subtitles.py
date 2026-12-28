"""Splits narration into timed subtitles and fills in calculated numbers."""

import re

from app.models import Subtitle

CUE = re.compile(r"\[\[cue:(\w+)\]\]")
FACT = re.compile(r"\{\{fact:(\w+)\}\}")
MAX_WORDS, WORDS_PER_MINUTE, MIN_SECONDS = 15, 150, 2.0


def number(v: float) -> str:
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text.replace("-", "−")


def fill_facts(text: str, facts: dict[str, float]) -> str:
    return FACT.sub(lambda m: number(facts[m[1]]), text)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=\S)", text.strip()) if s.strip()]


def words(sentence: str) -> int:
    return len(CUE.sub("", sentence).split())


def make(text: str, facts: dict[str, float]) -> list[Subtitle]:
    out, t = [], 0.0
    for s in sentences(text):
        plain = re.sub(r"\s+", " ", fill_facts(CUE.sub("", s), facts)).strip()
        seconds = max(MIN_SECONDS, words(s) * 60 / WORDS_PER_MINUTE)
        out.append(Subtitle(text=plain, start=round(t, 2), end=round(t + seconds, 2), cues=CUE.findall(s)))
        t += seconds
    return out


def problems(text: str, facts: set[str], cues: list[str], given: set[str]) -> list[str]:
    """Everything wrong with a narration. `given` holds numbers that may be typed by hand."""
    out = []
    for s in sentences(text):
        if words(s) > MAX_WORDS:
            out.append(f"Over {MAX_WORDS} words: {s!r}")
    if bad := set(CUE.findall(text)) - set(cues):
        out.append(f"Unknown cues: {sorted(bad)}. Allowed: {cues}")
    if missing := [c for c in cues if c not in CUE.findall(text)]:
        out.append(f"Missing cues: {missing}")
    if bad := set(FACT.findall(text)) - facts:
        out.append(f"Unknown facts: {sorted(bad)}. Allowed: {sorted(facts)}")
    typed = set(re.findall(r"(?<![\w.])[-−]?\d+(?:\.\d+)?", FACT.sub("", CUE.sub("", text))))
    if bad := {t.replace("−", "-") for t in typed} - given:
        out.append(f"Use a fact instead of typing these numbers: {sorted(bad)}")
    return out
