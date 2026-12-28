/** Makes the paper's figures: FIGURES=1 npx playwright test figures */
import { test } from "@playwright/test";

test.skip(!process.env.FIGURES, "only when making figures");
test.use({ deviceScaleFactor: 2, viewport: { width: 1200, height: 760 } });

test("figures", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { level: 1 }).waitFor();
  const at = page.getByLabel("Lesson position");
  await at.fill("9");
  await at.blur();
  await page.waitForTimeout(400);
  await page.screenshot({ path: "../paper/figures/player.png" });
  await page.getByRole("navigation").getByRole("button", { name: "Where does that slope" }).click();
  await at.fill((await at.getAttribute("max"))!);
  await page.getByRole("button", { name: "Show with numbers" }).click();
  await page.waitForTimeout(400);
  await page.addStyleTag({ content: ".dock { position: static !important; }" }); // it would cover the steps
  await page.locator(".steps ol").screenshot({ path: "../paper/figures/steps.png" });
});
