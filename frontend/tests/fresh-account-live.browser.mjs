// Explicitly invoked, real-provider browser evaluation. Never included in npm test.
import { chromium } from 'playwright';
import { randomBytes } from 'node:crypto';
import { writeFile, mkdir } from 'node:fs/promises';
const folder = '../backend/runtime/live-browser-20261029';
await mkdir(folder, { recursive: true });
const browser = await chromium.launch({ headless: true });
const report = { username: `fresh-study-${Date.now()}`, cases: [], pageErrors: [] };
const password = randomBytes(18).toString('hex');
const persist = () => writeFile(`${folder}/browser-report.json`, JSON.stringify(report, null, 2));
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  page.on('pageerror', e => report.pageErrors.push(e.message));
  await page.goto('http://127.0.0.1:5173/courses');
  await page.getByRole('tab', { name: 'Create Account' }).click();
  await page.locator('#auth-username').fill(report.username);
  await page.locator('#auth-password').fill(password);
  const registration = page.waitForResponse(r => r.url().endsWith('/v1/auth/register'));
  await page.getByRole('button', { name: 'Create learner account' }).click();
  const account = await (await registration).json();
  await writeFile(`${folder}/private-account.json`, JSON.stringify({ username: report.username, password, recoveryKey: account.recovery_key }));
  await page.locator('#confirm-recovery-saved').check();
  await page.getByRole('button', { name: 'I have saved my key — Continue to Workspace' }).click();
  await page.getByRole('button', { name: 'Paste material' }).waitFor();
  report.initialCourseCount = await page.locator('.course-card-tile').count();
  await page.getByRole('button', { name: 'Paste material' }).click();
  await page.getByLabel('Course title').fill('Database keys — fresh account');
  await page.getByLabel('Learning material').fill(`## Primary keys
A primary key uniquely identifies each row in a relational table. Every primary key value must be unique and cannot be null. In Students(StudentID, Name), StudentID is the primary key. Maya has StudentID 101 and Arun has StudentID 102. These distinct IDs distinguish the two rows even if two students share a name. Trying to insert another row with StudentID 101 violates this primary key's uniqueness constraint. Null means a missing or unknown value and cannot be a primary key. A composite primary key combines columns; their combined values must be unique and each component is non-null. This lesson concerns uniqueness and non-nullability, not choosing between surrogate and natural keys.
## Foreign keys
A foreign key links related tables by referencing a declared unique or primary key. Enrolments.StudentID can reference Students.StudentID. Several enrolments may reference student 101, so foreign key values need not be unique. With a foreign key constraint enforced, a non-null reference must match a referenced key.`);
  await page.getByRole('button', { name: 'Review chapters' }).click();
  await page.getByRole('button', { name: 'Create course', exact: true }).click();
  await page.getByRole('button', { name: 'Start or resume course' }).waitFor({ timeout: 20000 });
  const startResponse = page.waitForResponse(r => /\/study-courses\/[^/]+\/start$/.test(r.url()), { timeout: 100000 });
  await page.getByRole('button', { name: 'Start or resume course' }).click();
  async function record(label, response) {
    const value = await response.json();
    report.cases.push({ label, http: response.status(), sessionId: value.teaching_session_id,
      move: value.move, evaluation: value.evidence?.evaluation });
    await persist();
    return value;
  }
  await record('first_lesson', await startResponse);
  await page.getByText('Chapter 1 of 2').waitFor();
  await page.getByLabel('Your question').fill('Explain why primary keys cannot be null or duplicated using student IDs 101 and 102.');
  const question = page.waitForResponse(r => r.url().endsWith('/turns'), { timeout: 100000 });
  await page.getByRole('button', { name: 'Ask a question', exact: true }).click();
  await record('question', await question);
  const practice = page.waitForResponse(r => r.url().endsWith('/turns'), { timeout: 100000 });
  await page.getByRole('button', { name: 'Practice', exact: true }).click();
  await record('practice_button', await practice);
  await context.storageState({ path: `${folder}/private-browser-state.json` });
  await page.screenshot({ path: `${folder}/fresh-account-lesson.png`, fullPage: true });
  report.completed = true;
} catch (error) {
  report.failure = { name: error.name, message: error.message.slice(0, 600) };
} finally {
  await persist();
  console.log(JSON.stringify({ username: report.username, initialCourseCount: report.initialCourseCount,
    cases: report.cases.map(c => ({ label: c.label, http: c.http, status: c.move?.content_status,
      type: c.move?.answer_type, validation: c.move?.validation_state, content: c.move?.content })),
    pageErrors: report.pageErrors, failure: report.failure }));
  await browser.close();
}
