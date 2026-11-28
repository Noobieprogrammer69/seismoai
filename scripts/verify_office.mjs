// Actual upstream UI and real transcript observations. No fabricated workers or requests.
import { chromium } from '@playwright/test';
import { readFile, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const url = process.env.SEISMOAI_OFFICE_URL || 'http://127.0.0.1:4747';
const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: [
  '--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader',
  '--enable-unsafe-swiftshader', '--renderer-process-limit=2',
] });
// --no-sandbox here is the existing container Chromium launch requirement, never a Codex permission flag.
const errors = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on('pageerror', error => errors.push(error.message));
try {
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1800);
  const snapshot = await page.request.get(`${url}/api/snapshot`).then(r => r.json());
  assert.equal(snapshot.demo, false);
  assert.equal(snapshot.control, 'off'); // Explicit readonly observer; no claim of control verification.
  const workers = snapshot.workers.filter(w => w.project === 'seismicAi');
  assert(workers.length > 0, 'No real SeismoAI session detected');
  assert(await page.locator('canvas').count() > 0, 'Official office canvas absent');
  const foreign = await page.request.get(`${url}/api/snapshot`, { headers: { Host: 'untrusted.example' } });
  assert.equal(foreign.status(), 403, 'Foreign Host must be rejected');
  const crossSite = await page.request.post(`${url}/api/control/hire`, {
    headers: { Origin: 'https://untrusted.example', 'Sec-Fetch-Site': 'cross-site' }, data: {},
  });
  assert(crossSite.status() >= 400, 'Cross-site control was accepted');
  const text = (await page.locator('body').innerText()).slice(0, 3000);
  await page.screenshot({ path: '/artifacts/reports/agent-office-desktop.png' });
  await page.locator('ol[aria-label="Recent activity"] button').first().click();
  await page.locator('[aria-label="Worker details"]').waitFor({ state: 'visible' });
  await page.waitForFunction(() => {
    const el = document.querySelector('[aria-label="Worker details"]');
    const bounds = el?.getBoundingClientRect();
    return el && Number(getComputedStyle(el).opacity) > 0.95 && bounds.top >= 0 && bounds.bottom <= innerHeight;
  });
  const inspectedActions = await page.locator('.ins-timeline li').count();
  assert(inspectedActions > 0, 'Real worker action history is missing');
  await page.screenshot({ path: '/artifacts/reports/agent-office-inspector.png' });
  await page.getByRole('button', { name: 'Close inspector', exact: true }).click();
  await page.setViewportSize({ width: 900, height: 700 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: '/artifacts/reports/agent-office-laptop.png' });
  assert.deepEqual(errors, [], 'Office frontend runtime error');
  const report = {
    checked_at: new Date().toISOString(), release: 'theagentoffice@0.3.0', url,
    demo: snapshot.demo, control: snapshot.control, workers: workers.map(w => ({
      id: w.workerId, parent: w.parentId, role: w.role, status: w.status, summary: w.summary,
      recentEdits: w.recentEdits,
    })), page_errors: errors, visible_text: text, foreign_host_status: foreign.status(),
    cross_site_control_status: crossSite.status(),
    inspector_opened: true, inspected_actions: inspectedActions,
    browser_container_resources: {
      memory_limit_bytes: (await readFile('/sys/fs/cgroup/memory.max', 'utf8')).trim(),
      memory_peak_bytes: (await readFile('/sys/fs/cgroup/memory.peak', 'utf8')).trim(),
      memory_events: (await readFile('/sys/fs/cgroup/memory.events', 'utf8')).trim(),
      cpu_limit: (await readFile('/sys/fs/cgroup/cpu.max', 'utf8')).trim(),
      scope: 'This verification container only, not whole-machine peak',
    },
    limitations: ['Readonly observer: launching/approving native CLI sessions not browser-verified',
      'Native CLI initialization and project/global Codex configuration are blocked by this session filesystem policy'],
  };
  await writeFile('/artifacts/reports/agent-office-browser.json', JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
} finally {
  await browser.close();
}
