import { test, expect, type Page } from '@playwright/test';
import type { EventPage, Forecast } from '../components/types';

async function workspaceCatalog(page: Page, bounds?: number[]) {
  const catalogStarted = Date.now();
  // MapLibre can load its initial empty source before this real workspace query finishes.
  const catalogResponse = page.waitForResponse(
    (response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === 'GET' &&
        url.pathname === '/api/earthquakes' &&
        url.searchParams.get('limit') === '1500' &&
        url.searchParams.has('start') &&
        (!bounds ||
          ['west', 'south', 'east', 'north'].every(
            (key, i) => url.searchParams.get(key) === String(bounds[i])
          ))
      );
    },
    { timeout: 25000 }
  );
  const response = await catalogResponse;
  expect(response.status()).toBe(200);
  const catalog = (await response.json()) as EventPage;
  test.info().annotations.push({
    type: 'catalog-readiness',
    description: JSON.stringify({
      scope: 'browser action through catalog response body; not a production benchmark',
      elapsed_ms: Date.now() - catalogStarted,
      returned_records: Array.isArray(catalog.items) ? catalog.items.length : null,
      matching_records: catalog.total,
      status: response.status(),
    }),
  });
  expect(Array.isArray(catalog.items)).toBe(true);
  expect(catalog.items.length).toBeGreaterThan(0);
  expect(catalog.total).toBeGreaterThanOrEqual(catalog.items.length);
  return catalog;
}

test('map-first workspace renders real geography and linked observations', async ({ page, request }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const catalogReady = workspaceCatalog(page);
  await page.goto('/map');
  const catalog = await catalogReady;
  await expect(page.getByRole('heading', { name: 'Earthquake explorer', exact: true })).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-observations-loaded', 'true', {
    timeout: 25000,
  });
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await expect(page.locator('.event-row').first()).toBeVisible();
  await expect(page.locator('.map-error')).toHaveCount(0);
  const map = await page.locator('.geographic-workspace').boundingBox();
  expect(map!.height).toBeGreaterThan(600);
  expect(map!.width).toBeGreaterThan(700);
  await page.screenshot({ path: '../../artifacts/reports/redesign-desktop.png', fullPage: true });
  const id = await page.locator('.event-row').first().getAttribute('data-event-id');
  expect(catalog.items.some((event) => event.id === id)).toBe(true);
  const event = await (await request.get('/api/earthquakes/' + id)).json();
  await page.locator('.event-row').first().click();
  await expect(page.getByRole('tab', { name: 'Details', exact: true })).toHaveAttribute(
    'aria-selected',
    'true'
  );
  await expect(page.locator('.inspector-details').first()).toContainText(
    event.latitude.toFixed(4) + '°, ' + event.longitude.toFixed(4) + '°'
  );
  const canvas = await page.locator('.maplibregl-canvas').boundingBox();
  await expect
    .poll(async () => {
      await page.mouse.move(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
      const text = await page.locator('.map-coordinates').textContent();
      return Math.abs(parseFloat(text || '0') * ((text || '').includes('° S') ? -1 : 1) - event.latitude);
    })
    .toBeLessThan(0.01);
  await page.getByRole('button', { name: 'Clear selected earthquake' }).click();
  await page.mouse.click(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  await expect(page.getByRole('tab', { name: 'Details', exact: true })).toHaveAttribute(
    'aria-selected',
    'true'
  );
  await expect(page.getByRole('link', { name: 'Original USGS event record' })).toHaveAttribute(
    'href',
    event.url
  );
  await page.screenshot({ path: '../../artifacts/reports/redesign-inspector.png', fullPage: true });
  await page.getByRole('button', { name: 'Clear selected earthquake' }).click();
  await page.getByRole('combobox', { name: 'Sort earthquakes' }).selectOption('magnitude');
  const values = await page.locator('.event-magnitude').allTextContents();
  expect(Number(values[0])).toBeGreaterThanOrEqual(Number(values[1]));
  const regionalCatalogReady = workspaceCatalog(page, [124, 5, 128, 9]);
  await page.getByRole('combobox', { name: 'Region', exact: true }).selectOption('davao');
  await expect(page.getByLabel('Region', { exact: true })).toHaveValue('davao');
  await regionalCatalogReady;
  await expect(page.locator('.event-row').first()).toBeVisible();
  expect(errors).toEqual([]);
});

test('geographic search, layers, styles, saved views and exports work', async ({ page }) => {
  const catalogReady = workspaceCatalog(page);
  await page.goto('/map');
  await catalogReady;
  await expect(page.locator('.map-shell')).toHaveAttribute('data-observations-loaded', 'true', {
    timeout: 25000,
  });
  await page.getByRole('textbox', { name: 'Geographic search', exact: true }).fill('Davao');
  await page.locator('.geo-results button').filter({ hasText: 'Davao' }).first().click();
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await page.getByRole('checkbox', { name: 'Observed event density', exact: true }).check();
  await page.getByRole('checkbox', { name: 'Station epochs', exact: true }).check();
  await page.getByRole('combobox', { name: 'Marker color', exact: true }).selectOption('magnitude');
  await expect(page.getByLabel('Map legend')).toContainText('Magnitude');
  await page.getByRole('combobox', { name: 'Map style', exact: true }).selectOption('light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.getByRole('button', { name: 'Close layers', exact: true }).click();
  await page.getByRole('button', { name: 'Save map view', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Restore saved map view', exact: true })).toBeVisible();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'GeoJSON', exact: true }).click();
  expect((await download).suggestedFilename()).toBe('seismoai-filtered-events.geojson');
  const csvDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'CSV', exact: true }).click();
  const csv = await csvDownload;
  const stream = await csv.createReadStream();
  let content = '';
  for await (const chunk of stream!) content += chunk.toString();
  expect(csv.suggestedFilename()).toBe('seismoai-filtered-events.csv');
  expect(content.startsWith('id,time,latitude,longitude,depth,magnitude')).toBe(true);
  expect(content.split('\r\n').length).toBeGreaterThan(1);
  const separator = page.getByRole('separator', { name: 'Resize information panel' });
  const before = await page.locator('.inspector').boundingBox();
  await separator.focus();
  await page.keyboard.press('ArrowLeft');
  expect((await page.locator('.inspector').boundingBox())!.width).toBe(before!.width + 10);
  await page.getByRole('button', { name: 'Collapse information panel', exact: true }).click();
  await expect(page.getByRole('complementary', { name: 'Information panel' })).toHaveCount(0);
  await page.keyboard.press('i');
  await expect(page.getByRole('complementary', { name: 'Information panel' })).toBeVisible();
  await page.getByRole('button', { name: 'Global view', exact: true }).click();
  await page.getByRole('button', { name: 'Fit selected region', exact: true }).click();
});

test('forecast cells and unsupported configurations remain scientifically honest', async ({ page }) => {
  const archiveReady = page.waitForResponse(
    (response) =>
      response.request().method() === 'GET' && new URL(response.url()).pathname === '/api/forecasts/latest',
    { timeout: 25000 }
  );
  await page.goto('/forecasting');
  const response = await archiveReady;
  expect(response.status()).toBe(200);
  const archive = (await response.json()) as Forecast;
  expect(archive.cells!.length).toBeGreaterThan(0);
  await expect(page.locator('.forecast-config')).toHaveAttribute('data-archive-state', 'supported');
  await expect(page.getByLabel('Region', { exact: true })).toBeEnabled();
  await page.getByLabel('Region', { exact: true }).selectOption('philippines');
  await expect(page.getByLabel('Region', { exact: true })).toHaveValue('philippines');
  await expect(page.locator('.forecast-cell-list')).toContainText('24 cells');
  await page.locator('.forecast-cell-list summary').click();
  await page.locator('.forecast-cell-list button').first().click();
  await expect(page.locator('.cell-probability')).toBeVisible();
  await expect(page.locator('.forecast-disclaimer')).toContainText('not guaranteed predictions');
  await page.getByRole('combobox', { name: 'Forecast horizon', exact: true }).selectOption('30');
  await expect(page.locator('.forecast-unavailable')).toContainText('No evaluated, archived forecast exists');
  await expect(page.locator('.forecast-cell-list')).toHaveCount(0);
  await page.getByRole('combobox', { name: 'Forecast horizon', exact: true }).selectOption('7');
  await expect(page.locator('.forecast-cell-list')).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/redesign-forecast.png', fullPage: true });
});

test('research tabs, historical filters and preserved routes', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/research');
  await page.getByRole('tab', { name: 'Deep learning', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'GRU training loss', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Train & evaluate candidates' })).toBeDisabled();
  const curve = await page.locator('.research-detail canvas').first().elementHandle();
  const clock = await page.locator('.toolbar-clock').textContent();
  await expect.poll(() => page.locator('.toolbar-clock').textContent()).not.toBe(clock);
  expect(await curve!.evaluate((canvas) => canvas.isConnected)).toBe(true);
  await page.getByRole('combobox', { name: 'Inspect experiment' }).selectOption({ index: 1 });
  await expect(page.locator('.run-context')).toContainText('13,632 samples');
  await page.screenshot({ path: '../../artifacts/reports/redesign-research.png', fullPage: true });
  await page.goto('/historical');
  await page.getByRole('textbox', { name: 'Historical start date' }).fill('2024-01-01');
  await expect(page.getByRole('heading', { name: 'Inter-event time distribution' })).toBeVisible();
  await expect(page.locator('.annual-table td').filter({ hasText: '2024' }).first()).toBeVisible();
  await page.screenshot({ path: '../../artifacts/reports/redesign-historical.png', fullPage: true });
  for (const route of [
    'aftershocks',
    'anomalies',
    'faults',
    'stations',
    'comparison',
    'backtesting',
    'data',
    'system',
    'settings',
    'methodology',
  ]) {
    await page.goto('/' + route);
    await expect(page.locator('h1')).toBeVisible();
    await expect(page.locator('.error-banner')).toHaveCount(0);
    if (['anomalies', 'stations', 'comparison', 'backtesting', 'data', 'system'].includes(route))
      await expect(page.locator('tbody tr').first()).toBeVisible();
    await expect(page.getByText('This page couldn’t load')).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});

test('laptop and mobile retain map interaction without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  const catalogReady = workspaceCatalog(page);
  await page.goto('/map');
  await catalogReady;
  await expect(page.locator('.event-row').first()).toBeVisible();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/redesign-laptop.png', fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Collapse information panel', exact: true }).click();
  await expect(page.locator('.maplibregl-canvas')).toBeVisible();
  await page.screenshot({ path: '../../artifacts/reports/redesign-mobile.png', fullPage: true });
  await page.getByRole('button', { name: 'Open menu', exact: true }).click();
  await page.getByRole('link', { name: 'Data sources', exact: true }).click();
  await expect(page.locator('h1')).toHaveText('Data sources');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('light theme and timezone preferences persist', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/settings');
  await page.getByLabel('Display timezone', { exact: true }).selectOption('UTC');
  await page.getByLabel('Appearance', { exact: true }).selectOption('light');
  await page.goto('/data');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.locator('.bottom-status')).toContainText('Display timezone: UTC');
  await expect(page.getByRole('heading', { name: 'Connected sources', exact: true })).toBeVisible();
  await expect(page.getByText('This page couldn’t load')).toHaveCount(0);
  await page.screenshot({ path: '../../artifacts/reports/redesign-light.png', fullPage: true });
  expect(errors).toEqual([]);
});

test('readable density and system theme persist and preserve selected map position', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/settings');
  await page.getByLabel('Appearance', { exact: true }).selectOption('system');
  await page.getByLabel('Display density', { exact: true }).selectOption('large');
  const catalogReady = workspaceCatalog(page);
  await page.goto('/map');
  await catalogReady;
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.locator('html')).toHaveAttribute('data-density', 'large');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-map-style', 'dark');
  await expect(page.locator('.event-row').first()).toBeVisible();
  await page.locator('.event-row').first().click();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  const selected = await page.locator('.inspector-details').first().textContent();
  const canvas = await page.locator('.maplibregl-canvas').boundingBox();
  await page.waitForTimeout(1200);
  await page.mouse.move(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  const camera = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!);
  await page.screenshot({ path: '../../artifacts/reports/v2-dark-large.png', fullPage: true });
  await page.getByRole('combobox', { name: 'Application theme', exact: true }).selectOption('light');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-map-style', 'light');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  expect(await page.locator('.inspector-details').first().textContent()).toBe(selected);
  await page.mouse.move(canvas!.x + canvas!.width / 2 + 1, canvas!.y + canvas!.height / 2);
  await page.mouse.move(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  const restored = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!);
  expect(restored.center[0]).toBeCloseTo(camera.center[0], 6);
  expect(restored.center[1]).toBeCloseTo(camera.center[1], 6);
  expect(restored.zoom).toBeCloseTo(camera.zoom, 6);
  expect(restored.bearing).toBeCloseTo(camera.bearing, 6);
  expect(restored.pitch).toBeCloseTo(camera.pitch, 6);
  await page.screenshot({ path: '../../artifacts/reports/v2-light-large.png', fullPage: true });
  await page.getByRole('combobox', { name: 'Application theme', exact: true }).selectOption('system');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.goto('/settings');
  await page.getByLabel('Display density', { exact: true }).selectOption('comfortable');
  await page.goto('/map');
  expect(
    await page.locator('body').evaluate((e) => parseFloat(getComputedStyle(e).fontSize))
  ).toBeGreaterThanOrEqual(16);
  await page.setViewportSize({ width: 720, height: 550 });
  await page.screenshot({ path: '../../artifacts/reports/v2-reflow-200percent.png', fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('location intelligence uses geodesic observations and saved places', async ({ page, request }) => {
  await page.goto('/location');
  await expect(page.getByRole('heading', { name: 'Recorded seismicity', exact: true })).toBeVisible();
  await expect(page.locator('.location-summary')).toContainText('Available catalog records');
  await page.getByRole('textbox', { name: 'Geographic search', exact: true }).fill('Davao');
  await page.locator('.geo-results button').filter({ hasText: 'Davao' }).first().click();
  await page.getByRole('combobox', { name: 'Analysis radius', exact: true }).selectOption('50');
  await expect(page.locator('.location-summary')).toContainText('Radius occurrence forecast unavailable');
  await page.getByRole('button', { name: 'Save location', exact: true }).click();
  await page.reload();
  await expect(page.locator('.saved-locations')).toContainText('Davao');
  await page.locator('.saved-locations button').first().click();
  const r = await request.get(
    '/api/location/intelligence?latitude=7.111963&longitude=125.62805&radius_km=100'
  );
  expect(r.ok()).toBe(true);
  const v = await r.json();
  expect(v.events.every((e: { distance_km: number }) => e.distance_km <= 100)).toBe(true);
  const exported = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export region', exact: true }).click();
  expect((await exported).suggestedFilename()).toBe('seismoai-analysis-region.geojson');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/v2-location.png', fullPage: true });
});

test('historical replay reveals recorded events in chronological order', async ({ page }) => {
  await page.goto('/replay');
  await expect(page.getByRole('button', { name: 'Play replay', exact: true })).toBeEnabled();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-events', '0');
  const timeline = page.getByRole('slider', { name: 'Historical replay timeline', exact: true });
  await timeline.focus();
  await page.keyboard.press('End');
  await expect
    .poll(async () => Number(await page.locator('.map-shell').getAttribute('data-events')))
    .toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Restart', exact: true }).click();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-events', '0');
  await page.getByRole('button', { name: 'Play replay', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Pause replay', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Pause replay', exact: true }).click();
  await expect(page.getByText('Forecast replay is unavailable', { exact: false })).toBeVisible();
  await timeline.focus();
  await page.keyboard.press('End');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.screenshot({ path: '../../artifacts/reports/v2-replay.png', fullPage: true });
});

test('forecast audit and journal expose real results and insufficient prospective evidence', async ({
  page,
  request,
}) => {
  await page.goto('/upgrade');
  await expect(
    page.getByRole('heading', { name: 'Corrected forecasting benchmark', exact: true })
  ).toBeVisible();
  const response = await request.get('/api/research/v2');
  const report = await response.json();
  const row = page.getByRole('row').filter({ hasText: 'regional etas' }).first();
  await expect(row).toContainText(report.test_results.regional_etas.brier.toFixed(5));
  await expect(page.getByText('Exploratory retrospective comparison.', { exact: false })).toBeVisible();
  await page.screenshot({ path: '../../artifacts/reports/v2-audit.png', fullPage: true });
  await page.goto('/journal');
  await expect(page.getByRole('heading', { name: 'Immutable forecast journal', exact: true })).toBeVisible();
  await expect(page.locator('tbody tr').first()).toBeVisible();
  await page.goto('/performance');
  await expect(page.getByText('No eligible forecast has completed', { exact: false })).toBeVisible();
  await expect(page.getByText('Insufficient evidence.', { exact: false })).toBeVisible();
});

test('distance measurement and attributed map screenshot work', async ({ page }) => {
  const catalogReady = workspaceCatalog(page);
  await page.goto('/map');
  await catalogReady;
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  await page.getByRole('button', { name: 'Measure distance', exact: true }).click();
  const canvas = await page.locator('.maplibregl-canvas').boundingBox();
  await page.mouse.click(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  await page.mouse.click(canvas!.x + canvas!.width / 2 + 40, canvas!.y + canvas!.height / 2 + 40);
  await expect(page.locator('.measurement-readout')).toContainText('km · great-circle distance');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download map screenshot', exact: true }).click();
  const file = await download;
  await file.saveAs('../../artifacts/reports/v2-map-export.png');
  expect(file.suggestedFilename()).toBe('seismoai-map.png');
  const stream = await file.createReadStream();
  let size = 0;
  for await (const chunk of stream!) size += chunk.length;
  expect(size).toBeGreaterThan(10000);
});
