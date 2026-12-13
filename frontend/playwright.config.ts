import { defineConfig, devices } from "@playwright/test";

/**
 * Configuration E2E — l'application complète est servie par FastAPI sur une seule origine
 * (build React + API). Démarrer l'application avant de lancer `npm run e2e` :
 *   docker compose up -d      (ou scripts/start.sh)
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8000",
    locale: "fr-FR",
    timezoneId: "Africa/Porto-Novo",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    { name: "desktop", testIgnore: /mobile\.spec\.ts/, use: { ...devices["Desktop Chrome"] } },
    {
      name: "mobile",
      testMatch: /parcours\.mobile\.spec\.ts/,
      use: { ...devices["Pixel 7"] },
    },
  ],
});
