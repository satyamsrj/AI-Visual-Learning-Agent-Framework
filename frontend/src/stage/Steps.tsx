import { useState } from "react";
import { MixedText, Tex } from "../Tex";
import { call, fillSlots, show, type Fns, type Values } from "../numbers";
import type { Derivation } from "../types.gen";
import { Status } from "./Status";

type Props = { derivation: Derivation; fns: Fns; values?: Values; visible?: number; now?: number };

/** The paper's lines are in ink. The lines we added are in pencil. */
export function Steps({ derivation: d, fns, values, visible = Infinity, now = -1 }: Props) {
  const [numbers, setNumbers] = useState(false);
  const ex = d.example;
  const at = { ...(ex?.inputs ?? {}), ...values } as Values;
  const args = Object.keys(ex?.inputs ?? {}).sort();
  const added = d.steps.some((s) => s.added_by_us);

  const worked = (i: number) => {
    if (!numbers || !ex) return null;
    const line = ex.results?.[i];
    if (!line?.fn) return <p className="worked">No number example for this step.</p>;
    const value = call(fns, line.fn, args, at);
    return <p className="worked" data-line={i} data-value={value}><Tex tex={`${fillSlots(line.tex, at)} = ${show(value)}`} /></p>;
  };

  return (
    <div className="steps">
      <ol>
        <li className="ink"><Tex tex={d.steps[0].before_tex!} block />{worked(0)}</li>
        {d.steps.map((s, i) => (
          <li key={i} className={(s.added_by_us ? "pencil" : "ink") + (i < visible ? "" : " waiting") + (i === now ? " now" : "")} aria-hidden={i >= visible}>
            <p className="reason"><MixedText text={s.reason} /></p>
            <Tex tex={s.after_tex!} block />
            {worked(i + 1)}
            <p className="who"><Status status={s.status} note={s.note} /><span>{s.added_by_us ? "Added by us" : "In the paper"}</span></p>
          </li>
        ))}
      </ol>
      {!added && d.steps.length === 1 && d.steps[0].status !== "verified" && d.steps[0].status !== "numerically_checked" && (
        <p className="plain-note">We couldn't confirm this step.</p>
      )}
      {!!d.conditions?.length && <p className="plain-note">Holds when {d.conditions.join(" and ")}.</p>}
      {ex && <button className="quiet" aria-pressed={numbers} onClick={() => setNumbers(!numbers)}>{numbers ? "Hide numbers" : "Show with numbers"}</button>}
    </div>
  );
}
