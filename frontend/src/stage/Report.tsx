import { useRef, useState } from "react";

const PROBLEMS = {
  wrong_copy: "It doesn't match the paper",
  wrong_math: "The math is wrong",
  wrong_visual: "The picture is wrong",
  bad_explanation: "The explanation is unclear or wrong",
};

export function Report({ lessonId, targetId, onOpen }: { lessonId: string; targetId: string; onOpen: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [state, setState] = useState<"idle" | "saved" | "failed">("idle");

  async function send(form: FormData) {
    const body = { lesson_id: lessonId, target_id: targetId, problem: form.get("problem"), comment: form.get("comment") };
    const r = await fetch("/api/corrections", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).catch(() => null);
    setState(r?.ok ? "saved" : "failed");
  }
  return (
    <>
      <button className="quiet" onClick={() => { onOpen(); setState("idle"); dialog.current!.showModal(); }}>This looks wrong</button>
      <dialog ref={dialog}>
        {state === "saved" ? (
          <><p>Report saved. A person needs to review it.</p><button onClick={() => dialog.current!.close()}>Close</button></>
        ) : (
          <form action={send}>
            <h3>What looks wrong?</h3>
            {Object.entries(PROBLEMS).map(([k, text], i) => (
              <label key={k}><input type="radio" name="problem" value={k} defaultChecked={!i} /> {text}</label>
            ))}
            <label className="comment">Tell us more<textarea name="comment" maxLength={1000} rows={3} /></label>
            {state === "failed" && <p role="alert">The report wasn't saved. Check that the server is running, then try again.</p>}
            <div className="row"><button type="submit">Save report</button><button type="button" className="quiet" onClick={() => dialog.current!.close()}>Cancel</button></div>
          </form>
        )}
      </dialog>
    </>
  );
}
