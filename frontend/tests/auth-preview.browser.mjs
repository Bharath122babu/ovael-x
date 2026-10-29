import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [], mutations = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => { if (request.method() !== 'GET') mutations.push(request.url()); });
  await page.goto('http://127.0.0.1:5173/');
  const preview = page.getByRole('complementary', { name: 'A preview of learning with OVAEL-X' });
  await preview.waitFor();
  await page.locator('#auth-username').fill('preview-only');
  // Ignore the expected unauthenticated cookie-refresh request on startup.
  await page.waitForFunction(() => !document.querySelector('button[type="submit"]')?.disabled);
  mutations.length = 0;
  await preview.getByRole('button', { name: 'An example' }).click();
  await preview.getByRole('heading', { name: 'Give every student an identity.' }).waitFor();
  const next = preview.getByRole('button', { name: 'Your next step' });
  await next.focus(); await page.keyboard.press('Enter');
  await preview.getByRole('heading', { name: 'What if two IDs were the same?' }).waitFor();
  assert.equal(await next.getAttribute('aria-pressed'), 'true');
  assert.equal(await page.locator('#auth-username').inputValue(), 'preview-only');
  assert.deepEqual(mutations, [], 'The preview must not submit auth or create a lesson');
  await preview.getByRole('button', { name: 'Your notes' }).click();
  await page.screenshot({ path: '../backend/runtime/auth-preview-desktop.png', fullPage: true });
  for (const width of [320, 390, 768, 1024, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), `Overflow at ${width}px`);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: '../backend/runtime/auth-preview-mobile.png', fullPage: true });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  assert.equal(await preview.evaluate(element => getComputedStyle(element).animationName), 'none');
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ previewSwitches: true, keyboardWorks: true, formPreserved: true,
    noMutationRequests: true, responsiveWidths: 6, reducedMotion: true, pageErrors: errors }));
} finally { await browser.close(); }
