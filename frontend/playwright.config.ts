import { defineConfig, devices } from "@playwright/test";

// End-to-end tests run against the full stack on one origin (Caddy on :8080).
// No tests yet: the UJ-5 smoke test arrives in Epic 8.
export default defineConfig({
  testDir: "e2e",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1344, height: 900 } } },
    { name: "phone", use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } } },
  ],
});
