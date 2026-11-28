import { test, expect } from '@playwright/test';

for (const theme of ['dark', 'light'] as const) {
  test(`source fault names and missing-name explanations work in ${theme} mode`, async ({
    page,
    request,
  }) => {
    test.setTimeout(75000);
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    const response = await request.get('/api/global/faults');
    expect(response.ok()).toBe(true);
    const data = await response.json();
    type Fault = {
      id: string;
      properties: { name: string; name_status: string; fault_system_name?: string };
      bbox: number[];
    };
    const faults = data.features as Fault[];
    const group = faults.find((f) => f.properties.name_status === 'group_only')!;
    const missing = faults.find((f) => f.properties.name_status === 'not_supplied')!;
    expect(group).toBeTruthy();
    expect(missing).toBeTruthy();
    await page.goto('/faults');
    await page.getByLabel('Application theme', { exact: true }).selectOption(theme);
    await expect(page.locator('.map-shell')).toHaveAttribute('data-faults-loaded', 'true', {
      timeout: 25000,
    });
    for (const feature of [group, missing]) {
      await page.getByLabel('Search mapped faults').fill(feature.id);
      await page
        .locator('.fault-list button')
        .filter({ has: page.getByText(feature.properties.name, { exact: true }) })
        .click();
      const panel = page.getByLabel('Fault information', { exact: true });
      await expect(panel.getByRole('heading', { level: 2 })).toHaveText(feature.properties.name);
      await expect(panel).toContainText('Not supplied in source');
      if (feature === group) {
        await expect(panel.locator('.fault-name-explanation')).toContainText('group/system name');
        await expect(panel).toContainText(feature.properties.fault_system_name!);
      } else {
        await expect(panel.locator('.fault-name-explanation')).toContainText('not an official fault name');
      }
      await expect(page.locator('.map-shell')).toHaveAttribute('data-selected-fault', feature.id);
      // Selection must move from Alaska to the Caribbean, even with viewport loading enabled.
      const latitude = (feature.bbox[1] + feature.bbox[3]) / 2;
      const longitude = (feature.bbox[0] + feature.bbox[2]) / 2;
      await expect
        .poll(async () => {
          const camera = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera')) || '{}');
          return camera.center ? Math.abs(camera.center[1] - latitude) : 180;
        })
        .toBeLessThan(6);
      await expect
        .poll(async () => {
          const camera = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera')) || '{}');
          return camera.center ? Math.abs(((camera.center[0] - longitude + 540) % 360) - 180) : 180;
        })
        .toBeLessThan(10);
      await expect(page.locator('.map-shell')).toHaveAttribute('data-basemap-loaded', 'true', {
        timeout: 25000,
      });
      await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
      await page.screenshot({
        path: `../../artifacts/reports/fault-name-${feature === group ? 'group' : 'missing'}-${theme}.png`,
        fullPage: true,
      });
      await panel.getByRole('button', { name: 'Close fault information', exact: true }).click();
    }
    expect(errors).toEqual([]);
  });
}
