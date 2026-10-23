/* Explicitly run against a disposable loopback staging stack, never production. */
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

async function main() {
  const base = new URL(process.env.OVAEL_E2E_BASE_URL || "https://localhost:58805");
  assert(["localhost", "127.0.0.1", "[::1]"].includes(base.hostname), "Only disposable loopback staging is allowed");
  const output = path.resolve(__dirname, "../../docs/implementation/browser");
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  const username = `qa_${Date.now()}`;
  const password = "Synthetic-only-pass-2026!";
  const steps = [];
  try {
    await page.goto(base.href);
    await page.getByRole("button", { name: "Create account", exact: true }).click();
    await page.getByLabel("Learner ID or Username", { exact: true }).fill(username);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Create learner account" }).click();
    await page.locator("#confirm-recovery-saved").check();
    await page.getByRole("button", { name: "I have saved my key — Continue to Workspace" }).click();
    await page.getByRole("button", { name: "I saved it", exact: true }).click();
    await page.getByRole("button", { name: "Progress", exact: true }).first().click();
    await page.getByRole("tab", { name: "Memory & Notes" }).click();
    await page.getByRole("heading", { name: "Saved memory is off" }).waitFor();
    steps.push("Browser registration, recovery acknowledgment, and opt-in memory default");

    await page.getByRole("button", { name: "Settings", exact: true }).first().click();
    await page.getByRole("button", { name: /Enable Saved Memory|Resume Memory Updates/ }).click();
    await page.getByRole("button", { name: "Pause Memory Updates" }).waitFor();
    await page.getByRole("button", { name: "Progress", exact: true }).first().click();
    await page.getByRole("tab", { name: "Memory & Notes" }).click();
    await page.getByLabel("Subject", { exact: true }).selectOption("BIO");
    await page.getByRole("button", { name: "New note", exact: true }).click();
    await page.getByLabel("Note title").fill("QA cell notes");
    await page.getByLabel("Markdown", { exact: true }).fill("# Cells\n\nCell membranes regulate transport.\n\n<script>window.__memoryInjected = true</script>");
    await page.getByRole("button", { name: "Save note", exact: true }).click();
    await page.getByRole("heading", { name: "QA cell notes", exact: true }).waitFor();
    assert.equal(await page.evaluate(() => window.__memoryInjected), undefined);
    steps.push("Private Markdown note create/render; script injection remains inert");

    const list = await context.request.get(new URL("/v1/memory/documents?subject_id=BIO", base).href);
    assert.equal(list.status(), 200);
    const note = (await list.json()).find(item => item.title === "QA cell notes");
    assert(note);
    const cookies = await context.cookies();
    const csrf = decodeURIComponent(cookies.find(item => item.name === "ovael_csrf").value);
    const changed = await context.request.put(new URL(`/v1/memory/notes/${note.document_id}`, base).href, {
      headers: { "X-CSRF-Token": csrf }, data: { markdown: "# Updated elsewhere\nA second tab changed this note.", expected_revision: 1 },
    });
    assert.equal(changed.status(), 200);
    await page.getByRole("button", { name: "Edit", exact: true }).click();
    await page.getByLabel("Markdown", { exact: true }).fill("My unsaved draft survives a conflict.");
    await page.getByRole("button", { name: "Save note", exact: true }).click();
    await page.getByRole("alert").filter({ hasText: "Memory changed" }).waitFor();
    assert.equal(await page.getByLabel("Markdown", { exact: true }).inputValue(), "My unsaved draft survives a conflict.");
    await page.getByRole("button", { name: "Cancel edit", exact: true }).click();
    await page.getByRole("navigation", { name: "Memory documents" }).getByRole("button", { name: /QA cell notes/ }).click();
    await page.getByRole("heading", { name: "Updated elsewhere" }).waitFor();
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export .md" }).click();
    const download = await downloadPromise;
    const downloaded = path.resolve(__dirname, "../../backend/runtime/e2e-memory.md");
    await download.saveAs(downloaded);
    assert.match(await fs.readFile(downloaded, "utf8"), /A second tab changed/);
    steps.push("Stale-edit conflict preserves draft; current revision reload and authenticated .md export");

    await page.getByRole("button", { name: "Update summary", exact: true }).click();
    await page.getByRole("status").filter({ hasText: "Memory summary updated" }).waitFor({ timeout: 40000 });
    await page.getByRole("navigation", { name: "Memory documents" }).getByRole("button", { name: /Learning overview/ }).waitFor();
    await page.screenshot({ path: path.join(output, "memory-desktop.png"), fullPage: true, animations: "disabled" });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForFunction(() => document.querySelector(".app-body").getBoundingClientRect().width >= window.innerWidth - 2);
    await page.screenshot({ path: path.join(output, "memory-mobile.png"), fullPage: true, animations: "disabled" });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), "Memory layout must fit a narrow viewport");
    await page.setViewportSize({ width: 1440, height: 1000 });
    steps.push("Durable worker summary generation and desktop/mobile layout");

    await page.getByRole("button", { name: "Materials", exact: true }).first().click();
    await page.locator('input[type="file"]').setInputFiles({ name: "qa-cell-material.md", mimeType: "text/markdown", buffer: Buffer.from("# Cell biology\nCell membranes regulate transport. Mitochondria produce ATP. The Golgi apparatus modifies and packages proteins.") });
    const card = page.locator("article.material-card-tile").filter({ hasText: "qa-cell-material.md" });
    await card.waitFor();
    await card.locator(".material-status-pill").filter({ hasText: /ready/i }).waitFor({ timeout: 45000 });
    await page.screenshot({ path: path.join(output, "materials-processed.png"), fullPage: true, animations: "disabled" });
    steps.push("Browser material upload, isolated background extraction, and automatic ready-state refresh");

    await page.getByRole("button", { name: "Settings", exact: true }).first().click();
    await page.getByRole("button", { name: "Pause Memory Updates", exact: true }).click();
    await page.getByRole("button", { name: "Progress", exact: true }).first().click();
    await page.getByRole("tab", { name: "Memory & Notes" }).click();
    await page.getByRole("heading", { name: "Saved memory is off" }).waitFor();
    const paused = await context.request.get(new URL(`/v1/memory/documents/${note.document_id}`, base).href);
    assert.equal(paused.status(), 403);
    await page.getByRole("button", { name: "Settings", exact: true }).first().click();
    await page.getByRole("button", { name: /Enable Saved Memory|Resume Memory Updates/ }).click();
    await page.getByRole("button", { name: "Progress", exact: true }).first().click();
    await page.getByRole("tab", { name: "Memory & Notes" }).click();
    await page.getByLabel("Subject", { exact: true }).selectOption("BIO");
    await page.getByRole("navigation", { name: "Memory documents" }).getByRole("button", { name: /QA cell notes/ }).click();
    await page.getByRole("heading", { name: "Updated elsewhere" }).waitFor();
    await page.getByRole("button", { name: "Delete note", exact: true }).click();
    await page.getByRole("status").filter({ hasText: "Note deleted" }).waitFor();
    const erased = await context.request.get(new URL(`/v1/memory/documents/${note.document_id}`, base).href);
    assert.equal(erased.status(), 400);
    steps.push("Consent pause denies reads; resume preserves notes; deletion removes authenticated access");

    assert.deepEqual(pageErrors, []);
    const csrfNow = decodeURIComponent((await context.cookies()).find(item => item.name === "ovael_csrf").value);
    const login = await context.request.post(new URL("/v1/auth/login", base).href, { data: { username, password } });
    assert.equal(login.status(), 200);
    const account = await login.json();
    await fs.writeFile(path.resolve(__dirname, "../../backend/runtime/e2e-account.json"), JSON.stringify({ username, password, user_id: account.user_id, base: base.href }));
    await fs.writeFile(path.join(output, "results.json"), JSON.stringify({ passed: true, steps, pageErrors, csrfPresent: Boolean(csrfNow) }, null, 2));
    console.log(JSON.stringify({ passed: true, steps: steps.length, output }));
  } catch (error) {
    if (await page.getByRole("button", { name: "I saved it", exact: true }).isVisible().catch(() => false))
      await page.getByRole("button", { name: "I saved it", exact: true }).click();
    // Screenshots deliberately exclude recovery-key setup until it is dismissed.
    if (!await page.locator("#confirm-recovery-saved").isVisible().catch(() => false))
      await page.screenshot({ path: path.join(output, "failure.png"), fullPage: true, animations: "disabled" }).catch(() => {});
    await fs.writeFile(path.join(output, "failure.txt"), String(error));
    throw error;
  } finally {
    await context.close(); await browser.close();
  }
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
