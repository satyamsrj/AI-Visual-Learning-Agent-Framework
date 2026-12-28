import { useEffect, useMemo, useRef, useState } from "react";
import { MixedText, Tex } from "../Tex";
import { call, show, type Fns, type Values } from "../numbers";
import { useClock } from "../player/useClock";
import type { Beat, Lesson, Slider } from "../types.gen";
import { Plot } from "./Plot";
import { Report } from "./Report";
import { Match, Status } from "./Status";
import { Steps } from "./Steps";

const NONE: number[] = [];
const PLOT_CUES = ["show_curve", "show_point", "show_tangent"];

type Props = {
  lesson: Lesson; beat: Beat; fns: Fns; onPlay: () => void; next?: () => void;
  simple: boolean; setSimple: (v: boolean) => void; speed: number; setSpeed: (v: number) => void;
};
/** The learner's own numbers. While this is null, the lesson decides what is drawn. */
type Mine = { values: Values; trail: number[] };

export function BeatView({ lesson, beat, fns, onPlay, next, simple, setSimple, speed, setSpeed }: Props) {
  const v = beat.visual;
  const plot = v.template === "StepDerivation" ? null : v;
  const descent = v.template === "DescentStepper" ? v : null;
  const start = useMemo<Values>(
    () => (plot ? Object.fromEntries([plot.point, ...plot.sliders].map((s) => [s.name, s.default])) : {}),
    [plot],
  );
  const [mine, setMine] = useState<Mine | null>(null);
  const [rate, setRate] = useState(descent?.rate.default ?? 0);
  const [answer, setAnswer] = useState<number | null>(null);
  const [taskDone, setTaskDone] = useState(false);
  const [hint, setHint] = useState(false);

  const subs = simple ? beat.simple_subtitles : beat.subtitles;
  const end = subs.at(-1)?.end ?? 0;
  const probeAt = beat.probe ? (subs.find((s) => s.cues.includes("show_tangent"))?.start ?? -1) : -1;
  const stops = useMemo(() => (probeAt > 0 ? [probeAt] : NONE), [probeAt]);
  const clock = useClock(end, stops, speed);
  const { time, ended } = clock;
  const atProbe = probeAt > 0 && time === probeAt && answer === null;

  // Everything on the stage follows from the time, so moving back also undoes what was drawn.
  const sub = subs.find((s) => time >= s.start && time < s.end) ?? subs.at(-1);
  const heard = subs.filter((s) => time >= s.start && !(atProbe && s.start === probeAt));
  const cued = new Set(heard.flatMap((s) => s.cues));
  const taskOpen = !!beat.task && ended;
  if (mine || taskOpen) PLOT_CUES.forEach((c) => cued.add(c));
  if (descent) cued.delete("show_tangent");

  const descendFrom = (at: Values, by: number) => at[plot!.x_symbol] - by * call(fns, plot!.slope_fn, plot!.args, at);
  let values = mine?.values ?? start, trail = mine?.trail ?? NONE;
  if (descent && !mine && cued.has("take_step")) {
    const to = descendFrom(start, descent.rate.default);
    trail = [start[descent.x_symbol], to];
    values = { ...start, [descent.x_symbol]: to };
  }

  const d = lesson.derivations.find((x) => x.id === beat.derivation_id);
  const claim = lesson.claims.find((c) => beat.claim_ids.includes(c.id));
  const slope = plot ? call(fns, plot.slope_fn, plot.args, values) : NaN;
  useEffect(() => {
    if (taskOpen && mine && beat.task && Math.abs(slope) < beat.task.tolerance) setTaskDone(true);
  }, [taskOpen, mine, slope, beat.task]);

  const explore = (m: Mine) => (clock.setPlaying(false), setMine(m));
  const change = (name: string, value: number) => explore({ values: { ...values, [name]: value }, trail: [] });
  const takeStep = () => {
    const x = plot!.x_symbol, to = descendFrom(values, rate);
    if (Number.isFinite(to)) explore({ values: { ...values, [x]: to }, trail: [...(trail.length ? trail : [values[x]]), to] });
  };
  const backToLesson = () => (setMine(null), setRate(descent?.rate.default ?? 0));
  const again = () => { backToLesson(); setAnswer(null); setTaskDone(false); setHint(false); clock.reset(); };
  const seek = (t: number) => { backToLesson(); clock.seek(Math.min(t, end)); };
  const play = () => {
    if (clock.playing) return clock.setPlaying(false);
    if (atProbe) return;
    onPlay();
    if (ended) again();
    else backToLesson();
    if (time === probeAt) clock.passStop(probeAt);
    else clock.setPlaying(true);
  };

  const onKey = useRef<(e: KeyboardEvent) => void>(null);
  onKey.current = (e) => {
    const on = e.target as HTMLElement;
    if (e.ctrlKey || e.metaKey || e.altKey || on.closest?.("input, select, textarea, dialog, .paper")) return;
    if (e.key === " " && !on.closest?.("button, summary")) play();
    else if (e.key === "ArrowRight") seek(subs.find((s) => s.start > time)?.start ?? end);
    else if (e.key === "ArrowLeft") seek(subs.findLast((s) => s.start < time - 0.7)?.start ?? 0);
    else return;
    e.preventDefault();
  };
  useEffect(() => {
    const listen = (e: KeyboardEvent) => onKey.current?.(e);
    addEventListener("keydown", listen);
    return () => removeEventListener("keydown", listen);
  }, []);

  // One line per next_step cue. If there are fewer cues than lines, the last cue shows the rest.
  const lineCues = subs.filter((s) => s.cues.includes("next_step"));
  const linesHeard = lineCues.filter((s) => time >= s.start).length;
  const visible = ended || (linesHeard > 0 && linesHeard === lineCues.length) ? Infinity : linesHeard;

  const caption = mine
    ? `You changed the numbers. Press ${ended ? "Play again to restart" : "Play to go back to"} the lesson.`
    : atProbe ? "Your turn. Answer the question below." : (sub?.text ?? "");

  return (
    <section className="beat" aria-label={beat.title}>
      <header>
        <h1 tabIndex={-1}>{beat.title}</h1>
        <p className="labels"><Status status={claim?.status} note={claim?.note} /><Match match={claim?.match} /></p>
      </header>

      {plot ? <Plot visual={plot} fns={fns} values={values} trail={trail} shown={cued} onMove={(x) => change(plot.x_symbol, x)} />
        : d && <Steps derivation={d} fns={fns} visible={visible} now={ended ? -1 : linesHeard - 1} />}

      <div className="dock">
        <div className={"caption" + (mine || atProbe ? " aside" : "")} aria-live="polite" data-testid="subtitle"><p><MixedText text={caption} /></p></div>
        <div className="controls">
        <button onClick={play} disabled={atProbe}>{clock.playing ? "Pause" : ended ? "Play again" : "Play"}</button>
        <input type="range" aria-label="Lesson position" min={0} max={end} step={0.05} value={time} onChange={(e) => seek(+e.target.value)} />
        <label>Speed <select value={speed} onChange={(e) => setSpeed(+e.target.value)}>{[0.75, 1, 1.25, 1.5].map((s) => <option key={s} value={s}>{s}×</option>)}</select></label>
        <button className="quiet" aria-pressed={simple} onClick={() => { again(); setSimple(!simple); }}>{simple ? "Use normal words" : "Explain simpler"}</button>
          {next && <button className={ended ? "" : "quiet"} onClick={next}>Next idea</button>}
        </div>
        <p className="keys">Space plays and pauses. The left and right arrow keys move between subtitles.</p>
      </div>

      {beat.probe && (atProbe || answer !== null) && (
        <div className="ask" data-testid="probe">
          <p>{beat.probe.question}</p>
          {answer === null ? (
            <div className="row">
              {beat.probe.choices.map((c, i) => <button key={c} onClick={() => setAnswer(i)}>{c}</button>)}
              <button className="quiet" onClick={() => { setAnswer(-1); clock.passStop(probeAt); }}>Skip</button>
            </div>
          ) : answer >= 0 && (
            <div className="row">
              <p>{answer === beat.probe.answer_index ? "Yes." : "Not quite."} {beat.probe.explanation}</p>
              {time === probeAt && <button onClick={() => clock.passStop(probeAt)}>Continue</button>}
            </div>
          )}
        </div>
      )}
      {taskOpen && beat.task && (
        <div className="ask" data-testid="task" role="status">
          {taskDone ? <p>{beat.task.done}</p> : (
            <div className="row"><p>{hint ? beat.task.hint : beat.task.prompt}</p>{!hint && <button className="quiet" onClick={() => setHint(true)}>Give me a hint</button>}</div>
          )}
        </div>
      )}

      {plot && (
        <fieldset className="sliders">
          <legend>Try your own numbers</legend>
          {[plot.point, ...plot.sliders].map((s) => <SliderRow key={s.name} s={s} value={values[s.name]} onChange={(x) => change(s.name, x)} />)}
          {descent && (
            <><SliderRow s={descent.rate} label="learning rate" value={rate} step={0.01} onChange={(r) => { explore({ values, trail }); setRate(r); }} />
              <div className="row"><button onClick={takeStep} disabled={trail.length > descent.max_steps}>Take a step</button>
                <button className="quiet" onClick={() => explore({ values: start, trail: [] })}>Start over</button></div></>
          )}
        </fieldset>
      )}
      {plot && d && (
        <details className="why"><summary>Why? Show the steps the paper skipped</summary><Steps derivation={d} fns={fns} values={values} /></details>
      )}
      {!!Object.keys(beat.new_symbols).length && (
        <dl className="symbols">{Object.entries(beat.new_symbols).map(([k, text]) => <div key={k}><dt><Tex tex={k} /></dt><dd><MixedText text={text} /></dd></div>)}</dl>
      )}
      <footer>
        <Report lessonId={lesson.id} targetId={beat.id} onOpen={() => clock.setPlaying(false)} />
      </footer>
    </section>
  );
}

function SliderRow({ s, value, onChange, label, step = 0.05 }: { s: Slider; value: number; onChange: (v: number) => void; label?: string; step?: number }) {
  // What is being typed, such as "-" or the 1 of 10, may not be a usable number yet.
  const [typed, setTyped] = useState<string | null>(null);
  const name = label ?? s.name;
  const type = (text: string) => {
    setTyped(text);
    const n = parseFloat(text);
    if (n >= s.min && n <= s.max) onChange(n);
  };
  const finish = () => {
    const n = parseFloat(typed ?? "");
    if (Number.isFinite(n)) onChange(Math.min(s.max, Math.max(s.min, n)));
    setTyped(null);
  };
  return (
    <div className="slider">
      <span>{label ?? <Tex tex={s.tex || s.name} />}</span>
      <input type="range" aria-label={`${name} slider`} min={s.min} max={s.max} step={step} value={value} onChange={(e) => onChange(+e.target.value)} />
      <input type="number" aria-label={`${name} value`} min={s.min} max={s.max} step={step} value={typed ?? show(value)}
        onChange={(e) => type(e.target.value)} onBlur={finish} onKeyDown={(e) => e.key === "Enter" && finish()} />
    </div>
  );
}
