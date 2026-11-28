import { test, expect } from '@playwright/test';

test('country coverage gaps and distinct European source models are usable in both themes', async ({
  page,
  request,
}) => {
  test.setTimeout(100000);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const response = await request.get('/api/global/faults/coverage');
  expect(response.ok()).toBe(true);
  const coverage = await response.json();
  const iceland = coverage.countries.find((c: { code: string }) => c.code === 'ISL');
  expect(iceland.mapped_segments).toBe(0);
  expect(iceland.efsm20_source_models).toBeGreaterThan(0);
  await page.goto('/faults');
  await page.getByText('Fault coverage by country', { exact: true }).click();
  await page.getByLabel('Fault coverage country', { exact: true }).selectOption('ISL');
  const panel = page.getByLabel('Selected country fault coverage', { exact: true });
  await expect(panel).toContainText('This does not mean no faults exist');
  await expect(panel).toContainText(`${iceland.efsm20_source_models} EFSM20`);
  await panel.getByRole('link', { name: 'Open Country Intelligence' }).click();
  await expect(page.getByLabel('Country intelligence selection')).toHaveValue('ISL');
  await expect(page.locator('.analysis-inspector')).toContainText(
    'No mapped fault records in the acquired inventory'
  );
  await expect(page.locator('.map-shell')).toHaveAttribute('data-regional-models-visible', 'true');
  await expect
    .poll(async () => Number(await page.locator('.map-shell').getAttribute('data-regional-models-loaded')))
    .toBeGreaterThan(0);
  await page.getByLabel('Earth projection').selectOption('mercator');
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-active-projection', 'mercator');
  await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
  const models = await (await request.get('/api/geology/efsm20?west=-25&east=-13&south=63&north=67')).json();
  const model = models.features.find(
    (f: { properties: { idfs: string } }) => f.properties.idfs === 'ISCF007'
  );
  const points = model.geometry.coordinates as number[][];
  const [longitude, latitude] = points[Math.floor(points.length / 2)];
  const camera = JSON.parse((await page.locator('.map-canvas').getAttribute('data-camera'))!);
  const canvas = await page.locator('.map-canvas').boundingBox();
  expect(canvas).toBeTruthy();
  // Project an actual source coordinate into the actual flat-map camera, then click its rendered line.
  const mercatorY = (lat: number) =>
    (1 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / Math.PI) / 2;
  const scale = 512 * 2 ** camera.zoom;
  await page.mouse.click(
    canvas!.x + canvas!.width / 2 + ((longitude - camera.center[0]) / 360) * scale,
    canvas!.y + canvas!.height / 2 + (mercatorY(latitude) - mercatorY(camera.center[1])) * scale
  );
  const info = page.getByLabel('Regional fault-source model', { exact: true });
  await expect(info).toBeVisible();
  await expect(info).toContainText('It can be buried');
  await expect(info).toContainText('CC BY 4.0');
  for (const theme of ['light', 'dark']) {
    await page.getByLabel('Application theme', { exact: true }).selectOption(theme);
    await expect(page.locator('.map-shell')).toHaveAttribute('data-map-style', theme);
    await expect(page.locator('.map-shell')).toHaveAttribute('data-ready', 'true', { timeout: 25000 });
    await expect(info).toBeVisible();
    await expect(page.locator('.map-canvas')).toHaveAttribute('data-map-idle', 'true', { timeout: 25000 });
    await page.screenshot({
      path: `../../artifacts/reports/fault-coverage-iceland-${theme}.png`,
      fullPage: true,
    });
  }
  await info.getByRole('button', { name: 'Close regional model information' }).click();
  await page.getByRole('button', { name: 'Map layers', exact: true }).click();
  await expect(page.getByLabel('European fault-source models (EFSM20)', { exact: true })).toBeChecked();
  await page.getByLabel('European fault-source models (EFSM20)', { exact: true }).uncheck();
  await expect(page.locator('.map-shell')).toHaveAttribute('data-regional-models-visible', 'false');
  await page.getByLabel('European fault-source models (EFSM20)', { exact: true }).check();
  await page.getByLabel('Opacity layer').selectOption('regionalModels');
  const opacity = page.getByLabel('Layer opacity', { exact: true });
  await opacity.focus();
  await opacity.press('Home');
  for (let i = 0; i < 8; i++) await opacity.press('ArrowRight');
  await expect(page.getByText('50%', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Close layers', exact: true }).click();
  await page.setViewportSize({ width: 768, height: 900 });
  await page.screenshot({ path: '../../artifacts/reports/fault-coverage-tablet.png', fullPage: true });
  expect(errors).toEqual([]);
});
