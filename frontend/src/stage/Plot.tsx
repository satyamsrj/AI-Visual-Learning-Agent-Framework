import { useRef, type PointerEvent } from "react";
import { Tex } from "../Tex";
import { call, pretty, show, type Fns, type Values } from "../numbers";
import type { DescentStepper, TangentExplorer } from "../types.gen";

const W = 640, H = 380, PAD = { left: 52, right: 16, top: 16, bottom: 40 };

export function ticks(lo: number, hi: number, about = 6): number[] {
  const raw = (hi - lo) / about;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((k) => k * power).find((s) => s >= raw)!;
  const out = [];
  for (let k = Math.ceil(lo / step); k * step <= hi + 1e-9; k++) out.push(+(k * step).toPrecision(12));
  return out;
}

type Props = {
  visual: TangentExplorer | DescentStepper;
  fns: Fns;
  values: Values;
  trail: number[];
  shown: Set<string>;
  onMove: (x: number) => void;
};

export function Plot({ visual: v, fns, values, trail, shown, onMove }: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const [x0, x1] = v.x_range as [number, number];
  const [y0, y1] = v.y_range as [number, number];
  const sx = (x: number) => PAD.left + ((x - x0) / (x1 - x0)) * (W - PAD.left - PAD.right);
  const sy = (y: number) => H - PAD.bottom - ((y - y0) / (y1 - y0)) * (H - PAD.top - PAD.bottom);
  const f = (x: number) => call(fns, v.fn, v.args, { ...values, [v.x_symbol]: x });

  let path = "";
  for (let i = 0, pen = "M"; i <= 160; i++) {
    const x = x0 + ((x1 - x0) * i) / 160, y = f(x);
    if (Number.isFinite(y)) (path += `${pen}${sx(x).toFixed(2)},${sy(y).toFixed(2)}`), (pen = "L");
    else pen = "M";
  }
  const x = values[v.x_symbol], y = f(x);
  const slope = call(fns, v.slope_fn, v.args, values);
  const showPoint = shown.has("show_point"), showSlope = shown.has("show_tangent") || v.template === "DescentStepper";
  const outside = showPoint && (x < x0 || x > x1 || y < y0 || y > y1);
  const line = (at: number) => sy(y + slope * (at - x));

  const drag = (e: PointerEvent) => {
    if (e.buttons !== 1) return;
    const px = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.current!.getScreenCTM()!.inverse()).x;
    const at = x0 + ((px - PAD.left) / (W - PAD.left - PAD.right)) * (x1 - x0);
    onMove(Math.min(v.point.max, Math.max(v.point.min, +at.toFixed(2))));
  };

  return (
    <div className="plot">
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img"
        aria-label={`Curve.${showPoint ? ` At ${v.x_symbol} = ${pretty(x)} the height is ${pretty(y)}.` : ""}${showPoint && showSlope ? ` The slope is ${pretty(slope)}.` : ""}`}
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); drag(e); }} onPointerMove={drag}>
        <clipPath id="area"><rect x={PAD.left} y={PAD.top} width={W - PAD.left - PAD.right} height={H - PAD.top - PAD.bottom} /></clipPath>
        {ticks(x0, x1).map((t) => (
          <g key={"x" + t} className="tick" data-axis="x" data-value={t}>
            <line x1={sx(t)} x2={sx(t)} y1={PAD.top} y2={H - PAD.bottom} />
            <text x={sx(t)} y={H - PAD.bottom + 18} textAnchor="middle" data-label>{pretty(t)}</text>
          </g>
        ))}
        {ticks(y0, y1).map((t) => (
          <g key={"y" + t} className="tick" data-axis="y" data-value={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={sy(t)} y2={sy(t)} />
            <text x={PAD.left - 8} y={sy(t) + 4} textAnchor="end" data-label>{pretty(t)}</text>
          </g>
        ))}
        <g clipPath="url(#area)">
          {shown.has("show_curve") && <path className="curve" d={path} data-curve />}
          {shown.has("show_tangent") && <line className="tangent" data-tangent x1={sx(x0)} x2={sx(x1)} y1={line(x0)} y2={line(x1)} />}
          {trail.length > 1 && <polyline className="trail" points={trail.map((t) => `${sx(t)},${sy(f(t))}`).join(" ")} />}
          {trail.slice(0, -1).map((t, i) => <circle key={i} className="past" cx={sx(t)} cy={sy(f(t))} r={4} />)}
        </g>
        {showPoint && Number.isFinite(y) && <circle className="point" data-point cx={sx(x)} cy={sy(y)} r={9} />}
      </svg>
      <p className="readout">
        <Tex tex={`${v.x_label} = ${show(x)}`} />
        {showPoint && <span>height <b data-testid="height">{pretty(y)}</b></span>}
        {showPoint && showSlope && <span>slope <b data-testid="slope">{pretty(slope)}</b></span>}
      </p>
      {outside && <p className="plain-note" role="status">{trail.length > 1
        ? "The steps are too big, so the point left the picture. Try a smaller learning rate."
        : `The point is outside the picture. Its height is ${pretty(y)}.`}</p>}
      <p className="axis-note">Across: <Tex tex={v.x_label} />. Up: <Tex tex={v.y_label} />.</p>
    </div>
  );
}
