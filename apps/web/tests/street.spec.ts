import { test, expect, type Page } from '@playwright/test';
async function enter(page: Page, selectEvent = false) {
  await page.goto('/map');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-ready', 'true', { timeout: 30000 });
  if (selectEvent) {
    await expect(page.locator('.event-row').first()).toBeVisible({ timeout: 25000 });
    await page.locator('.event-row').first().click();
  }
  await page.getByRole('button', { name: 'Open Street Explorer', exact: true }).click();
  await expect(page.getByLabel('SeismoAI Street Explorer', { exact: true })).toBeVisible();
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-catalog-observation-visibility', 'none');
}
async function locate(page: Page, lat: string, lon: string, provider = 'panoramax') {
  await page.getByLabel('Street imagery provider').selectOption(provider);
  await page.getByLabel('Street latitude', { exact: true }).fill(lat);
  await page.getByLabel('Street longitude', { exact: true }).fill(lon);
  await page.getByRole('button', { name: 'Find imagery here', exact: true }).click();
}

test('Street Explorer renders real Paris 360 imagery and preserves map, themes and scientific context', async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await enter(page, true);
  await page
    .locator('.maplibregl-canvas')
    .evaluate((el) => el.setAttribute('data-test-renderer', 'same-map'));
  await locate(page, '48.85702', '2.35313');
  const choice = page
    .locator('.street-image-results button')
    .filter({ hasText: 'panoramax · 360° source' })
    .first();
  await expect(choice).toBeVisible({ timeout: 35000 });
  await choice.click();
  await expect(page.locator('.street-panorama-canvas')).toHaveAttribute('data-loaded', 'true', {
    timeout: 35000,
  });
  await expect(page.locator('.street-image-caption')).toContainText('CC BY-SA');
  await expect(page.locator('.street-image-caption')).toContainText('Captured');
  const creditToggle = page.locator('.map-canvas').getByLabel('Toggle attribution', { exact: true });
  await creditToggle.click();
  await expect(page.locator('.map-canvas .maplibregl-ctrl-attrib-inner')).toBeVisible();
  await expect(page.locator('.map-canvas .maplibregl-ctrl-attrib-inner')).toContainText('GEM');
  await creditToggle.click();
  const panorama = page.locator('.street-panorama-canvas');
  await panorama.focus();
  await panorama.press('ArrowRight');
  await expect(panorama).toHaveAttribute('data-yaw', '5.0');
  await page.getByRole('button', { name: 'Reset view', exact: true }).click();
  await expect(panorama).toHaveAttribute('data-yaw', '0.0');
  await page.getByRole('button', { name: 'Load sequence frames', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Next frame →', exact: true })).toBeEnabled({
    timeout: 25000,
  });
  const old = await page
    .getByLabel('SeismoAI Street Explorer', { exact: true })
    .getAttribute('data-image-id');
  await page.getByRole('button', { name: 'Next frame →', exact: true }).click();
  await expect(page.getByLabel('SeismoAI Street Explorer', { exact: true })).not.toHaveAttribute(
    'data-image-id',
    old!
  );
  await expect(page.locator('.street-panorama-canvas')).toHaveAttribute('data-loaded', 'true', {
    timeout: 25000,
  });
  await expect(page.locator('.maplibregl-canvas')).toHaveAttribute('data-test-renderer', 'same-map');
  await expect(page.locator('.street-panel-content')).toContainText('Analysis uses displayed image');
  await page
    .getByRole('tablist', { name: 'Street information tabs' })
    .getByRole('tab', { name: 'Earthquakes', exact: true })
    .click();
  await expect(page.getByLabel('Selected earthquake street context')).toContainText('surface distance', {
    timeout: 20000,
  });
  await page
    .getByRole('tablist', { name: 'Street information tabs' })
    .getByRole('tab', { name: 'Forecast', exact: true })
    .click();
  await expect(page.locator('.street-panel-content')).toContainText(
    'Outside the evaluated Philippine research grid',
    { timeout: 20000 }
  );
  await page.getByRole('tab', { name: 'Faults', exact: true }).click();
  await expect(page.locator('.street-panel-content')).toContainText('mapped', { timeout: 20000 });
  for (const theme of ['light', 'dark']) {
    await page.getByLabel('Application theme', { exact: true }).selectOption(theme);
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    await expect(page.locator('.street-panorama-canvas')).toHaveAttribute('data-loaded', 'true');
    await expect(page.locator('.maplibregl-canvas')).toHaveAttribute('data-test-renderer', 'same-map');
    await expect(page.locator('.map-canvas')).toHaveAttribute('data-catalog-observation-visibility', 'none');
    await expect(page.locator('.map-shell')).toHaveAttribute('data-applied-map-style', theme, {
      timeout: 25000,
    });
    await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', {
      timeout: 25000,
    });
    await expect
      .poll(async () => Number(await page.locator('.map-canvas').getAttribute('data-basemap-features')), {
        timeout: 25000,
      })
      .toBeGreaterThan(0);
    await page.screenshot({ path: `../../artifacts/reports/street-paris-${theme}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Scientific information', exact: true }).click();
  expect((await page.locator('.street-image-stage').boundingBox())!.height).toBeGreaterThan(200);
  await page.screenshot({ path: '../../artifacts/reports/street-phone-panorama.png', fullPage: true });
  await page.getByRole('button', { name: '← Exit Street Explorer', exact: true }).click();
  await expect(page.locator('.street-panorama-canvas')).toHaveCount(0);
  await expect(page.locator('.map-shell')).toHaveAttribute('data-projection', 'globe');
  await expect(page.locator('.maplibregl-canvas')).toHaveAttribute('data-test-renderer', 'same-map');
  expect(errors).toEqual([]);
});

test('Street imagery missing token, unavailable coverage and local science remain usable', async ({
  page,
}) => {
  test.setTimeout(100000);
  await enter(page);
  await locate(page, '7.0638', '125.6085', 'mapillary');
  await expect(page.locator('.street-panel-content')).toContainText('client token', { timeout: 25000 });
  await page.getByLabel('Street imagery provider').selectOption('kartaview');
  await expect(page.locator('.street-panel-content')).toContainText('No usable photographs returned', {
    timeout: 30000,
  });
  await page.getByRole('tab', { name: 'Faults', exact: true }).click();
  await expect(page.locator('.street-fault-result').first()).toBeVisible({ timeout: 20000 });
  await page.getByRole('tab', { name: 'Learn', exact: true }).click();
  await page.getByRole('button', { name: 'Explain using recorded evidence', exact: true }).click();
  await expect(page.locator('.street-panel-content')).toContainText('shortest WGS84', { timeout: 20000 });
  await page.screenshot({ path: '../../artifacts/reports/street-davao-science.png', fullPage: true });
  await page.getByRole('tab', { name: 'Location', exact: true }).click();
  let requests = 0;
  page.on('request', (r) => {
    if (r.url().includes('/api/geocode?')) requests++;
  });
  await page.getByLabel('Street address search').fill('Davao City Hall');
  expect(requests).toBe(0);
  await locate(page, '0', '-140', 'panoramax');
  await expect(page.locator('.street-panel-content')).toContainText('No usable photographs returned', {
    timeout: 30000,
  });
  await page
    .getByRole('tablist', { name: 'Street information tabs' })
    .getByRole('tab', { name: 'Forecast', exact: true })
    .click();
  await expect(page.locator('.street-panel-content')).toContainText(
    'Outside the evaluated Philippine research grid',
    { timeout: 20000 }
  );
  await page.setViewportSize({ width: 768, height: 1024 });
  await page.screenshot({ path: '../../artifacts/reports/street-tablet-unavailable.png', fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true);
});

test('Street provider errors stay honest and 3D city geometry has a data notice', async ({ page }) => {
  await page.route('**/api/street/nearby?**', (route) =>
    route.fulfill({ status: 503, json: { error: 'SYNTHETIC TEST FAILURE ONLY' } })
  );
  await enter(page);
  await locate(page, '14.5995', '120.9842', 'kartaview');
  await expect(page.locator('.street-panel-content')).toContainText('Provider failed', { timeout: 15000 });
  await page.getByRole('button', { name: '← Exit Street Explorer', exact: true }).click();
  await page.getByLabel('Earth projection', { exact: true }).selectOption('city');
  await expect(page.locator('.city-height-note')).toContainText('supplied render heights');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-city-view', 'true');
});

test('Street Berlin perspective delivery and geodesic fit remain independent of panorama coverage', async ({
  page,
}) => {
  test.setTimeout(90000);
  await enter(page);
  await locate(page, '52.52', '13.405');
  const choice = page
    .locator('.street-image-results button')
    .filter({ hasText: 'panoramax · Perspective photograph' })
    .first();
  await expect(choice).toBeVisible({ timeout: 30000 });
  await choice.click();
  const photograph = page.locator('.street-perspective img');
  await expect
    .poll(
      () => photograph.evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth > 0),
      { timeout: 30000 }
    )
    .toBe(true);
  await expect(page.locator('.street-panorama-canvas')).toHaveCount(0);
  await expect(page.locator('.street-photo-kind')).toContainText('not a 360° panorama');
  await page.getByText('Overhead map · legend', { exact: true }).click();
  await page.getByRole('button', { name: 'Fit scientific context', exact: true }).click();
  await expect
    .poll(async () => JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!).zoom, {
      timeout: 15000,
    })
    .toBeLessThan(14);
  await page.getByLabel('Photograph zoom', { exact: true }).focus();
  await page.getByLabel('Photograph zoom', { exact: true }).press('ArrowRight');
  await expect(page.getByLabel('Photograph zoom', { exact: true })).toHaveValue('1.25');
  await page.screenshot({ path: '../../artifacts/reports/street-berlin-perspective.png', fullPage: true });
});

test('Street controls remain reachable on a phone and at large browser text scale', async ({ page }) => {
  test.setTimeout(90000);
  await page.setViewportSize({ width: 390, height: 844 });
  await enter(page);
  await locate(page, '0', '-140', 'panoramax');
  await expect(page.locator('.street-panel-content')).toContainText('No usable photographs returned', {
    timeout: 30000,
  });
  const toolbar = await page.locator('.street-toolbar').boundingBox();
  const map = await page.locator('.map-canvas').boundingBox();
  expect(map!.y).toBeGreaterThanOrEqual(toolbar!.y + toolbar!.height - 1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true);
  await page.screenshot({ path: '../../artifacts/reports/street-phone.png', fullPage: true });
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.evaluate(() => {
    document.documentElement.style.zoom = '2';
  });
  await expect(page.getByRole('button', { name: '← Exit Street Explorer', exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true);
  await page.screenshot({ path: '../../artifacts/reports/street-large-text.png', fullPage: true });
  await page.getByRole('button', { name: '← Exit Street Explorer', exact: true }).click();
  await expect(page.locator('.street-explorer')).toHaveCount(0);
});
