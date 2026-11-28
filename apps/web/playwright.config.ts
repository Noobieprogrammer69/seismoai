import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests',
  outputDir: '../../artifacts/reports/playwright-failures',
  globalSetup: './tests/setup.ts',
  timeout: 45000,
  workers: 1,
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:3100',
    viewport: { width: 1440, height: 1100 },
    screenshot: 'only-on-failure',
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || '/usr/bin/chromium',
      args: [
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--disable-gpu',
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-unsafe-swiftshader',
        '--renderer-process-limit=2',
      ],
    },
  },
  reporter: [['list'], ['json', { outputFile: '../../artifacts/reports/playwright-results.json' }]],
});
