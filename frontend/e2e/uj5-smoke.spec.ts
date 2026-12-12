import path from "node:path";

import { expect, type Locator, test } from "@playwright/test";

// The one end-to-end test (AR-32): the examiner path UJ-5 through Caddy on :8080 against a stack
// started from an unchanged `.env.example` (mock mode). Sign up → New swing → drop ott-01.mp4 →
// the full verified mock result. Chat is exercised only when GET /api/config says it is on.
// The examiner starts with ott-01.mp4 (decided by the author 2026-12-12): since Story 8.4 early
// extension is `possible_only` (FR-9), so ee-01.mp4 only shows "No verified fault found", while
// ott-01.mp4 shows the verified result with its fault chain, drill and mobility exercise.

const CLIP = process.env.UJ5_CLIP ?? path.resolve(__dirname, "../../samples/ott-01.mp4");
const ANALYSIS_TIMEOUT_MS = 180_000;
const CSRF = { "X-Requested-With": "aicoach" };

const FAILURE = "Something went wrong on my side, not with your clip. Nothing was analysed.";

type Config = { chat_enabled: boolean; consent: { text: string; version: string } };

/** The first visible match (the phone header repeats some lines, hidden on desktop). */
const shown = (locator: Locator) => locator.filter({ visible: true }).first();

test("UJ-5: sign up, send ott-01.mp4 and get the verified mock result", async ({ page }) => {
  let signedUp = false;
  try {
    // Open the landing page and reach sign-up through its "Create account" link.
    await page.goto("/");
    await shown(page.getByRole("link", { name: "Create account", exact: true })).click();
    await expect(page).toHaveURL(/\/signup$/);

    // Sign up with a unique email and the consent box ticked by its label.
    const config: Config = await (await page.request.get("/api/config")).json();
    const email = `uj5-smoke-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill("uj5-smoke-password");
    await page.getByLabel(config.consent.text, { exact: true }).check();
    // The account exists once the API accepts it, even if the redirect then fails.
    const signup = page.waitForResponse(
      (response) => response.url().endsWith("/api/auth/signup") && response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Create account" }).click();
    signedUp = (await signup).ok();
    await expect(page).toHaveURL(/\/swing\/new$/);

    // Drop the clip: on desktop it is sent at once (D1.1).
    await page.getByLabel("Swing clip", { exact: true }).setInputFiles(CLIP);

    // Wait for "5 of 5" in the step log, failing at once on a rejection or a failed analysis.
    const done = page.locator('[data-slot="step-progress"]').getByText("5 of 5", { exact: true });
    const rejected = page.getByText("Cannot analyse", { exact: true });
    const failed = page.getByText(FAILURE, { exact: true });
    await expect(shown(done.or(rejected).or(failed))).toBeVisible({ timeout: ANALYSIS_TIMEOUT_MS });
    if (await shown(rejected).isVisible()) throw new Error('Analysis ended as "Cannot analyse"');
    if (await shown(failed).isVisible()) throw new Error('Analysis ended as "Not analysed"');

    // The verified result surface (no band level or measurement number is assumed): over the top
    // with its confidence band, the fault chain's likely cause, key frames, the template explanation
    // with its feel cue, one drill and one mobility exercise with the medical notice.
    await expect(shown(page.getByText("Verified fault", { exact: true }))).toBeVisible();
    // Visible only: the landing page, kept hidden in <Activity>, has its own "No verified fault found".
    await expect(page.getByText("No verified fault found", { exact: true }).filter({ visible: true })).toHaveCount(0);
    await expect(shown(page.getByText("Verdict · Over the top", { exact: true }))).toBeVisible();
    await expect(shown(page.getByText(/confidence: (high|medium|low)/))).toBeVisible();
    await expect(shown(page.getByText("Likely cause", { exact: true }))).toBeVisible();
    await expect(shown(page.getByAltText(/\d+(\.\d+)? s/))).toBeVisible();
    await expect(shown(page.getByText("Read my full explanation"))).toBeVisible();
    await expect(shown(page.getByText(/^Feel cue/))).toBeVisible();
    await expect(shown(page.getByText("Drill · for over the top", { exact: true }))).toBeVisible();
    await expect(shown(page.getByText("Mobility · for the likely cause", { exact: true }))).toBeVisible();
    await expect(
      shown(page.getByText("Generic guidance, not medical advice — see a physiotherapist if you feel pain.")),
    ).toBeVisible();
    await expect(shown(page.getByText("In your swing library"))).toBeVisible();
    await expect(shown(page.getByText("Mock mode", { exact: true }))).toBeVisible();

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
      // Soft, so a failed cleanup is reported without hiding the error that ended the test.
      expect.soft(response.status()).toBe(204);
    }
  }
});
