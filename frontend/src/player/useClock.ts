import { useCallback, useEffect, useRef, useState } from "react";

/** The one playback clock. Everything else reads `time`; only this hook changes it. */
export function useClock(end: number, stops: number[], speed: number) {
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const passed = useRef(new Set<number>());

  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const id = setInterval(() => {
      const now = performance.now();
      const step = ((now - last) / 1000) * speed;
      last = now;
      setTime((t) => nextTime(t, step, end, stops, passed.current));
    }, 50);
    return () => clearInterval(id);
  }, [playing, speed, end, stops]);

  useEffect(() => {
    const away = () => document.hidden && setPlaying(false);
    document.addEventListener("visibilitychange", away);
    return () => document.removeEventListener("visibilitychange", away);
  }, []);

  useEffect(() => {
    if (time >= end || (stops.includes(time) && !passed.current.has(time))) setPlaying(false);
  }, [time, end, stops]);

  const seek = useCallback((t: number) => setTime(Math.max(0, t)), []);
  const reset = useCallback(() => {
    passed.current.clear();
    setTime(0);
  }, []);
  const passStop = useCallback((t: number) => {
    passed.current.add(t);
    setPlaying(true);
  }, []);
  return { time, playing, setPlaying, seek, reset, passStop, ended: time >= end };
}

/** Moves forward, but never past a stop that hasn't been answered yet. */
export function nextTime(t: number, step: number, end: number, stops: number[], passed: Set<number>): number {
  const stop = stops.find((s) => !passed.has(s) && t <= s && t + step >= s);
  return Math.min(stop ?? t + step, end);
}
