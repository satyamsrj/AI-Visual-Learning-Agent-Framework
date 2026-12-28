export type Values = Record<string, number>;
export type Fns = Record<string, (...args: number[]) => number>;

export function show(v: number): string {
  if (!Number.isFinite(v)) return "undefined";
  const text = Math.abs(v) >= 1e6 || (v !== 0 && Math.abs(v) < 0.005) ? v.toPrecision(3) : String(+v.toFixed(2));
  return text === "-0" ? "0" : text;
}

/** For reading, with a real minus sign. */
export const pretty = (v: number) => show(v).replace("-", "−");

/** Put numbers into LaTeX slots such as ⟦w⟧. Negative numbers get brackets. */
export function fillSlots(tex: string, values: Values): string {
  return tex.replace(/⟦(\w+)⟧/g, (_, name: string) => {
    const text = show(values[name]);
    return text.startsWith("-") ? `(${text})` : text;
  });
}

export function call(fns: Fns, name: string, args: string[], values: Values): number {
  return fns[name](...args.map((a) => values[a]));
}
