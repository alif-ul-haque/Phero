import { defineConfig } from "@playwright/test";

/* Browser tests of the whole app (QA-01).
     npm run e2e                                      builds the app, browser-only mode, needs no server
     BASE_URL=http://localhost:5173 npm run e2e       against a running demo with the real models
   The second way needs fresh sample data, because every demo pile can be paid only once:
   bash infra/scripts/demo_local.sh reset */

const running = process.env.BASE_URL;
const PORT = 5175;
const SITE = "node_modules/.e2e-site";
const baseURL = running ?? `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "e2e",
  outputDir: "node_modules/.e2e",
  timeout: running ? 150_000 : 60_000,
  expect: { timeout: 15_000 },
  workers: running ? 1 : undefined, // one database: the tests must not get in each other's way
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    baseURL,
    // The app starts in Bangla. The tests read the English texts, as a person who chose English.
    storageState: { cookies: [], origins: [{ origin: new URL(baseURL).origin, localStorage: [{ name: "phero.lang", value: "en" }] }] },
    channel: process.env.CI ? undefined : "chrome",
    screenshot: "only-on-failure",
  },
  webServer: running
    ? undefined
    : {
        command: `npx vite build --outDir ${SITE} --emptyOutDir && npx vite preview --outDir ${SITE} --port ${PORT} --strictPort`,
        port: PORT,
        env: { VITE_DATA_MODE: "local" },
      },
});
