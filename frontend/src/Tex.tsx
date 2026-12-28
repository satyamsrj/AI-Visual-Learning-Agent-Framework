import katex from "katex";
import { useMemo } from "react";
import macros from "./katex-macros.json";

export function Tex({ tex, block = false }: { tex: string; block?: boolean }) {
  const html = useMemo(
    () => katex.renderToString(tex, { throwOnError: false, displayMode: block, trust: false, maxExpand: 200, macros: { ...macros } }),
    [tex, block],
  );
  return <span className={block ? "tex-block" : undefined} dangerouslySetInnerHTML={{ __html: html }} />;
}

/** Text with $inline math$. */
export function MixedText({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\$[^$]+\$)/).map((part, i) =>
        part.length > 2 && part.startsWith("$") ? <Tex key={i} tex={part.slice(1, -1)} /> : <span key={i}>{part}</span>,
      )}
    </>
  );
}
