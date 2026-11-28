import { test, expect, type Page } from '@playwright/test';

type Overview = {
  bounds: number[];
  minimum_magnitude: number;
  map_limit: number;
  count: number;
  map_events: unknown[];
};
async function overviewResponse(page: Page, bounds: number[], days = '7') {
  const response = await page.waitForResponse(
    (response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === 'GET' &&
        url.pathname === '/api/intelligence/overview' &&
        url.searchParams.get('days') === days &&
        ['west', 'south', 'east', 'north'].every((key, i) => url.searchParams.get(key) === String(bounds[i]))
      );
    },
    { timeout: 25000 }
  );
  expect(response.status()).toBe(200);
  const result = (await response.json()) as Overview;
  expect(result.bounds).toEqual(bounds);
  expect(Number.isFinite(result.minimum_magnitude)).toBe(true);
  expect(Number.isInteger(result.map_limit) && result.map_limit > 0).toBe(true);
  test.info().annotations.push({
    type: 'actual-overview-scope',
    description: JSON.stringify({
      bounds: result.bounds,
      minimum_magnitude: result.minimum_magnitude,
      count: result.count,
      map_limit: result.map_limit,
    }),
  });
  return result;
}
async function overviewLabels(page: Page, result: Overview, scope: string) {
  await expect(page.locator('.overview-intro .overline')).toHaveText(`${scope} · OBSERVATIONAL INTELLIGENCE`);
  await expect(page.locator('.overview-intro')).toContainText(
    `longitude ${result.bounds[0]}° to ${result.bounds[2]}°, latitude ${result.bounds[1]}° to ${result.bounds[3]}°`
  );
  await expect(page.locator('.briefing-measures > div').first().locator('span')).toHaveText(
    `Recorded M${result.minimum_magnitude.toFixed(1)}+ events`
  );
  await expect(page.locator('.briefing-measures > div').first().locator('strong')).toHaveText(
    String(result.count)
  );
  await expect(page.locator('.overview-map-caption')).toContainText(
    `Up to ${result.map_limit} latest events`
  );
  await expect(page.locator('.overview-map-caption')).toContainText(
    `M${result.minimum_magnitude.toFixed(1)}+`
  );
  await expect(page.locator('.map-shell')).toHaveAttribute('data-events', String(result.map_events.length));
  await expect(page.locator('.map-canvas')).toHaveAttribute(
    'data-source-events',
    String(result.map_events.length)
  );
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect
    .poll(async () => Number(await page.locator('.map-canvas').getAttribute('data-basemap-features')))
    .toBeGreaterThan(0);
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
}

test('overview is a calculated briefing, explorer remains an investigation workspace', async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const globalReady = overviewResponse(page, [-180, -90, 180, 90]);
  await page.goto('/');
  const global = await globalReady;
  expect(global.minimum_magnitude).toBe(4.5);
  await overviewLabels(page, global, 'WORLDWIDE');
  await expect(page.locator('.observation-summary')).toContainText(
    `${global.count} cataloged M4.5+ earthquakes`
  );
  await page.screenshot({ path: '../../artifacts/reports/intelligence-overview-global.png', fullPage: true });
  await expect(page.getByLabel('Region', { exact: true })).toBeEnabled();
  const regionalReady = overviewResponse(page, [116, 4, 128, 22]);
  await page.getByLabel('Region', { exact: true }).selectOption('philippines');
  await expect(page.getByLabel('Region', { exact: true })).toHaveValue('philippines');
  const result = await regionalReady;
  expect(result.minimum_magnitude).toBe(4);
  await overviewLabels(page, result, 'SELECTED EXTENT');
  await page.screenshot({
    path: '../../artifacts/reports/intelligence-overview-regional.png',
    fullPage: true,
  });
  await expect(page.getByRole('heading', { name: 'What Is Happening Now?', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Your Locations', exact: true })).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  const independent = await (await request.get('/api/intelligence/overview?days=7')).json();
  expect(result.count).toBe(independent.count);
  await expect(page.locator('.observation-summary')).toContainText(
    `${result.count} cataloged M4.0+ earthquakes`
  );
  await expect(page.locator('.event-list')).toHaveCount(0);
  await page.getByLabel('Application theme', { exact: true }).selectOption('dark');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/intelligence-overview-dark.png', fullPage: true });
  const periodReady = overviewResponse(page, [116, 4, 128, 22], '30');
  await page.getByLabel('Summary period').selectOption('30');
  await periodReady;
  await expect(page.locator('.observation-summary')).toContainText('past 30 days');
  const catalogReady = page.waitForResponse(
    (response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === 'GET' &&
        url.pathname === '/api/earthquakes' &&
        url.searchParams.get('limit') === '1500'
      );
    },
    { timeout: 25000 }
  );
  await page.getByRole('link', { name: 'Open Earthquake Explorer', exact: false }).click();
  const catalog = await catalogReady;
  expect(catalog.status()).toBe(200);
  expect((await catalog.json()).items.length).toBeGreaterThan(0);
  await expect(page.locator('.event-row').first()).toBeVisible();
  await expect(page.getByLabel('Information panel', { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});

test('overview missing applied metadata stays unavailable without guessing labels', async ({
  page,
  request,
}) => {
  const response = await request.get(
    '/api/intelligence/overview?days=7&west=-180&south=-90&east=180&north=90'
  );
  expect(response.status()).toBe(200);
  const actual = await response.json();
  // Only metadata is omitted in this isolated negative fixture; actual catalog counts/records are retained.
  const missing = { ...actual, bounds: undefined, minimum_magnitude: undefined, map_limit: undefined };
  await page.route('**/api/intelligence/overview?**', (route) => route.fulfill({ json: missing }));
  await page.goto('/');
  await expect(page.locator('.briefing-measures > div').first().locator('strong')).toHaveText(
    String(actual.count)
  );
  await expect(page.locator('.overview-intro .overline')).toHaveText(
    'EXTENT UNAVAILABLE · OBSERVATIONAL INTELLIGENCE'
  );
  await expect(page.locator('.overview-intro')).toContainText('Observation extent unavailable');
  await expect(page.locator('.briefing-measures > div').first()).toContainText(
    'magnitude filter unavailable'
  );
  await expect(page.locator('.overview-map-caption')).toContainText('Map record limit unavailable');
  await expect(page.locator('.overview-map-caption')).toContainText('Magnitude filter unavailable');
  await expect(page.locator('.overview-map-caption')).not.toContainText(/M4|500/);
});

test('real faults are searchable, selectable, measurable, and remain selected through themes', async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/faults');
  await page.getByLabel('Geological inventory').selectOption('philippines');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-faults-loaded', 'true', { timeout: 25000 });
  await page.getByLabel('Search mapped faults').fill('West Valley');
  await page.locator('.fault-list button').first().click();
  const info = page.getByLabel('Fault information', { exact: true });
  await expect(info.getByRole('heading', { name: 'West Valley Fault', exact: true })).toBeVisible();
  await expect(info).toContainText('Not supplied');
  const selected = await page.locator('.map-shell').getAttribute('data-selected-fault');
  await page.getByLabel('Application theme', { exact: true }).selectOption('light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-map-style', 'light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-shell')).toHaveAttribute('data-selected-fault', selected!);
  await page.screenshot({ path: '../../artifacts/reports/intelligence-fault-light.png', fullPage: true });
  await page.getByRole('button', { name: 'Close fault information', exact: true }).click();
  await page.getByRole('button', { name: 'Find nearby faults', exact: true }).click();
  const result = await (
    await request.get('/api/faults/proximity?latitude=7.111963&longitude=125.62805')
  ).json();
  await expect(page.locator('.proximity-results')).toContainText(result.items[0].name);
  await expect(page.locator('.proximity-results')).toContainText(
    result.items[0].distance_km.toFixed(2) + ' km'
  );
  await page.locator('.proximity-results>button').first().click();
  await page.getByLabel('Fault proximity band', { exact: true }).selectOption('5');
  await expect(info.getByRole('heading', { name: result.items[0].name, exact: true })).toBeVisible();
  await page.getByLabel('Experience mode', { exact: true }).selectOption('advanced');
  await expect(info.getByText('Published attributes · unmodified values', { exact: true })).toBeVisible();
  await page.getByLabel('Application theme', { exact: true }).selectOption('dark');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/intelligence-fault-dark.png', fullPage: true });
  await page.getByRole('button', { name: 'Close fault information', exact: true }).click();
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await page.getByRole('checkbox', { name: 'Educational mode', exact: true }).check();
  await page.getByLabel('Opacity layer', { exact: true }).selectOption('faults');
  await page.getByLabel('Layer opacity', { exact: true }).fill('0.5');
  await expect(page.getByLabel('Layer manager', { exact: true })).toContainText('CC BY-SA 4.0');
  await page.getByRole('checkbox', { name: 'Tectonic plate boundaries', exact: true }).check();
  await page.getByRole('button', { name: 'Close layers', exact: true }).click();
  await page.reload();
  await expect(page.getByLabel('Experience mode', { exact: true })).toHaveValue('advanced');
  expect(errors).toEqual([]);
});

test('actual trace coordinates support hover and map selection', async ({ page, request }) => {
  const layer = await (await request.get('/api/faults')).json();
  const f = layer.features.find(
    (f: { properties: { name: string } }) => f.properties.name === 'West Valley Fault'
  );
  const coordinates = f.geometry.coordinates[Math.floor(f.geometry.coordinates.length / 2)];
  await page.goto('/map');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-faults-loaded', 'true', { timeout: 25000 });
  await page.getByLabel('Region', { exact: true }).selectOption('philippines');
  await page.getByLabel('Geographic search', { exact: true }).fill(coordinates[1] + ', ' + coordinates[0]);
  await page.getByLabel('Geographic search', { exact: true }).press('Enter');
  const canvas = await page.locator('.maplibregl-canvas').boundingBox();
  await expect
    .poll(async () => {
      await page.mouse.move(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
      return await page.locator('.fault-hover-label').count();
    })
    .toBe(1);
  await page.mouse.click(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  await expect(page.getByLabel('Fault information', { exact: true })).toContainText('West Valley Fault');
});

test('learning explanations, persistent experience mode and mobile briefing', async ({ page }) => {
  await page.goto('/learn');
  await expect(page.getByRole('heading', { name: 'How faults work', exact: true })).toBeVisible();
  await page.getByLabel('Search glossary').fill('Foreshock');
  await page.locator('.glossary-list summary').click();
  await expect(page.locator('.glossary-list')).toContainText('retrospectively');
  await page.getByLabel('Experience mode', { exact: true }).selectOption('advanced');
  await page.goto('/forecasting');
  await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'supported', {
    timeout: 25000,
  });
  await expect(page.getByLabel('Region', { exact: true })).toBeEnabled();
  await page.getByLabel('Region', { exact: true }).selectOption('philippines');
  await expect(page.getByLabel('Region', { exact: true })).toHaveValue('philippines');
  await page.locator('.forecast-cell-list summary').click();
  await page.locator('.forecast-cell-list button').first().click();
  await expect(page.getByLabel('Forecast explanation', { exact: true })).toContainText(
    'does not estimate damaging shaking'
  );
  await page.goto('/');
  await page.getByRole('button', { name: 'Explain Earthquake probability', exact: true }).click();
  await expect(page.locator('.term-popover')).toContainText('not a probability of damage');
  await page.keyboard.press('Tab');
  await page.getByLabel('Application theme', { exact: true }).selectOption('light');
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole('heading', { name: 'What Is Happening Now?', exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: '../../artifacts/reports/intelligence-overview-mobile.png', fullPage: true });
  await page.goto('/faults');
  await expect(page.locator('.maplibregl-canvas')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.map-shell')).toHaveAttribute('data-faults-loaded', 'true', { timeout: 25000 });
  const tools = await page.locator('.map-tools').boundingBox(),
    zoom = await page.locator('.maplibregl-ctrl-top-right').boundingBox();
  expect(
    tools &&
      zoom &&
      Math.max(tools.x, zoom.x) < Math.min(tools.x + tools.width, zoom.x + zoom.width) &&
      Math.max(tools.y, zoom.y) < Math.min(tools.y + tools.height, zoom.y + zoom.height)
  ).toBe(false);
  await page.screenshot({ path: '../../artifacts/reports/intelligence-fault-mobile.png', fullPage: true });
});
