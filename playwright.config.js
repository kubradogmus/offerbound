// Tests serve the folder with scripts/serve.js (no build step) and block every other site.
const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: 'tests',
  timeout: 30000,
  reporter: [['list']],
  webServer: { command: 'node scripts/serve.js', url: 'http://localhost:8123', env: { PORT: '8123' }, reuseExistingServer: true },
  use: {
    viewport: { width: 1280, height: 900 },
    // Use a Chromium you already have (CHROMIUM_PATH), or Playwright's own.
    launchOptions: process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {},
  },
});
