import { expect, test } from "@playwright/test";

test("level panel sits beside auction analytics on the synthetic fixture", async ({ page }) => {
  test.skip(process.env.NQ_BROWSER_FIXTURE !== "1", "Requires the formula-only terminal fixture");
  await page.addInitScript(() => {
    localStorage.setItem("nq:v3:workspace", JSON.stringify({
      version: 3,
      workspace: { contract: "NQH26", session: "2026-03-13", frame: "1m", display: "RTH" },
    }));
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Auction analytics", exact: true }).click();
  await expect(page.locator("#auction-tools")).toBeVisible();
  await page.getByRole("button", { name: "Level intelligence", exact: true }).click();
  const panel = page.getByTestId("level-panel");
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("Previous RTH high");
  await expect(panel).toContainText("Counts and distances only");
  await expect(panel.getByTestId("level-previous_rth_high")).toContainText("complete");
  await expect(panel.getByTestId("level-overnight_high")).toBeVisible();
  if (process.env.NQ_LIE_SCREENSHOT)
    await page.screenshot({ path: process.env.NQ_LIE_SCREENSHOT, fullPage: true });
});
