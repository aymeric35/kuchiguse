import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:8011",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command: "DEMO_MODE=true .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8011",
    cwd: "..",
    url: "http://127.0.0.1:8011/api/clusters",
    reuseExistingServer: !process.env.CI,
    timeout: 30000,
  },
});
