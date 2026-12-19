import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 60_000,
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "apps/api/.venv/Scripts/python.exe -m uvicorn signallens.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/healthz",
      cwd: "../../",
      reuseExistingServer: true,
      timeout: 60_000,
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});