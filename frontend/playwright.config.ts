import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests against the real API (fresh SQLite database with seed data) and a
 * production build of the web app:
 *   npm run build:e2e && npm run e2e
 * Set PW_CHROMIUM_PATH to use an already installed Chromium.
 */
const API_PORT = 8100;
const WEB_PORT = 3100;
export const JWT_SECRET = "e2e-secret-at-least-32-bytes-long!!!";

const launchOptions = process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "off",
    launchOptions,
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], launchOptions } },
    { name: "mobile", use: { ...devices["Pixel 7"], launchOptions }, testMatch: /public\.spec/ },
  ],
  webServer: [
    {
      command: `cd ../backend && python -m app.e2e_db && python -m uvicorn app.main:app --port ${API_PORT}`,
      url: `http://localhost:${API_PORT}/healthz`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: {
        FF_DATABASE_URL: "sqlite:////tmp/fightfinder-e2e.db",
        FF_JWT_SECRET: JWT_SECRET,
        FF_ADMIN_EMAILS: '["admin@e2e.test"]',
        FF_PUBLIC_WEB_URL: `http://localhost:${WEB_PORT}`,
        FF_EMAIL_BACKEND: "console",
        PATH: process.env.E2E_PYTHON_BIN ? `${process.env.E2E_PYTHON_BIN}:${process.env.PATH}` : (process.env.PATH ?? ""),
      },
    },
    {
      command: `npm run start -- --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}/hu`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: { API_URL: `http://localhost:${API_PORT}`, SITE_URL: `http://localhost:${WEB_PORT}`, MAP_STYLE_URL: "data:," },
    },
  ],
});
