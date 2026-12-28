import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  workers: 2, // more than this ran a 16 GB laptop out of memory
  timeout: 40_000,
  use: { baseURL: "http://127.0.0.1:8123", channel: "chrome", viewport: { width: 1360, height: 900 } },
  webServer: {
    command: "uv run --project ../backend --directory ../backend python -m uvicorn app.main:app --port 8123",
    url: "http://127.0.0.1:8123/api/lessons",
    env: { DB_PATH: "e2e-test.sqlite", PYTHONUTF8: "1" },
    timeout: 60_000,
  },
});
