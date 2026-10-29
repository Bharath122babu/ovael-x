import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { readFile } from 'node:fs/promises';
// Uses a local existing account; does not create data or invoke a model.
const accountPath = process.env.OVAEL_BROWSER_ACCOUNT || '../backend/runtime/live-browser-20261029/private-account.json';
const account = JSON.parse(await readFile(accountPath, 'utf8'));
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto('http://127.0.0.1:5173/courses');
  await page.locator('#auth-username').fill(account.username);
  await page.locator('#auth-password').fill(account.password);
  await page.getByRole('button', { name: 'Sign in to workspace' }).click();
  await page.locator('.side-rail').waitFor();
  for (const width of [1440, 1024, 800]) {
    await page.setViewportSize({ width, height: 1000 });
    for (const collapsed of [false, true]) {
      if (await page.locator('.app-frame').evaluate(e => e.classList.contains('sidebar-collapsed')) !== collapsed) {
        await page.locator('.sidebar-toggle-btn').click();
      }
      const layout = await page.evaluate(() => {
        const rail = document.querySelector('.side-rail').getBoundingClientRect();
        const body = document.querySelector('.app-body').getBoundingClientRect();
        const clipped = [...document.querySelectorAll('.nav-label')].filter(e => getComputedStyle(e).display !== 'none' && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent);
        return { right: rail.right, left: body.left, edge: body.right, clipped, footer: !!document.querySelector('.nav-footer') };
      });
      assert.ok(Math.abs(layout.right - layout.left) < 1, JSON.stringify(layout));
      assert.ok(Math.abs(layout.edge - width) < 1, JSON.stringify(layout));
      assert.deepEqual(layout.clipped, []);
      assert.equal(layout.footer, false);
      await page.locator('.nav-item').filter({ hasText: 'Courses' }).click();
      await page.waitForURL('**/courses');
      await page.locator('.nav-item').filter({ hasText: 'Settings' }).click();
      await page.waitForURL('**/settings');
    }
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
  await page.locator('.side-rail.is-open').waitFor();
  await page.locator('.nav-item').filter({ hasText: 'Courses' }).click();
  await page.waitForURL('**/courses');
  assert.equal(await page.locator('.side-rail').evaluate(e => e.classList.contains('is-open')), false);
  console.log('Sidebar passed: readable labels, aligned expanded/collapsed layout, tab switching at 3 desktop widths, mobile navigation, no status footer.');
} finally {
  await browser.close();
}
