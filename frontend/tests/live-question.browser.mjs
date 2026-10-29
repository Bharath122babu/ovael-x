import { chromium } from 'playwright';
import { readFile, writeFile, unlink } from 'node:fs/promises';
const folder = '../backend/runtime/live-browser-20261029';
const label = process.argv[2] || 'question';
const fault = label.startsWith('fallback');
const account = JSON.parse(await readFile(`${folder}/private-account.json`, 'utf8'));
const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:5173/courses');
  await page.locator('#auth-username').fill(account.username);
  await page.locator('#auth-password').fill(account.password);
  await page.getByRole('button', { name: 'Sign in to workspace' }).click();
  await page.locator('.course-card-tile').filter({ hasText: 'Database keys — fresh account' })
    .getByRole('button', { name: 'Continue', exact: true }).click();
  await page.getByText('Chapter 2 of 2').waitFor();
  await page.getByLabel('Your question').fill(label.startsWith('unsupported')
    ? "Tell me today's football results in Spain."
    : 'Explain why foreign keys may repeat using student 101 and several enrolments.');
  if (fault) await writeFile(`${folder}/force-missing-primary`, 'operator-controlled 404 test');
  const response = page.waitForResponse(r => r.url().endsWith('/turns'), { timeout: 100000 });
  await page.getByRole('button', { name: 'Ask a question', exact: true }).click();
  const result = await (await response).json();
  await writeFile(`${folder}/${label}.json`, JSON.stringify(result, null, 2));
  await page.screenshot({ path: `${folder}/${label}.png`, fullPage: true });
  console.log(JSON.stringify({ label, status: result.move?.content_status, message: result.move?.content,
    worker: result.move?.decision_trace?.worker }));
} finally {
  if (fault) await unlink(`${folder}/force-missing-primary`).catch(() => {});
  await browser.close();
}
