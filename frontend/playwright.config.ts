import { defineConfig, devices } from "@playwright/test";

// End-to-end tests run against the full stack on one origin (Caddy on :8080). There is exactly one
// spec, the UJ-5 smoke test (e2e/uj5-smoke.spec.ts), and it runs once on a desktop browser.
export default defineConfig({
  testDir: "e2e",
  // Sign-up, a full analysis (up to 180 s), a chat answer (up to 60 s) and the checks around them.
  timeout: 300_000,
  expect: { timeout: 15_000 },
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1344, height: 900 } } },
  ],
});
