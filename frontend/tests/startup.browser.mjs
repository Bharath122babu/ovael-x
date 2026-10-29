import assert from 'node:assert/strict';
import { chromium } from 'playwright';

// Cold browser, 1.6 Mbps / 150 ms round trip, 4x CPU slowdown. No API credentials.
const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage();
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false, latency: 150, downloadThroughput: 200000, uploadThroughput: 100000,
  });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  const requests = [], errors = [];
  let transferred = 0;
  page.on('request', request => requests.push(request.url()));
  page.on('pageerror', error => errors.push(error.message));
  cdp.on('Network.loadingFinished', event => { transferred += event.encodedDataLength; });
  const start = performance.now();
  await page.goto(process.env.OVAEL_TEST_URL || 'http://127.0.0.1:5173/learn', { waitUntil: 'domcontentloaded' });
  const signIn = page.getByRole('button', { name: 'Sign in to workspace' });
  await signIn.waitFor({ timeout: 60000 });
  await signIn.waitFor({ state: 'visible' });
  await page.waitForFunction(() => !document.querySelector('button[type="submit"]')?.disabled);
  const readyMs = Math.round(performance.now() - start);
  await page.waitForTimeout(1000);
  const report = {
    readyMs, requests: requests.length, transferredBytes: transferred,
    mediaRequests: requests.filter(url => /\.(mp4|jpg)(\?|$)/.test(url)).length,
    sourceModuleRequests: requests.filter(url => /\/src\/|\/node_modules\//.test(url)).length,
    workspaceRequests: requests.filter(url => /screens\/|screens-|TeacherWorkspace|LearnerWorkspace|LearnScreen|CoursesScreen|mermaid|remark|katex/i.test(url)),
    pageErrors: errors,
  };
  console.log(JSON.stringify(report, null, 2));
  if (process.env.OVAEL_ASSERT_BUILT === '1') {
    assert.equal(report.mediaRequests, 0, 'Login must not download background media');
    assert.equal(report.sourceModuleRequests, 0, 'Serve the build, not Vite development modules');
    assert.deepEqual(report.workspaceRequests, [], 'Login must not download learning/teacher screens');
    assert.deepEqual(errors, []);
    assert.ok(readyMs < 15000, `Sign-in took ${readyMs} ms in controlled throttled test`);
  }
} finally { await browser.close(); }
