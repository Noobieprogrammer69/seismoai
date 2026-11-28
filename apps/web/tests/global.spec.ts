import { test, expect } from '@playwright/test';

test('native globe renders worldwide geography and preserves linked state across projection and themes', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/map');
  await expect(page.getByLabel('Region', { exact: true })).toHaveValue('global');
  await expect(page.getByLabel('Earth projection')).toHaveValue('globe');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.event-row').first()).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-globe-dark.png', fullPage: true });
  await page.getByLabel('Earth projection').selectOption('mercator');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-projection', 'mercator');
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-active-projection', 'mercator');
  await page.getByLabel('Earth projection').selectOption('globe');
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-active-projection', 'globe');
  await page.locator('.event-row').first().click();
  await expect(page.getByRole('tab', { name: 'Details', exact: true })).toHaveAttribute(
    'aria-selected',
    'true'
  );
  const detail = await page.locator('.inspector-details').first().textContent();
  await page.getByLabel('Application theme', { exact: true }).selectOption('light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.inspector-details').first()).toHaveText(detail!);
  await expect
    .poll(async () => Number(await page.locator('.map-canvas').getAttribute('data-source-events')))
    .toBeGreaterThan(0);
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-regional-light.png', fullPage: true });
  expect(errors).toEqual([]);
});

test('global faults, plate areas, natural and NASA imagery are genuine selectable layers', async ({
  page,
  request,
}) => {
  await page.goto('/faults');
  await expect(page.getByLabel('Geological inventory')).toHaveValue('global');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-fault-scope', 'global');
  await page.getByLabel('Search mapped faults').fill('Whittier');
  await page.locator('.fault-list button').first().click();
  await expect(page.getByLabel('Fault information', { exact: true })).toContainText('UCERF3');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-fault-selection.png', fullPage: true });
  await page.getByRole('button', { name: 'Close fault information', exact: true }).click();
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await page.getByLabel('Tectonic plate boundaries', { exact: true }).check();
  await page.getByLabel('PB2002 tectonic plate areas').check();
  await page.getByLabel('Map style', { exact: true }).selectOption('natural');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  const layers = await (await request.get('/api/geography/plates')).json();
  expect(layers.features.length).toBe(54);
  await page.getByLabel('Map style', { exact: true }).selectOption('satellite');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-map-style', 'satellite');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.getByLabel('Layer manager', { exact: true })).toContainText('not a live');
  await page.getByRole('button', { name: 'Close layers', exact: true }).click();
  await page.getByRole('button', { name: 'Global view', exact: true }).click();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-nasa-globe.png', fullPage: true });
});

test('country, catalog quality, observed underground sections and grounded evidence work', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/countries');
  await page.getByLabel('Country intelligence selection').selectOption('JPN');
  await expect(page.locator('.analysis-inspector h2')).toHaveText('Japan');
  await expect(page.locator('.analysis-inspector')).toContainText('insufficient forecast evidence');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-country-japan.png', fullPage: true });
  await page.goto('/quality');
  await expect(page.locator('.analysis-inspector')).toContainText('MAXC');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-ready', 'true', { timeout: 25000 });
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-catalog-quality.png', fullPage: true });
  await page.goto('/underground');
  await expect(page.getByRole('img', { name: 'Observed hypocenters: distance versus depth' })).toBeVisible({
    timeout: 25000,
  });
  await expect(page.getByText('No slab or fault plane is drawn.', { exact: false })).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-underground.png', fullPage: true });
  await page.goto('/assistant');
  await page.getByRole('button', { name: 'Which forecast model performed best?', exact: true }).click();
  await expect(page.getByLabel('Grounded research answer')).toContainText('random forest reference');
  await expect(page.getByLabel('Grounded research answer')).toContainText('0.08269');
  await page.goto('/competition');
  await expect(page.locator('tbody').first()).toContainText('random forest reference');
  await expect(page.locator('.global-analysis')).toContainText('Awaiting future outcomes');
  expect(errors).toEqual([]);
});

test('global queries accept dateline and polar exploration without assigning forecast skill', async ({
  request,
  page,
}) => {
  for (const bounds of ['west=170&east=-170&south=-90&north=90', 'west=-180&east=180&south=70&north=90']) {
    const r = await request.get('/api/earthquakes?limit=20&min_magnitude=4.5&' + bounds);
    expect(r.status()).toBe(200);
    const d = await r.json();
    expect(
      d.items.every(
        (e: { latitude: number; longitude: number }) =>
          Math.abs(e.latitude) <= 90 && Math.abs(e.longitude) <= 180
      )
    ).toBe(true);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/map');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.getByRole('button', { name: 'Collapse information panel', exact: true }).click();
  await expect(page.getByLabel('Earth projection')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/global-mobile-globe.png', fullPage: true });
});
