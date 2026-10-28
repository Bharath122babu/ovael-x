# Full User Test Report: OVAEL-X

**Tested by:** p04pranav
**Date:** 2026-10-28
**Build:** branch `Fix/Serious-Issues` @ `3117404`

I wanted to know two things: does the site work end to end when it runs the way the product intends (with a real AI model), and is any part of the UI faked (static numbers, placeholder data, buttons that do nothing)? This report records what I tested, what I found and why, with evidence for each verdict.

## How I tested

- **Stack:**
  - The backend ran from `backend/scripts/run_frontend_demo.py --live-models`: SQLite, `OVAEL_MEMORY_MODE=server`, the synthetic demo account `Bharat`.
  - The frontend ran on the Vite dev server.
  - No PostgreSQL, worker or sandbox.
- **Model:** Google Gemini, flash-lite models only. Primary `gemini-3.5-flash-lite` (the shipped default); fallback `gemini-flash-lite-latest`, because the shipped fallback `gemini-3.1-flash-lite` was unavailable (see F4).
- **Driver:** I wrote Playwright scripts and ran them in headless Chromium at a 1280×900 viewport. They clicked through the real UI and recorded every `/v1` request.
- **Cross-checks:** I compared numbers shown in the UI with the matching API response. For model features I counted outgoing Gemini requests in the backend log. To see errors the product swallows, I traced the question generation and validation functions.
- **Agent pass:** I ran the shipped default config first (`OVAEL_AGENT_EXECUTION_ENABLED=false`), then a short second pass with it set to `true` (see F1).

**What the verdicts mean**

| Verdict | Meaning |
|---|---|
| **WORKS** | Behaves as intended, backed by API or backend evidence |
| **DEGRADED** | Runs without crashing, but falls back, refuses, or works only part of the time |
| **BROKEN** | Errors, or a required capability is missing |
| **NOT_CONFIGURED** | Needs an external service or extra package that this setup lacked |
| **FAKED** | UI shows data or actions with no backend behind them |

## Summary

| WORKS | DEGRADED | BROKEN | NOT_CONFIGURED | FAKED | Total |
|---|---|---|---|---|---|
| 35 | 13 | 3 | 1 | **0** | 52 |

**Bottom line**
- **Nothing is faked.** Every count I compared (courses, documents, sessions) matched the API exactly. Every action I tried hit the backend and survived a reload. A source scan found no mock or hard-coded display data.
- **The non-AI product works:** auth, courses, library, progress, settings, MCP tokens and the teacher/class sharing loop.
- **The AI teaching loop is not ready.**
  - With the shipped defaults the model is never asked to explain anything.
  - Generated questions are often rejected and replaced, without telling the learner, by an ungraded template.
  - One model-output failure reaches the learner as a raw HTTP 400.
  - I could not demonstrate a graded answer updating progress end to end.

## What failed and why

### F1. AI explanations never run with the default config (DEGRADED)
- **Symptom:** "Explain a concept" and a typed chat question both return *"AI explanation is unavailable for Golgi Apparatus. Here is an excerpt from the available course material…"*. This takes about 1 s, with **0 Gemini requests**, even though Gemini was working (question generation succeeded in the same run).
- **Why:** the model-backed teaching path only runs when `OVAEL_AGENT_EXECUTION_ENABLED=true`. It is wired at `backend/src/adaptive_backend/app.py:139-140` (`review_teaching` / `tool_teaching`) and `teaching.py:768`. The flag defaults to `false` (`config.py:203`, `.env.example:15`), and the demo launcher doesn't set it. The documented local setup turns it on (`docs/implementation/OPERATIONS.md:15`).
- **Evidence:** with the flag set to `true`, the same chat question returned a real Gemini-written explanation (*"In a cell, the **Golgi apparatus** has the primary role of modifying…"*) in 34 s with 2 Gemini requests (draft plus review).
- **Fix:** decide whether agents should be on by default. At minimum, set the flag in `run_frontend_demo.py` and document it next to the model settings.

### F2. Generated practice questions are often rejected, then silently replaced (DEGRADED)
- **Symptom:** "Practice with me" usually shows *"In your own words, explain the core rule of Golgi Apparatus and give one example where it applies."* That is a generic template with no answer key. Some topics show *"No permitted assessment content is available for Rough Endoplasmic Reticulum"* instead.
- **Why:**
  - Gemini returns multiple-choice questions whose answer key is the option text or letter, not an index. `_validate_item` rejects them with `ValueError: MCQ answer key must be an option index` (seen for Biology and DSA stems).
  - When the validation call itself gets a 503, `_validate_generated_content` raises *"Generated item validation budget/provider unavailable"*.
  - Both errors are swallowed by `except (ModelUnavailable, ValueError, KeyError, TypeError): pass` (`teaching.py` around line 1041), which falls through to the template at `teaching.py:1084`. Nothing is logged and nothing is shown to the learner.
  - Once a model is configured, the verified question bank is skipped by design ("Anchors are deliberately excluded from the normal generated path"), so no graded question is left.
- **Evidence:** 1 of 4 Golgi practice starts produced a validated generated question (26 s, 2 Gemini requests). The other 3 fell back.
- **Fix:**
  - Normalise MCQ answer keys (letter or option text to index) before validation, or tighten the generation prompt and schema.
  - Log the swallowed exception.
  - Tell the learner when a question is ungraded.

### F3. A truncated model reply reaches the learner as a raw HTTP 400 (BROKEN)
- **Symptom:** starting a practice session returned HTTP 400 with the body `"Unterminated string starting at: line 2 column 11 (char 12)"`.
- **Why:** `semantic.py` caps generation at `max_tokens` 650/850. A "thinking" model (seen with `gemini-2.5-flash` while I was choosing a model) spends that budget before finishing the JSON. The resulting `JSONDecodeError` escapes `generate_assessment`, because it isn't one of the caught exception types, and becomes a 400.
- **Fix:** catch JSON and parse errors from model output and fall back like any other model failure. Consider a larger token cap for generation.

### F4. Default Gemini models are slow or unavailable (1 BROKEN, 2 DEGRADED)
- **What I measured** with a one-word prompt, on my key:

| Model | Role | Result |
|---|---|---|
| `gemini-3.5-flash-lite` | default primary (`config.py:269`) | HTTP 200, but 22–57 s per call |
| `gemini-3.1-flash-lite` | default fallback (`config.py:270`) | HTTP 503 "high demand" on every attempt |
| `gemini-3.1-flash-lite-preview` | — | 503 |
| `gemini-2.5-flash-lite` | — | 404, no longer available to new users |
| `gemini-flash-lite-latest` | used as fallback in this test | 200, about 28 s |

- **Impact:** starting a session took 20–36 s, with only a "Sending…" button as feedback.
- **Fix:** choose defaults that are generally available. Show progress or a timeout message during model calls.

### F5. Library upload sometimes ends `failed_retryable` (DEGRADED, cause unknown)
- **Symptom:** 2 of 4 UI uploads of a small `.md` note ended `failed_retryable` with an error beginning `UNIQUE constraint failed: document…`. The extracted-text check was skipped for those.
- **What I ruled out:**
  - The same content under a new filename.
  - Two notes with the same title.
  - `auto_route` on and off.

  All of these reach `ready` through the API.
- **Fix:** needs investigation. Capture the full error and the request parameters the UI sends.

### F6. Teachers cannot sign up from the UI (BROKEN)
- The Create Account form has no invite-code field and always registers a learner. I registered the teacher account through the API. This is the known open item 16 in `LEFT_TO_DO.md`.

### F7. Image OCR unavailable (NOT_CONFIGURED)
- `/v1/learning/extract-image` returned 503 *"Image reading is unavailable. Configure a vision service or install Tesseract."*
- Tesseract is installed on the machine, but the backend's OCR extra (`pip install -e '.[ocr]'`) is not. This is a setup gap, not a code bug.

### F8. Graded answer → progress update not demonstrated (DEGRADED)
- Because of F2, every question I reached was ungraded, so submitted answers came back `needs_review` (score `null`). I could not show the full loop (graded answer → evidence → mastery change) in the UI.

## What works

- **Auth:**
  - A bad password shows an error.
  - Login persists across a reload.
  - Sign-out works.
  - Sign-up shows a recovery key.
  - A duplicate username returns a clean 400.
- **Courses:**
  - Creating a course in the modal shows it and it appears in `/v1/courses`.
  - The UI course count matches the API.
  - The syllabus drawer lists topics and has an add-topic box.
- **Library:**
  - Upload reaches `ready` (when F5 doesn't hit).
  - The inspector shows extracted text.
  - Delete removes the document from the API.
  - The UI "Ready" count matches the API.
- **Progress:**
  - The session counts (all, completed, in progress) match the API.
  - The four tabs each show their own content: practice priorities, memory & notes, skills evidence, overview & history.
- **Settings:**
  - All seven tabs show distinct content, and none shows the API key.
  - Pausing memory sets `personalization_enabled=false`, survives a reload, and resuming restores it.
- **Connections:** generating an MCP access token creates a connection server-side and shows the token.
- **Teacher:**
  - Creating a class course gives `course_kind=class`.
  - Enrolling a learner by username works from the UI.
  - When the learner presses "Share Snapshot", the teacher's roster shows them. "Stop Sharing" works.
- **Faked UI scan:**
  - No mock, placeholder or hard-coded display data in `frontend/src`.
  - The "Connected"/"Backend online" badges are driven by `/v1/health`.
  - Engagement points are computed in the browser from real completed sessions (10 per session + 5 per turn). They are not server-verified and do not represent mastery, which the README already says.

## All results

| # | Area | Check | Verdict | Evidence |
|---|---|---|---|---|
| 1 | auth | bad password shows error | **WORKS** | error text shown |
| 2 | auth | good login + reload keeps session | **WORKS** | nav visible after reload |
| 3 | auth | sign out | **WORKS** | menu=["Bharat@Bharat","Bharat","@Bharat","Account & privacy","Account & privacy","Sig login form after sign out: true |
| 4 | auth | teacher invite-code field in sign-up UI | **BROKEN** | absent: teachers cannot register from the UI (open fix 16) |
| 5 | auth | register throwaway learner shows recovery key | **WORKS** | recovery key screen shown (checkbox: Remember Learner ID) |
| 6 | auth | duplicate username returns clean error | **WORKS** | 2nd register of qa_learner1 -> HTTP 400 in backend log, no 500 (fix 10) |
| 7 | courses | create course via modal | **WORKS** | card shown=true, in /v1/courses=true, calls=POST /v1/courses,GET /v1/courses,POST /v1/courses/e910c8d2-0499-4759-8895-53e44c1d7049/concepts,GET /v1/study-courses/e910c8d2-0499-4759-8895-53e44c1d7049,GET /v1/courses/e910c8d2-0499-4759-8895-53e44c1d704… |
| 8 | courses | course count matches API | **WORKS** | UI=10 API=10 |
| 9 | courses | syllabus drawer: add custom topic (UI present) | **WORKS** | screenshot: QA course drawer lists 'Getting started' topic with an add-topic box (placeholder 'Enter a new concept or chapter topic') and Add Topic button; earlier BROKEN was a wrong placeholder in my script |
| 10 | library | upload markdown and reach ready | **DEGRADED** | listed=true, api status=failed_retryable detail={"status":"failed_retryable","error":"UNIQUE constraint failed: documents.owner_user_id, documents.course_id, documents.sha256, documents.version"}, upload call=true |
| 11 | library | counts match API | **WORKS** | UI Ready=3 API ready=3 |
| 12 | library | inspect shows extracted text | **DEGRADED** | skipped: upload status=failed_retryable |
| 13 | library | delete document | **WORKS** | removed from API=true; new buttons after click=["Ready (3)"]; calls=DELETE /v1/documents/6f6a91f0-72b9-4285-88d2-0b976ac5afbe,GET /v1/documents,DELETE /v1/documents/eb62e3cf-8064-4e35-8705-c752543b5d58 |
| 14 | library | upload intermittently ends failed_retryable | **DEGRADED** | 2 of 4 UI uploads of a small .md (identical content, new filename each run) ended failed_retryable with error starting UNIQUE constraint failed: document...; NOT reproducible via API (identical content, same title, auto_route on/off all reach ready);… |
| 15 | progress | session counts match API | **WORKS** | UI all=18 done=5 inprog=13; API sessions=18 |
| 16 | progress | tab: Practice Priorities | **WORKS** | GAP ANALYSIS & PRIORITIZATION Practice Priorities Focus your practice where conceptual misunderstandings or missing evidence need attention. CURRICULUM SUBJECT All subjects AI Judgment Biochemistry Bi |
| 17 | progress | tab: Memory & Notes | **WORKS** | YOUR LEARNING RECORD Memory & notes Readable summaries, practice priorities, and your own Markdown notes. Verified progress stays tied to evaluated attempts. Subject AI Judgment Biochemistry Biochemis |
| 18 | progress | tab: Skills Evidence | **WORKS** | SKILLS EVIDENCE Skills Evidence Help learners inspect the available evidence associated with their learning and understanding. 59 TRACKED SKILLS 0 VERIFIED MASTERY 0 REVIEWS DUE Showing 59 of 59 skill |
| 19 | progress | tab: Overview & History | **WORKS** | ACTIVITY TIMELINE Learning Activity Review your previous learning sessions and continue where you left off. Refresh 18 TOTAL SESSIONS 5 COMPLETED 13 IN PROGRESS 80 PRACTICE PTS 4 STUDY DAYS All (18) C |
| 20 | settings | tab renders: Personalization | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health ADAPTIVE LEARNING ENGINE Study & Pedagogical Preferences  |
| 21 | settings | tab renders: Profile | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health LEARNER IDENTITY Account Profile Identity metadata used f |
| 22 | settings | tab renders: Security & Sessions | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health ACCESS CONTROL Security & Password Update account passwor |
| 23 | settings | tab renders: Accessibility & Display | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health USER EXPERIENCE Display & Accessibility Tailor motion ani |
| 24 | settings | tab renders: Sharing & Data | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health DATA OWNERSHIP Sharing & Data Export Control what evidenc |
| 25 | settings | tab renders: MCP Connections | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health Education tools through MCP Describe what you want to lea |
| 26 | settings | tab renders: System Health | **WORKS** | Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health INFRASTRUCTURE Backend Service Status Verifies real-time  |
| 27 | settings | pause/resume memory persists | **WORKS** | before=true paused=false (UI shows Enable after reload=true) resumed=true |
| 28 | settings | system health reflects real backend | **WORKS** | UI: Personalization Profile Security & Sessions Accessibility & Display Sharing & Data MCP Connections System Health INFRASTRUCTURE Backend Service Status Verifies real-time readiness of multimodal AI pipelines, OCR engines, and speech models. Socrat… |
| 29 | connections | generate MCP token | **WORKS** | connections 1->2, token shown=true |
| 30 | teacher | create class course via modal | **WORKS** | in /v1/courses=true kind=class; modal inputs=2; modal={"heads":["Educator Course Management","Create a New Class Cohort"],"btn":["Create Class Course"],"inp":["e.g. Data Structures & Algorithms · CS-201","e.g. Computer Science"]} |
| 31 | teacher | enroll learner Bharat (UI) | **WORKS** | enroll UI present=true; learner in API roster=true; inv={"heads":["QA Class mvsf62ne","Learner-Authorized Diagnostic Covera","Quick Student Enrollment","Curriculum Pipeline"],"btn":["Close notification","Edit course details","Create another course","… |
| 32 | teacher | learner shares snapshot; teacher sees learner | **WORKS** | share HTTP 200 {"course_id":"3a2bdc15-b1b9-4859-b2be-5d9b11326a06","shared_with_teacher":true,"updated_at":"2026-10-28T18:00:43.622429+00:00"}; teacher roster HTTP 200 [{"user_id":"fa4733f3-de56-4fdf-be7c-3299fb944158","username":"Bharat","status":"a… |
| 33 | teacher | learner stops sharing | **WORKS** | HTTP 200 |
| 34 | teacher | class course page renders its sections | **WORKS** | headings seen: 'QA Class <id>', 'Learner-Authorized Diagnostic Coverage', 'Quick Student Enrollment' (page is sectioned, not tabbed; my earlier BROKEN was a wrong tab assumption) |
| 35 | static | hard-coded/mock UI data scan | **WORKS** | grep for mock/fake/dummy/lorem/sampleData/hardcoded in frontend/src: only Math.random for idempotency keys; static arrays are just tab definitions (ProgressScreen.tsx:28, SettingsSidebar.tsx:9) |
| 36 | static | engagement points/badges (HistoryScreen, rewards.ts) | **WORKS** | computed client-side from real completed-session records (10/session + 5/turn); not server-verified and not mastery, as README states |
| 37 | static | Connected badge / Backend online | **WORKS** | OvaelApp.tsx:399 and AuthScreen.tsx:649 are driven by connection state from /v1/health, not static text |
| 38 | learn | silent fallback on model failure | **DEGRADED** | Golgi practice (default models): Gemini generated a question (200) but the validation call got 503 -> ValueError swallowed in teaching.py (except ... pass) -> generic ungraded 'core rule of X' question shown, nothing logged or shown to learner |
| 39 | learn | truncated/invalid model JSON handling | **BROKEN** | with gemini-2.5-flash (thinking model) + max_tokens 650-850 in semantic.py, JSON was cut off -> JSONDecodeError escaped generate_assessment -> UI start-session got HTTP 400 with raw text 'Unterminated string starting at: line 2 column 11 (char 12)' i… |
| 40 | learn | explain a concept (Biology/Golgi) with Gemini | **DEGRADED** | model fallback: HTTP 200 in 1s, gemini calls +0, action=explain, validation=explanation; text="AI explanation is unavailable for Golgi Apparatus. Here is an excerpt from the available course material. It has not been independently verified as a " |
| 41 | learn | explain on a course with no question bank (Math/Algebra) | **DEGRADED** | refusal, no explanation given: HTTP 200 in 0s, gemini calls +0, action=explain, validation=explanation; text="The selected material does not provide sufficient relevant evidence for this question. Select the relevant chapter or provide the missing pa… |
| 42 | learn | practice question generated (Biology/Golgi) | **WORKS** | HTTP 200 in 26s, gemini calls +2, action=diagnose, validation=generated_validated; text="A cell is engineered with a mutation that selectively inhibits the post-translational modification functions of its Golgi apparatus, while leaving the" |
| 43 | learn | handwriting/photo OCR extraction | **NOT_CONFIGURED** | HTTP 503 {"detail":"Image reading is unavailable. Configure a vision service or install Tesseract, then retry."} |
| 44 | learn | chat question 'explain the Golgi apparatus' (default config, agents off) | **DEGRADED** | HTTP 200 in 1s, Gemini +0 calls: returns 'AI explanation is unavailable ... excerpt' from cell-biology-notes.md although Gemini works (practice generation succeeded). Default OVAEL_AGENT_EXECUTION_ENABLED=false gates the model-backed teaching path (a… |
| 45 | learn | practice generation is intermittent (Gemini output rejected) | **DEGRADED** | Golgi practice: run1 generated_validated in 26s (+2 calls); run2 fell back to generic 'core rule of X' template. Trace: _validate_item ValueError 'MCQ answer key must be an option index' (Gemini returns answer key not as an index) for Golgi and DSA s… |
| 46 | learn-agents-on | chat explanation with agents on | **WORKS** | HTTP 200 in 34s, gemini +2, status=explanation; text="In a cell, the **Golgi apparatus** has the primary role of modifying and packaging proteins [doc:aa8a151c-eb14-4e47-8b88-0486012ccace:p:1]." |
| 47 | learn-agents-on | practice question | **DEGRADED** | status=generated_unvalidated; q="In your own words, explain the core rule of Golgi Apparatus and give one example where it applies." |
| 48 | learn-agents-on | practice then submit a free-text answer | **DEGRADED** | HTTP 200 in 11s, gemini +1; eval={"evaluation":{"score":null,"correct":null,"confidence":0,"status":"needs_review","feedback":"Answer received. Evaluation needs verification; mastery was not changed by this answer.","criterion_results":{},"modalities… |
| 49 | learn-grading | graded answer updates progress end to end | **DEGRADED** | NOT demonstrated: Rough ER practice returned 'No permitted assessment content is available' and Golgi returned the ungraded template, so submitted answers were status needs_review (score null). With a model configured, bank anchors are excluded from … |
| 50 | models | default primary gemini-3.5-flash-lite | **DEGRADED** | HTTP 200 but 22.4s and 57.2s for a one-word reply on this key; learner start-session took 20-36s |
| 51 | models | default fallback gemini-3.1-flash-lite | **BROKEN** | HTTP 503 'high demand' on 2/2 direct calls; fallback never rescued a failed call |
| 52 | models | other flash-lite variants | **DEGRADED** | gemini-3.1-flash-lite-preview 503, gemini-3.1-flash-lite 503 (twice), gemini-2.5-flash-lite 404 retired, gemini-flash-lite-latest 200 but ~28s; only gemini-3.5-flash-lite usable (22-57s per call) |

## Not covered

- Audio answers and voice calls (no speech-to-text configured).
- Code answers (no sandbox configured).
- The full MCP external session flow; only token creation was tested in the UI.
- Curriculum-graph proposal and approval.
- Password change and account recovery through the UI.
- Mobile layout.
- The production stack: PostgreSQL, the durable worker, HTTPS cookies.
- `local_first` memory mode, the product default. The demo runs `server` mode, so the unfinished signed-state work (commit 04) was not exercised.

## Test limitations and incidents

- **My test script deleted the demo's seed documents.** A bug in my library-delete check (a "confirm" click that matched another document's Delete button) deleted `cell-biology-notes.md` and `binary-search-notes.md`. I backed up and re-seeded the local demo database, then reran all Learn checks on clean data. Only the clean-data results are reported.
- **Some early BROKEN verdicts were my scripts' fault.** Wrong selectors, and assertions that didn't wait for the UI. I diagnosed each one and corrected it before recording a verdict.
- **The Gemini request count is approximate.** The backend log restarted with each configuration change.
- **This is a single run on one key and one machine.** Model latency and availability (F4) depend on the provider and will vary.

## Recommended next steps (priority order)

1. Catch model-output parse errors and fall back (F3).
2. Normalise Gemini MCQ answer keys, log swallowed generation errors, and tell the learner when a question is ungraded (F2, F8).
3. Decide the default for `OVAEL_AGENT_EXECUTION_ENABLED`, and set it in the demo launcher (F1).
4. Change the default Gemini models to generally available ones and add progress feedback for slow calls (F4).
5. Investigate the intermittent upload `UNIQUE constraint` failure (F5).
6. Ship the teacher invite-code field (F6, item 16).
7. Document the OCR extra in the demo setup (F7).
