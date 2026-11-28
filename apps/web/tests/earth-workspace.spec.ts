import { test, expect } from '@playwright/test';

test('Earth modes preserve one renderer, camera, selection and real data', async ({ page }) => {
  test.setTimeout(90000);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/map');
  await expect(page.locator('.event-row').first()).toBeVisible({ timeout: 25000 });
  await page.locator('.event-row').first().click();
  const detail = await page.locator('.selected-heading').textContent();
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  const camera = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!);
  await page
    .locator('.maplibregl-canvas')
    .evaluate((el) => el.setAttribute('data-test-renderer', 'preserved'));
  const modeBar = page.getByRole('tablist', { name: 'Earth exploration mode' });
  for (const mode of ['Geology', 'Underground', 'Forecast', 'Historical', 'Surface']) {
    await modeBar.getByRole('tab', { name: mode, exact: true }).click();
    await expect(page.locator('.maplibregl-canvas')).toHaveCount(1);
    await expect(page.locator('.maplibregl-canvas')).toHaveAttribute('data-test-renderer', 'preserved');
    const actual = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!);
    expect(actual.center[0]).toBeCloseTo(camera.center[0], 3);
    expect(actual.center[1]).toBeCloseTo(camera.center[1], 3);
    expect(actual.zoom).toBeCloseTo(camera.zoom, 3);
  }
  await page.getByRole('tab', { name: 'Details', exact: true }).click();
  await expect(page.locator('.selected-heading')).toHaveText(detail!);
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await page.getByText('Layer studio · presets', { exact: true }).click();
  await page.getByLabel('Scientific layer preset').selectOption('geology');
  await expect
    .poll(
      async () => JSON.parse((await page.locator('.map-shell').getAttribute('data-layer-visibility'))!).plates
    )
    .toBe(true);
  await page.getByLabel('Layer preset name').fill('Tectonic research');
  await page.getByRole('button', { name: 'Save layer preset', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Tectonic research', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Close layers', exact: true }).click();
  await page.screenshot({ path: '../../artifacts/reports/nextgen-earth-modes.png', fullPage: true });
  await page.reload();
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await page.getByText('Layer studio · presets', { exact: true }).click();
  await page.getByRole('button', { name: 'Tectonic research', exact: true }).click();
  await expect
    .poll(
      async () => JSON.parse((await page.locator('.map-shell').getAttribute('data-layer-visibility'))!).plates
    )
    .toBe(true);
  expect(errors).toEqual([]);
});

test('Earth historical timeline and observed underground section use real observations', async ({ page }) => {
  test.setTimeout(90000);
  await page.goto('/map?mode=history');
  await expect(page.getByLabel('Earth time machine', { exact: true })).toBeVisible();
  await expect(page.locator('.event-row').first()).toBeVisible({ timeout: 25000 });
  const all = Number(await page.locator('.map-shell').getAttribute('data-events'));
  await page.locator('.event-row').first().click();
  const dailyCanvas = page
    .getByRole('img', { name: 'Daily observed earthquake counts' })
    .locator('canvas')
    .first();
  await dailyCanvas.evaluate((el) => el.setAttribute('data-test-chart', 'preserved'));
  const slider = page.getByLabel('Earth history timeline', { exact: true });
  await slider.focus();
  await slider.press('Home');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-events', '0');
  await expect(
    page.getByRole('status').filter({ hasText: 'selected event is later than the replay cutoff' })
  ).toBeVisible();
  await page.getByRole('button', { name: 'Reveal loaded history', exact: true }).click();
  await expect
    .poll(async () => Number(await page.locator('.map-shell').getAttribute('data-events')))
    .toBe(all);
  await expect(dailyCanvas).toHaveAttribute('data-test-chart', 'preserved');
  await page.getByRole('tab', { name: 'Underground', exact: true }).click();
  await page.getByRole('button', { name: 'Calculate depth section', exact: true }).click();
  await expect(page.getByRole('img', { name: 'Earth observed depth section', exact: true })).toBeVisible({
    timeout: 25000,
  });
  await expect(page.getByLabel('Underground section tool', { exact: true })).toContainText(
    'recorded hypocenters'
  );
  await page.getByRole('button', { name: 'Pick section start', exact: true }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Select the section start' })).toBeVisible();
  await page.locator('.map-canvas').scrollIntoViewIfNeeded();
  const canvas = await page.locator('.map-canvas').boundingBox();
  await page.mouse.move(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  const coordinates = (await page.locator('.map-coordinates').textContent())!.match(
    /([\d.]+)°\s*([NS])\s+([\d.]+)°\s*([EW])/
  )!;
  expect(coordinates).toBeTruthy();
  const latitude = Number(coordinates[1]) * (coordinates[2] === 'S' ? -1 : 1);
  const longitude = Number(coordinates[3]) * (coordinates[4] === 'W' ? -1 : 1);
  await page.mouse.click(canvas!.x + canvas!.width / 2, canvas!.y + canvas!.height / 2);
  await expect
    .poll(async () =>
      Number(await page.getByLabel('Earth section start latitude', { exact: true }).inputValue())
    )
    .toBeCloseTo(latitude, 2);
  expect(
    Number(await page.getByLabel('Earth section start longitude', { exact: true }).inputValue())
  ).toBeCloseTo(longitude, 2);
  await expect(page.locator('.section-result-context')).toContainText('Inputs changed. Recalculate');
  await expect(page.locator('.section-result-context')).toContainText('10°, 120° to 10°, 128°');
  await page.screenshot({ path: '../../artifacts/reports/nextgen-underground.png', fullPage: true });
});

test('event deep links expose real official products, local revisions and command navigation', async ({
  page,
}) => {
  test.setTimeout(90000);
  await page.goto('/map?event=us6000jllz');
  await expect(page.locator('.selected-heading')).toContainText('7.8', { timeout: 25000 });
  await expect(page.getByLabel('Event intelligence', { exact: true })).toContainText('Pazarcik');
  await page.getByText('Official scientific products & revision history', { exact: true }).click();
  const info = page.getByLabel('Event intelligence', { exact: true });
  await expect(info.getByText('Official ShakeMap · 1 available version', { exact: true })).toBeVisible({
    timeout: 25000,
  });
  await info.getByText('Locally observed origin revision timeline', { exact: true }).click();
  await expect(info).toContainText('Local acquisition history, not original publication history');
  await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 25000 });
  for (const theme of ['light', 'dark']) {
    await page.getByLabel('Application theme', { exact: true }).selectOption(theme);
    await expect(page.locator('.map-shell')).toHaveAttribute('data-applied-map-style', theme, {
      timeout: 25000,
    });
    await expect(page.locator('.map-shell')).toHaveAttribute('data-ready', 'true', { timeout: 25000 });
    await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', {
      timeout: 25000,
    });
    await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
    await expect
      .poll(async () => Number(await page.locator('.map-canvas').getAttribute('data-basemap-features')), {
        timeout: 25000,
      })
      .toBeGreaterThan(0);
    await page.screenshot({ path: `../../artifacts/reports/nextgen-event-${theme}.png`, fullPage: true });
  }
  await page.keyboard.press('Control+k');
  const palette = page.getByRole('dialog', { name: 'Workspace command palette', exact: true });
  await expect(palette).toBeVisible();
  await palette.getByLabel('Search workspaces', { exact: true }).fill('Catalog quality');
  await palette.getByRole('button', { name: 'Catalog quality', exact: false }).click();
  await expect(page).toHaveURL(/\/quality$/);
});

test('aftershock research displays actual development scores without a skill claim', async ({
  page,
  request,
}) => {
  const response = await request.get('/api/research/aftershock-benchmark');
  expect(response.ok()).toBe(true);
  const actual = await response.json();
  expect(actual.available).toBe(true);
  expect(actual.retrained).toBe(false);
  expect(actual.promoted).toBe(false);
  expect(actual.protocol.final_test_period_used).toBe(false);
  await page.goto('/aftershocks');
  const panel = page.getByLabel('Aftershock development benchmark', { exact: true });
  await expect(panel).toBeVisible();
  await expect(panel).toContainText('Insufficient independent sample');
  await expect(panel).toContainText(actual.scores[0].etas.brier.toFixed(4));
  await expect(panel).toContainText(actual.scores[0].background.brier.toFixed(4));
  await panel.getByText('Protocol, uncertainty and limitations', { exact: true }).click();
  await expect(panel).toContainText(actual.protocol_hash);
  await page.screenshot({ path: '../../artifacts/reports/nextgen-aftershock-evidence.png', fullPage: true });
});
