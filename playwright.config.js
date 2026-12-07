// Tests open index.html straight from disk: no server, no build step.
const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: 'tests',
  timeout: 30000,
  reporter: [['list']],
  use: {
    viewport: { width: 1280, height: 900 },
    // Use a Chromium you already have (CHROMIUM_PATH), or Playwright's own.
    launchOptions: process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {},
  },
});
