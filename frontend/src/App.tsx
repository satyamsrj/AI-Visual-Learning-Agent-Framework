import { useEffect, useMemo, useRef, useState } from "react";
import type { Fns } from "./numbers";
import { Paper } from "./reader/Paper";
import { BeatView } from "./stage/BeatView";
import type { Lesson } from "./types.gen";

const id = new URLSearchParams(location.search).get("lesson") ?? "demo";

export function App() {
  const [lesson, setLesson] = useState<Lesson>();
  const [fns, setFns] = useState<Fns>();
  const [failed, setFailed] = useState(false);
  const [at, setAt] = useState(0);
  const [simple, setSimple] = useState(false);
  const [follow, setFollow] = useState(true);
  const [speed, setSpeed] = useState(1);
  const stage = useRef<HTMLElement>(null);

  useEffect(() => {
    const base = `/api/lessons/${encodeURIComponent(id)}`;
    Promise.all([
      fetch(base).then((r) => (r.ok ? r.json() : Promise.reject(r.status))),
      import(/* @vite-ignore */ new URL(`${base}/functions.js`, location.origin).href),
    ]).then(([l, f]) => { setLesson(l); setFns(f); }, () => setFailed(true));
  }, []);

  const first = useRef(true);
  useEffect(() => {
    if (first.current) return void (first.current = false);
    stage.current?.scrollIntoView();
    stage.current?.scrollTo(0, 0);
    stage.current?.querySelector("h1")?.focus({ preventScroll: true });
  }, [at]);

  const linked = useMemo(() => new Set(lesson?.beats.map((b) => b.source.block_id)), [lesson]);
  if (failed) return <p className="message" role="alert">The lesson didn't load. Check that the server is running, then reload this page.</p>;
  if (!lesson || !fns) return <p className="message">Opening the lesson…</p>;
  const beat = lesson.beats[at];
  if (!beat) return <p className="message">This paper has no lesson yet. None of its equations could be explained.</p>;
  const open = (i: number) => { setAt(i); setFollow(true); };

  return (
    <div className="app">
      <main className="lesson" ref={stage}>
        <nav aria-label="Ideas in this lesson">
          <p>{lesson.title}</p>
          <ol>{lesson.beats.map((b, i) => <li key={b.id}><button aria-current={i === at ? "step" : undefined} onClick={() => open(i)}>{b.title}</button></li>)}</ol>
        </nav>
        <BeatView key={beat.id} lesson={lesson} beat={beat} fns={fns} simple={simple} setSimple={setSimple} speed={speed} setSpeed={setSpeed}
          onPlay={() => setFollow(true)} next={at + 1 < lesson.beats.length ? () => open(at + 1) : undefined} />
      </main>
      <aside>
        <Paper blocks={lesson.blocks} current={beat.source.block_id} linked={linked} follow={follow}
          onUserScroll={() => setFollow(false)} onOpen={(b) => open(lesson.beats.findIndex((x) => x.source.block_id === b))} />
        {!follow && <button className="follow" onClick={() => setFollow(true)}>Follow the lesson</button>}
      </aside>
    </div>
  );
}
