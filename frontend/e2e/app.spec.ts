import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const beat = (page: Page, name: string) => page.getByRole("navigation").getByRole("button", { name }).click();
const toEnd = async (page: Page) => {
  const at = page.getByLabel("Lesson position");
  await at.fill((await at.getAttribute("max"))!);
};
const setSlider = (page: Page, name: string, value: number) => page.getByLabel(`${name} value`, { exact: true }).fill(String(value));

test.beforeEach(async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(errors).toEqual([]);
});

test("plays, asks before revealing, and highlights the source", async ({ page }) => {
  await expect(page.locator(".equation.is-current")).toHaveCount(1);
  await expect(page.locator("[data-tangent]")).toHaveCount(0);
  await page.getByLabel("Speed").selectOption("1.5");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByTestId("subtitle")).toContainText("how wrong the model is");
  await expect(page.getByTestId("subtitle")).toContainText("the error is 16.", { timeout: 15_000 });
  await expect(page.getByTestId("probe")).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("[data-tangent]")).toHaveCount(0);
  await expect(page.getByTestId("subtitle")).toHaveText("Your turn. Answer the question below.");
  await expect(page.getByTestId("slope")).toHaveCount(0); // it would give the answer away
  await page.getByRole("button", { name: "Right" }).click();
  await expect(page.getByTestId("probe")).toContainText("Yes.");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.locator("[data-tangent]")).toHaveCount(1);
  await expect(page.getByTestId("slope")).toHaveText("−16");
});

test("task is finished by moving the point", async ({ page }) => {
  await toEnd(page);
  await expect(page.getByTestId("task")).toContainText("Your turn");
  await setSlider(page, "w", 3);
  await expect(page.getByTestId("task")).toContainText("The slope is zero here");
  await expect(page.getByTestId("height")).toHaveText("0");
});

test("the point can be dragged and moved by keyboard", async ({ page }) => {
  await toEnd(page);
  const box = (await page.locator(".plot svg").boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.4, box.y + 50);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.7, box.y + 50, { steps: 4 });
  await page.mouse.up();
  const v = page.getByLabel("w value", { exact: true });
  expect(Number(await v.inputValue())).toBeGreaterThan(2);
  const before = await v.inputValue();
  await page.getByLabel("w slider").focus();
  await page.keyboard.press("ArrowLeft");
  expect(Number(await v.inputValue())).toBeLessThan(Number(before));
});

test("skipped steps and worked numbers follow the sliders", async ({ page }) => {
  await page.getByText("Why? Show the steps the paper skipped").click();
  await expect(page.locator(".steps li.pencil")).toHaveCount(2);
  await expect(page.locator(".steps li.ink")).toHaveCount(2);
  await page.getByRole("button", { name: "Show with numbers" }).click();
  const values = () => page.locator(".worked").evaluateAll((els) => els.map((e) => Number(e.getAttribute("data-value"))));
  expect(await values()).toEqual([16, 16, -16, -16]);
  await setSlider(page, "w", 2);
  expect(await values()).toEqual([4, 4, -8, -8]);
});

test("gradient descent steps downhill", async ({ page }) => {
  await beat(page, "Walking downhill");
  await page.getByRole("button", { name: "Take a step" }).click();
  await expect(page.getByLabel("w value", { exact: true })).toHaveValue("1.8");
  await page.getByRole("button", { name: "Take a step" }).click();
  await expect(page.getByLabel("w value", { exact: true })).toHaveValue("2.28");
});

test("each line appears with its own sentence", async ({ page }) => {
  await beat(page, "Where does that slope");
  const seen = async () => [await page.locator(".steps li:not(.waiting)").count() - 1, await page.locator(".steps li.now .reason").allTextContents(), await page.getByTestId("subtitle").textContent()];
  const steps = [];
  for (let i = 0; i < 5; i++) {
    steps.push(await seen());
    await page.keyboard.press("ArrowRight");
  }
  expect(steps).toEqual([
    [0, [], "The paper jumps straight to the answer."],
    [0, [], "We put back the steps it skipped."],
    [1, ["Expand the square"], "First we expand the square."],
    [2, ["Take the slope of each part with respect to w"], "Then we take the slope of each part."],
    [3, ["Take out the common factor 2x"], "Last, we take out the common factor."],
  ]);
});

test("moving back undoes what was drawn", async ({ page }) => {
  await beat(page, "Walking downhill");
  await toEnd(page);
  const w = page.getByLabel("w value", { exact: true });
  await expect(w).toHaveValue("1.8");
  await expect(page.locator(".past")).toHaveCount(1);
  await page.getByLabel("Lesson position").fill("0");
  await expect(w).toHaveValue("1");
  await expect(page.locator(".past")).toHaveCount(0);
});

test("steps that are too big are explained", async ({ page }) => {
  await beat(page, "Walking downhill");
  await setSlider(page, "learning rate", 0.3);
  for (let i = 0; i < 4; i++) await page.getByRole("button", { name: "Take a step" }).click();
  await expect(page.getByText("Try a smaller learning rate.")).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByLabel("learning rate value")).toHaveValue("0.05");
  await expect(page.getByLabel("w value", { exact: true })).toHaveValue("1");
});

test("keyboard, typing numbers, and going on after an answer", async ({ page }) => {
  const at = page.getByLabel("Lesson position"), y = page.getByLabel("y value", { exact: true });
  await page.locator("body").press(" ");
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();
  await page.locator("body").press(" ");
  await y.click();
  await y.press("Control+a");
  await y.pressSequentially("10"); // the 1 is out of range on its own
  await expect(y).toHaveValue("10");
  await expect(page.getByTestId("subtitle")).toContainText("You changed the numbers.");
  await at.focus();
  for (let i = 0; i < 9 && !(await page.getByTestId("probe").count()); i++) {
    await page.locator("h1").focus();
    await page.keyboard.press("ArrowRight");
  }
  await expect(y).toHaveValue("6");
  await page.getByRole("button", { name: "Left", exact: true }).click();
  await expect(page.getByTestId("probe")).toContainText("Not quite.");
  const before = Number(await at.inputValue());
  await page.getByRole("button", { name: "Play", exact: true }).click(); // Play works as well as Continue
  await expect.poll(async () => Number(await at.inputValue())).toBeGreaterThan(before + 0.3);
});

test("the next idea starts at the top, keeps the speed, and subtitles stay in view", async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 640 });
  await page.getByLabel("Speed").selectOption("1.25");
  await page.locator(".lesson").evaluate((e) => e.scrollTo(0, 9999));
  await page.getByRole("button", { name: "This looks wrong" }).scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Next idea" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Where does that slope come from?");
  expect(await page.locator(".lesson").evaluate((e) => e.scrollTop)).toBe(0);
  await expect(page.getByLabel("Speed")).toHaveValue("1.25");
  await toEnd(page);
  await page.getByRole("button", { name: "Show with numbers" }).click();
  await page.locator(".lesson").evaluate((e) => e.scrollTo(0, 0));
  await expect(page.getByTestId("subtitle")).toBeInViewport({ ratio: 1 });
});

for (const height of [680, 760, 900]) {
  test(`subtitles never cover the picture at ${height}px high`, async ({ page }) => {
    await page.setViewportSize({ width: 1200, height });
    const plot = (await page.locator(".plot svg").boundingBox())!, dock = (await page.locator(".dock").boundingBox())!;
    expect(plot.y + plot.height).toBeLessThanOrEqual(dock.y);
  });
}

test("matrix steps are labelled tested, not proved", async ({ page }) => {
  await beat(page, "Many weights");
  await toEnd(page);
  await expect(page.locator(".steps .status.numerically_checked")).toHaveCount(3);
  await expect(page.locator(".steps .status.verified")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Show with numbers" })).toHaveCount(0);
});

test("all math on every page is drawn", async ({ page }) => {
  for (const b of await page.getByRole("navigation").getByRole("button").all()) {
    await b.click();
    await toEnd(page);
    await expect(page.locator(".katex-error")).toHaveCount(0);
  }
});

test("simpler words, following, and reports", async ({ page }) => {
  await page.getByRole("button", { name: "Explain simpler" }).click();
  await expect(page.getByTestId("subtitle")).toContainText("bigger mistake");
  await page.locator(".paper").hover();
  await page.mouse.wheel(0, 200);
  await page.getByRole("button", { name: "Follow the lesson" }).click();
  await expect(page.getByRole("button", { name: "Follow the lesson" })).toHaveCount(0);
  await page.getByRole("button", { name: "This looks wrong" }).click();
  await page.getByLabel("The math is wrong").check();
  await page.getByRole("button", { name: "Save report" }).click();
  await expect(page.getByText("Report saved.")).toBeVisible();
});

/** Reads the drawn curve, using the axis labels as the ruler, and compares it with Python. */
test("drawn curves match Python", async ({ page, request }) => {
  const lesson = await (await request.get("/api/lessons/demo")).json();
  const settings = [{}, { w: -1 }, { x: 0.5 }, { x: -2 }, { x: 4, y: 3 }, { y: 9.5 }, { x: 3, y: 2 }, { w: 4, x: 1, y: 2 }] as Record<string, number>[];
  const jobs = [], drawn = [];
  for (const title of ["How wrong is the model?", "Walking downhill"]) {
    const claim = lesson.claims[lesson.beats.findIndex((b: { title: string }) => b.title === title)];
    for (const s of settings) {
      await page.goto("/");
      await beat(page, title);
      await setSlider(page, "y", 5); // any change turns on exploring, which shows the whole plot
      for (const [k, v] of Object.entries({ y: 6, ...s })) {
        await setSlider(page, k, v);
        await expect(page.getByLabel(`${k} value`, { exact: true })).toHaveValue(String(v));
      }
      const got = await page.locator(".plot svg").evaluate((svg) => {
        const ruler = (axis: string) => {
          const t = [...svg.querySelectorAll(`[data-axis="${axis}"]`)].map((g) => {
            const l = g.querySelector("line")!;
            return [Number(l.getAttribute(axis === "x" ? "x1" : "y1")), Number(g.querySelector("text")!.textContent!.replace("−", "-"))];
          });
          const [a, b] = [t[0], t.at(-1)!];
          return (p: number) => a[1] + ((p - a[0]) * (b[1] - a[1])) / (b[0] - a[0]);
        };
        const rx = ruler("x"), ry = ruler("y"), n = (el: Element, a: string) => Number(el.getAttribute(a));
        const d = svg.querySelector("[data-curve]")!.getAttribute("d")!;
        const curve = [...d.matchAll(/[ML]([-\d.]+),([-\d.]+)/g)].map((m) => [rx(+m[1]), ry(+m[2])]);
        const c = svg.querySelector("[data-point]")!, t = svg.querySelector("[data-tangent]");
        return {
          curve: [...curve, [rx(n(c, "cx")), ry(n(c, "cy"))]], onePixel: Math.abs(ry(0) - ry(1)),
          slope: t && [rx(n(c, "cx")), (ry(n(t, "y2")) - ry(n(t, "y1"))) / (rx(n(t, "x2")) - rx(n(t, "x1")))],
        };
      });
      const values = { w: 1, x: 2, y: 6, ...s };
      const base = { symbols: claim.symbols, values, x: "w" };
      jobs.push({ ...base, expr: claim.lhs, xs: got.curve.map((p) => p[0]) }, { ...base, expr: claim.rhs, xs: got.slope ? [got.slope[0]] : [] });
      drawn.push(got);
    }
  }
  const python: number[][] = JSON.parse(
    execFileSync("uv", ["run", "--project", "../backend", "--directory", "../backend", "python", "-m", "evals.expected"], { input: JSON.stringify(jobs) }).toString(),
  );
  let points = 0, slopes = 0, worst = 0, worstSlope = 0;
  drawn.forEach((g, i) => {
    g.curve.forEach((p, k) => { points++; worst = Math.max(worst, Math.abs(p[1] - python[2 * i][k]) / g.onePixel); });
    if (g.slope) { slopes++; worstSlope = Math.max(worstSlope, Math.abs(g.slope[1] - python[2 * i + 1][0])); }
  });
  mkdirSync("../backend/evals/results", { recursive: true });
  writeFileSync("../backend/evals/results/on_screen.json", JSON.stringify({ settings: drawn.length, points, worst_error_px: worst, slopes, worst_slope_error: worstSlope }, null, 1));
  expect(points).toBeGreaterThan(2000);
  expect(slopes).toBe(8);
  expect(worst).toBeLessThan(1);
  expect(worstSlope).toBeLessThan(0.02);
});

for (const width of [390, 860, 1100, 1360, 1800]) {
  test(`labels don't overlap at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const title of ["How wrong is the model?", "Walking downhill"]) {
      await beat(page, title);
      await toEnd(page);
      const bad = await page.locator(".plot svg").evaluate((svg) => {
        const box = svg.getBoundingClientRect();
        const r = [...svg.querySelectorAll("[data-label]")].map((e) => ({ t: e.textContent, b: e.getBoundingClientRect() }));
        const out = r.filter(({ b }) => b.left < box.left - 1 || b.right > box.right + 1 || b.top < box.top - 1 || b.bottom > box.bottom + 1).map((x) => "cut " + x.t);
        r.forEach((p, i) => r.slice(i + 1).forEach((q) => {
          if (p.b.left < q.b.right && q.b.left < p.b.right && p.b.top < q.b.bottom && q.b.top < p.b.bottom) out.push(`${p.t} over ${q.t}`);
        }));
        return out;
      });
      expect(bad).toEqual([]);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}
