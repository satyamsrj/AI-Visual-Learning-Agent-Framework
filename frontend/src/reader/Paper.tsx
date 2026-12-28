import { useEffect, useRef } from "react";
import { MixedText, Tex } from "../Tex";
import type { Block } from "../types.gen";

type Props = {
  blocks: Block[];
  current: string;
  linked: Set<string>;
  follow: boolean;
  onOpen: (blockId: string) => void;
  onUserScroll: () => void;
};

export function Paper({ blocks, current, linked, follow, onOpen, onUserScroll }: Props) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = box.current?.querySelector<HTMLElement>(`[data-block="${current}"]`);
    if (!follow || !el || !box.current) return;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const top = el.offsetTop - box.current.clientHeight / 2 + el.clientHeight / 2;
    box.current.scrollTo({ top, behavior: calm ? "auto" : "smooth" });
  }, [current, follow]);

  // Only real user input turns following off, so our own scrolling can't cause a loop.
  return (
    <div className="paper" ref={box} tabIndex={0} aria-label="The paper" onWheel={onUserScroll} onTouchMove={onUserScroll}>
      <article>
        {blocks.map((b) => {
          const here = b.id === current ? " is-current" : "";
          if (b.kind === "heading") return <h2 key={b.id}><MixedText text={b.tex} /></h2>;
          if (b.kind === "paragraph") return <p key={b.id} data-block={b.id}><MixedText text={b.tex} /></p>;
          const body = <Tex tex={b.tex} block />;
          return linked.has(b.id) ? (
            <button key={b.id} data-block={b.id} className={"equation linked" + here} onClick={() => onOpen(b.id)}
              aria-current={b.id === current} title="Open the lesson for this equation">{body}</button>
          ) : (
            <div key={b.id} data-block={b.id} className={"equation" + here}>{body}</div>
          );
        })}
      </article>
    </div>
  );
}
