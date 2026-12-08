import path from "node:path";

import { expect, test } from "@playwright/test";

// The one end-to-end test (AR-32): the examiner path UJ-5 through Caddy on :8080 against a stack
// started from an unchanged `.env.example` (mock mode). Sign up → New swing → drop ee-01.mp4 →
// the full mock result. Chat is exercised only when GET /api/config says it is on.

const CLIP = process.env.UJ5_CLIP ?? path.resolve(__dirname, "../../samples/ee-01.mp4");
const ANALYSIS_TIMEOUT_MS = 180_000;
const CSRF = { "X-Requested-With": "aicoach" };

const NOTICE = "Generic guidance, not medical advice — see a physiotherapist if you feel pain.";
const FAILURE = "Something went wrong on my side, not with your clip. Nothing was analysed.";

type Config = { chat_enabled: boolean; consent: { text: string; version: string } };

test("UJ-5: sign up, send ee-01.mp4 and get the full mock result", async ({ page }) => {
  let signedUp = false;
  try {
    // Sign up with a unique email and the consent box ticked by its label.
    await page.goto("/signup");
    const config: Config = await (await page.request.get("/api/config")).json();
    const email = `uj5-smoke-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill("uj5-smoke-password");
    await page.getByLabel(config.consent.text, { exact: true }).check();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/swing\/new$/);
    signedUp = true;

    // Drop the clip: on desktop it is sent at once (D1.1).
    await page.getByLabel("Swing clip").setInputFiles(CLIP);

    // Wait for "5 of 5" in the step log, failing at once on a rejection or a failed analysis.
    const done = page.locator('[data-slot="step-progress"]').getByText("5 of 5", { exact: true });
    const rejected = page.getByText("Cannot analyse", { exact: true });
    const failed = page.getByText(FAILURE, { exact: true });
    await expect(done.or(rejected).or(failed).first()).toBeVisible({ timeout: ANALYSIS_TIMEOUT_MS });
    if (await rejected.first().isVisible()) throw new Error('Analysis ended as "Cannot analyse"');
    if (await failed.first().isVisible()) throw new Error('Analysis ended as "Not analysed"');

    // The result surface (no band level or measurement number is assumed).
    await expect(page.getByText("Verified fault", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Early extension").first()).toBeVisible();
    await expect(page.getByText(/confidence: (high|medium|low)/).first()).toBeVisible();
    await expect(page.getByAltText(/\d+(\.\d+)? s/).first()).toBeVisible();
    await expect(page.getByText("Likely cause", { exact: true }).first()).toBeVisible();
    await expect(page.getByText(/^Drill · for /).first()).toBeVisible();
    await expect(page.getByText(/^Mobility · for /).first()).toBeVisible();
    await expect(page.getByText(NOTICE, { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Read my full explanation").first()).toBeVisible();
    await expect(page.getByText("In your swing library").first()).toBeVisible();
    await expect(page.getByText("Mock mode", { exact: true }).first()).toBeVisible();

    // Chat: the first suggested question gets a coach answer with a "Based on:" footnote; with
    // chat off there is no composer and no "Ask the coach" chip.
    if (config.chat_enabled) {
      const basedOn = page.getByText("Based on:");
      const before = await basedOn.count();
      await page.getByRole("list", { name: "Suggested questions" }).getByRole("button").first().click();
      await expect(basedOn).toHaveCount(before + 1, { timeout: 60_000 });
    } else {
      await expect(page.getByPlaceholder("Ask about this result…")).toHaveCount(0);
      await expect(page.getByText("Ask the coach", { exact: true })).toHaveCount(0);
    }
  } finally {
    // Delete the test account, pass or fail, once it exists.
    if (signedUp) {
      const response = await page.request.delete("/api/me", { headers: CSRF });
      expect(response.status()).toBe(204);
    }
  }
});
