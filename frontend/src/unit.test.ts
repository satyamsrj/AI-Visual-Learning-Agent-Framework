import { describe, expect, it } from "vitest";
import { fillSlots, show } from "./numbers";
import { nextTime } from "./player/useClock";
import { ticks } from "./stage/Plot";

describe("numbers", () => {
  it("shows short numbers", () => expect([1.8, -16, 0, -0.0000001, 2 / 3, NaN].map(show)).toEqual(["1.8", "-16", "0", "-1.00e-7", "0.67", "undefined"]));
  it("brackets negatives", () => expect(fillSlots("⟦w⟧ \\cdot ⟦x⟧", { w: -1, x: 2 })).toBe("(-1) \\cdot 2"));
});
describe("clock", () => {
  it("waits at an unanswered question", () => expect(nextTime(4.99, 0.05, 10, [5], new Set())).toBe(5));
  it("stays there until it is answered", () => expect(nextTime(5, 0.05, 10, [5], new Set())).toBe(5));
  it("goes on once it is answered", () => expect(nextTime(5, 0.05, 10, [5], new Set([5]))).toBeCloseTo(5.05));
  it("never passes the end", () => expect(nextTime(9.99, 1, 10, [], new Set())).toBe(10));
});
it("picks round axis numbers", () => expect(ticks(-3, 5)).toEqual([-2, 0, 2, 4]));
