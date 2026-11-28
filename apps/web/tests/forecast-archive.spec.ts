import { test, expect, type Route } from '@playwright/test';
import type { Forecast } from '../components/types';

type Archive = Forecast & { region: string; bounds: number[] };

test('Region waits for client readiness while real Next JavaScript delivery is held', async ({
  page,
  request,
}) => {
  const scriptPattern = /\/_next\/static\/.*\.js(?:\?.*)?$/;
  let release!: () => void;
  const deliveryGate = new Promise<void>((resolve) => {
    release = resolve;
  });
  const deliveries: Promise<void>[] = [];
  let heldScripts = 0;
  const holdScript = (route: Route) => {
    heldScripts++;
    // Continue the original request unchanged; no script/body/library replacement.
    const delivery = deliveryGate.then(() => route.continue());
    deliveries.push(delivery);
    return delivery;
  };
  const region = page.getByLabel('Region', { exact: true });
  let enabledBeforeHydration = false;
  let earlyValue: string | null = null;
  await page.route(scriptPattern, holdScript);
  try {
    await page.goto('/forecasting', { waitUntil: 'commit' });
    await expect(region).toBeVisible();
    await expect.poll(() => heldScripts).toBeGreaterThan(0);
    enabledBeforeHydration = await region.isEnabled();
    if (enabledBeforeHydration) {
      await region.selectOption('philippines');
      earlyValue = await region.inputValue();
    }
    await page.screenshot({ path: '../../artifacts/reports/region-held-next-js.png', fullPage: true });
  } finally {
    release();
    await Promise.allSettled(deliveries);
    await page.unroute(scriptPattern, holdScript);
  }
  await expect(region).toBeEnabled({ timeout: 25000 });
  await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'supported', {
    timeout: 25000,
  });
  const hydratedValue = await region.inputValue();
  test.info().annotations.push({
    type: 'held-real-next-js',
    description: JSON.stringify({
      held_scripts: heldScripts,
      enabled_before_hydration: enabledBeforeHydration,
      early_value: earlyValue,
      hydrated_value: hydratedValue,
    }),
  });
  expect(enabledBeforeHydration, 'Region must remain disabled until client event handlers are ready').toBe(
    false
  );
  expect(hydratedValue).toBe('global');
  const response = await request.get('/api/forecasts/latest');
  expect(response.status()).toBe(200);
  const archive = (await response.json()) as Archive;
  await region.selectOption(archive.region);
  await expect(region).toHaveValue(archive.region);
  await expect(page.locator('.forecast-cell-list')).toContainText(`${archive.cells!.length} cells`);
});

for (const route of ['/forecasting', '/map?mode=forecast']) {
  test(`real archived configuration can be recovered within ${route}`, async ({ page, request }) => {
    test.setTimeout(90000);
    const response = await request.get('/api/forecasts/latest');
    expect(response.ok()).toBe(true);
    const archive = (await response.json()) as Archive;
    expect(archive.cells!.length).toBeGreaterThan(0);
    expect(archive.valid_from).toBeTruthy();
    expect(archive.expires_at).toBeTruthy();
    const errors: string[] = [];
    const writes: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('request', (request) => {
      if (request.url().includes('/api/') && !['GET', 'HEAD'].includes(request.method()))
        writes.push(request.method() + ' ' + request.url());
    });
    await page.goto(route);
    await expect(page.getByLabel('Region', { exact: true })).toBeEnabled();
    await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'supported');
    await page.getByLabel('Region', { exact: true }).selectOption('global');
    await expect(page.getByLabel('Region', { exact: true })).toHaveValue('global');
    await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'supported');
    await expect(page.locator('.forecast-unavailable')).toBeVisible();
    await expect(page.locator('.forecast-cell-list')).toHaveCount(0);
    await expect(page.locator('.map-shell')).toHaveAttribute('data-ready', 'true', { timeout: 30000 });
    const canvas = await page.locator('.maplibregl-canvas').elementHandle();

    // Start from several unsupported controls; the action restores every archived value.
    await page.getByLabel('Forecast horizon', { exact: true }).selectOption('1');
    await page.getByLabel('Forecast magnitude threshold', { exact: true }).selectOption('6');
    await page.getByLabel('Forecast model', { exact: true }).selectOption('random_forest');
    await page.getByLabel('Spatial resolution', { exact: true }).selectOption('1');
    await page.getByRole('button', { name: 'Show archived forecast', exact: true }).click();
    await expect(page.getByLabel('Region', { exact: true })).toHaveValue(archive.region);
    await expect(page.getByLabel('Forecast horizon', { exact: true })).toHaveValue(
      String(archive.horizon_days)
    );
    await expect(page.getByLabel('Forecast magnitude threshold', { exact: true })).toHaveValue(
      String(archive.magnitude_threshold)
    );
    await expect(page.getByLabel('Forecast model', { exact: true })).toHaveValue(archive.model_id!);
    await expect(page.getByLabel('Spatial resolution', { exact: true })).toHaveValue(
      String(archive.cell_degrees)
    );
    await expect(page.locator('.forecast-unavailable')).toHaveCount(0);
    const cells = page.locator('.forecast-cell-list');
    await expect(cells).toContainText(`${archive.cells!.length} cells`);
    await cells.locator('summary').click();
    expect(await cells.locator('button .mono').allTextContents()).toEqual(
      archive.cells!.map((cell) => cell.id)
    );
    const first = archive.cells![0];
    await cells.locator('button').first().click();
    await expect(page.locator('.cell-probability')).toHaveText((first.probability * 100).toFixed(1) + '%');
    await expect(page.getByLabel('Forecast explanation')).toContainText(
      `${first.bounds[0]}…${first.bounds[2]}° E, ${first.bounds[1]}…${first.bounds[3]}° N`
    );
    const interval = page
      .locator('.inspector-scroll .inspector-note')
      .filter({ hasText: 'Archived probability' });
    await expect(interval.locator('time').nth(0)).toHaveAttribute('dateTime', archive.valid_from!);
    await expect(interval.locator('time').nth(1)).toHaveAttribute('dateTime', archive.expires_at!);
    for (const time of await interval.locator('time').all()) await expect(time).toContainText(/\d{4}.*UTC/);
    await expect(interval).not.toContainText(/next \d+ days/i);
    await expect(page.getByLabel('Forecast horizon')).not.toContainText('Next');
    await expect
      .poll(
        async () => {
          const value = await page.locator('.map-canvas').getAttribute('data-camera');
          if (!value) return false;
          const { center } = JSON.parse(value) as { center: number[] };
          return (
            center[0] >= archive.bounds[0] &&
            center[0] <= archive.bounds[2] &&
            center[1] >= archive.bounds[1] &&
            center[1] <= archive.bounds[3]
          );
        },
        { timeout: 15000 }
      )
      .toBe(true);
    await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 30000 });
    await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', {
      timeout: 30000,
    });
    await expect(page.locator('.maplibregl-canvas')).toHaveCount(1);
    expect(await canvas!.evaluate((element) => element.isConnected)).toBe(true);
    const clock = await page.locator('.toolbar-clock').textContent();
    await expect.poll(() => page.locator('.toolbar-clock').textContent()).not.toBe(clock);
    expect(await canvas!.evaluate((element) => element.isConnected)).toBe(true);
    await expect(interval.locator('time').nth(1)).toHaveAttribute('dateTime', archive.expires_at!);
    await page.screenshot({
      path: `../../artifacts/reports/forecast-archive-${route === '/forecasting' ? 'route' : 'mode'}.png`,
      fullPage: true,
    });
    expect(errors).toEqual([]);
    expect(writes).toEqual([]);
  });
}

test('missing or unsupported archive metadata cannot enable recovery or cells', async ({ page, request }) => {
  test.setTimeout(120000);
  const response = await request.get('/api/forecasts/latest');
  expect(response.ok()).toBe(true);
  const real = (await response.json()) as Archive;
  const cases = [
    { name: 'no archive', payload: { available: false } },
    { name: 'missing region', payload: { ...real, region: undefined } },
    { name: 'missing bounds', payload: { ...real, bounds: undefined } },
    { name: 'wrong supported region', payload: { ...real, region: 'davao' } },
    { name: 'unsupported model', payload: { ...real, model_id: 'unavailable_test_model' } },
    { name: 'unevaluated threshold option', payload: { ...real, magnitude_threshold: 3 } },
    { name: 'unevaluated horizon option', payload: { ...real, horizon_days: 30 } },
    { name: 'unevaluated grid option', payload: { ...real, cell_degrees: 1 } },
    { name: 'missing validity', payload: { ...real, valid_from: undefined } },
    { name: 'invalid validity', payload: { ...real, expires_at: real.valid_from } },
    { name: 'incomplete cells', payload: { ...real, cells: real.cells!.slice(1) } },
    { name: 'duplicate cells', payload: { ...real, cells: real.cells!.map(() => real.cells![0]) } },
    { name: 'malformed cell', payload: { ...real, cells: [null, ...real.cells!.slice(1)] } },
    {
      name: 'reversed probability interval',
      payload: {
        ...real,
        cells: real.cells!.map((cell, i) =>
          i === 0 ? { ...cell, probability_interval95: [0.8, 0.2] } : cell
        ),
      },
    },
  ];
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  for (const fixture of cases) {
    await test.step(fixture.name, async () => {
      // Negative fixtures are confined to this browser route; the actual archive is never written.
      await page.route('**/api/forecasts/latest', (route) => route.fulfill({ json: fixture.payload }));
      await page.goto('/forecasting');
      await page.getByLabel('Region', { exact: true }).selectOption(real.region);
      await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'unavailable');
      await expect(page.locator('.forecast-unavailable')).toContainText(
        'No evaluated, archived forecast exists'
      );
      await expect(page.getByRole('button', { name: 'Show archived forecast', exact: true })).toHaveCount(0);
      await expect(page.locator('.forecast-cell-list')).toHaveCount(0);
      await page.unroute('**/api/forecasts/latest');
    });
  }
  expect(errors).toEqual([]);
});
