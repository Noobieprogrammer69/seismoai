import { test, expect, type Locator, type Page } from '@playwright/test';

async function expectSeparate(first: Locator, second: Locator) {
  const a = await first.boundingBox();
  const b = await second.boundingBox();
  expect(a).not.toBeNull();
  expect(b).not.toBeNull();
  expect(
    a!.x + a!.width <= b!.x + 1 ||
      b!.x + b!.width <= a!.x + 1 ||
      a!.y + a!.height <= b!.y + 1 ||
      b!.y + b!.height <= a!.y + 1,
    `${await first.getAttribute('class')} ${JSON.stringify(a)} overlaps ${await second.getAttribute('class')} ${JSON.stringify(b)}`
  ).toBe(true);
}

async function expectLoadedMap(page: Page, theme: string) {
  const map = page.locator('.map-shell');
  await expect(map).toHaveAttribute('data-applied-map-style', theme, { timeout: 30000 });
  await expect(map).toHaveAttribute('data-ready', 'true', { timeout: 30000 });
  await expect(map).toHaveAttribute('data-observations-loaded', 'true', { timeout: 30000 });
  await expect(map).toHaveAttribute('data-basemap-loaded', 'true', { timeout: 30000 });
  await expect
    .poll(() => page.locator('.map-canvas').getAttribute('data-basemap-features').then(Number))
    .toBeGreaterThan(0);
  await expect.poll(() => map.getAttribute('data-events').then(Number)).toBeGreaterThan(0);
}

for (const viewport of [
  { name: 'desktop', width: 1440, height: 1100 },
  { name: 'tablet', width: 1024, height: 900 },
  { name: 'phone', width: 390, height: 844 },
]) {
  test(`loaded map credits and catalog context stay separate on ${viewport.name}`, async ({ page }) => {
    test.setTimeout(120000);
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto('/map');
    // Close the phone drawer so the map's bottom controls can be inspected and used.
    const closePanel = page.getByRole('button', { name: 'Collapse information panel', exact: true });
    if (viewport.name !== 'desktop' && (await closePanel.isVisible())) await closePanel.click();
    const canvas = await page.locator('.maplibregl-canvas').elementHandle();
    expect(canvas).not.toBeNull();

    for (const theme of ['light', 'dark']) {
      await page.getByLabel('Application theme', { exact: true }).selectOption(theme);
      await expectLoadedMap(page, theme);
      await expect(page.locator('.maplibregl-canvas')).toHaveCount(1);
      expect(await canvas!.evaluate((element) => element.isConnected)).toBe(true);

      const credits = page.locator('.map-canvas .maplibregl-ctrl-attrib');
      const toggle = credits.getByLabel('Toggle attribution', { exact: true });
      if (await toggle.isVisible()) {
        // Exercise native keyboard expansion rather than changing MapLibre's DOM or classes.
        await toggle.focus();
        if (!(await credits.evaluate((element) => element.classList.contains('maplibregl-compact-show'))))
          await toggle.press('Enter');
      }
      const links = credits.locator('.maplibregl-ctrl-attrib-inner');
      await expect(links).toBeVisible();
      await expect(links).toContainText('OpenStreetMap');
      await expect(links).toContainText('OpenFreeMap');
      await expect(links).toContainText('GEM');
      await expect(links.getByRole('link', { name: 'Style / licenses', exact: true })).toHaveAttribute(
        'href',
        '/maps/LICENSES.md'
      );
      expect(await links.getByRole('link').count()).toBeGreaterThanOrEqual(4);
      for (const link of await links.getByRole('link').all()) {
        await expect(link).toBeVisible();
        await expect(link).toHaveAttribute('href', /^(https?:\/\/|\/maps\/)/);
      }

      const context = page.locator('.map-context');
      await expect(context).toContainText(/USGS ComCat.*\d+ displayed \/ \d+ matching/);
      await expectSeparate(credits, context);
      for (const selector of ['.map-coordinates', '.maplibregl-ctrl-scale', '.map-legend'])
        await expectSeparate(credits, page.locator(selector));
      for (const selector of ['.geosearch', '.globe-toolbar', '.map-tools', '.map-legend', '.map-coordinates'])
        await expectSeparate(page.locator('.maplibregl-ctrl-scale'), page.locator(selector));
      const map = await page.locator('.map-canvas').boundingBox();
      const footer = await context.boundingBox();
      expect(map!.y + map!.height).toBeLessThanOrEqual(footer!.y + 1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(
        true
      );
      await page.screenshot({
        path: `../../artifacts/reports/map-attribution-${viewport.name}-${theme}.png`,
        fullPage: true,
      });
      if (await toggle.isVisible()) {
        await toggle.focus();
        await toggle.press('Enter');
        await expect(links).toBeHidden();
      }
    }
    expect(errors).toEqual([]);
  });
}
