import { defineConfig } from '@playwright/test'

/** End-to-end tests (SRS 10). They drive the real frontend against a real API on the local test database, never the
 *  shared cloud database. Start the stack first (tika_tracker_backend/docs/LOCAL_SETUP.md, "End-to-end tests"), then
 *  `npm run e2e`. Tests share one database, so they run one at a time and clean up what they add. */
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5174',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
})
