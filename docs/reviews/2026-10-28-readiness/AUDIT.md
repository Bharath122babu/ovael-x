# OVAEL-X readiness audit — 28 October 2026

## Decision

Ready for controlled live-provider evaluation on synthetic material. Production
readiness and educational effectiveness are not established. The current product
has working course/session orchestration, with substantially more evidence for
workflow correctness than for live teaching quality.

Scope: read current source and existing verification artifacts; perform one new
real-browser failure probe. This is not an exhaustive security audit, fresh full
backend regression run, production deployment test, or learner outcome study.
No application code was changed by this audit. Existing uncommitted speed changes
were preserved. No paid provider calls or external MCP actions were made.

## Findings, ordered by release importance

### 1. Confirmed: an unrelated request blocks usable learning data

`frontend/src/context/OvaelContext.tsx:144` starts eight requests, then awaits all
settlements before publishing any resulting profile/course/material/memory data.
`frontend/src/api.ts` supplies no default application deadline; refresh-cookie I/O
also has no application deadline. `frontend/src/api/client.ts:27` does not forward
the RequestInit signal to the lower-level API function.

New reproduction: sign a synthetic learner in at `/home`; hold only
`/v1/connections/mcp` in Playwright; allow the real courses, documents and memory
responses to return HTTP 200. The course list continues displaying "Loading
courses…" after a two-second observation. Releasing that unrelated response makes
the course list appear. Thus a stalled integration-list response can delay data
already received successfully. This probe does not measure an actual tunnel outage.

Required work: independent publication/loading states, bounded request lifetimes,
signal propagation, and a stalled-endpoint regression. Mutation timeout/retry
behavior must preserve the original idempotency key and unknown-outcome state.

### 2. Release blocker: live teaching and grading quality remain unverified

`backend/src/adaptive_backend/teaching.py:959` attempts generated explanation and
then explicitly labels a source-excerpt or unavailable fallback. Existing course
browser verification deliberately expected a source excerpt with no model.
Passing workflow tests does not establish factual explanations, useful adaptation,
valid generated MCQs, reliable semantic grading, or reliable source attribution.

The demo launcher disables live services unless `--live-models` is supplied.
Providing credentials without changing the isolated evaluation setup is insufficient.

Required work: real configured-provider tests with known-answer material, manual
review, trace/usage accounting, invalid-response and outage cases, and a bounded
call/cost allowance agreed before the run.

### 3. Confirmed limitation: course structure is not a verified curriculum

`backend/src/adaptive_backend/text_courses.py:50` follows Markdown headings or
6,000-character sections, then allows learner review. This preserves material but
does not verify prerequisites, completeness, factual correctness or pedagogical
sequence. The persisted lesson advances through that reviewed structure.

Required work: test an actual multi-chapter course; evaluate goals/prerequisites
and coverage separately from chapter navigation. A model API alone does not add
semantic curriculum planning to this implementation.

### 4. Validation gap: adaptation and improvement are not measured learning gains

Earlier BKT/IRT arithmetic/replay fixes have regression evidence. Default learner
parameters and thresholds have not been calibrated against held-out learner/item
data. Same-session memory isolation has test coverage; useful live-model recall
and adaptation still need evaluation.

`backend/src/adaptive_backend/harness/subject_library.py:34` proposes candidates
from a closed set of issue templates. Reviewed promotion/rollback is improvement
infrastructure; no measured autonomous improvement in teaching effectiveness has
been established. Do not advertise these estimates as certification or imply that
the product independently learns better teaching policies from real students.

### 5. Integration gap: textbook OCR and external MCP need separate acceptance

Local OCR has format, size, orientation and runtime safeguards, but representative
real scans, equations, tables and supported languages still need a scored corpus.
Some remote modalities are intentionally blocked in production pending usage-budget
support. A text-provider API does not configure Tesseract or an external service.

Generic MCP approvals, execution boundaries and shutdown have test evidence.
NotebookLM/video generation needs a specific server, authentication and actual
provider validation. Generic transport tests do not demonstrate that service.

### 6. Release gap: durability, UX and operations remain partial

Text-course creation retry state survives in-app navigation, but is in memory and
can be lost if the learner proceeds past the browser's reload/leave warning.
Source revision/replanning UI and resource-specific links remain incomplete.
Teacher browser verification is a class-context smoke test, not every teacher action.
The feature ledger, full accessibility/zoom checks and user acceptance remain open.

The two-second sign-in result is one controlled local cold-load sample, not a public
tunnel measurement or an authenticated-course performance benchmark. Large diagram
engines still load when required. The recent Caddy configuration has not been run
against Caddy in this environment. Current local execution is a synthetic demo,
not the production PostgreSQL/worker/TLS deployment. Sustained live-provider load,
deployment monitoring and a deployment-sized restore rehearsal remain acceptance work.

## Positive evidence and its bounds

- Latest frontend pass: 48 automated contract/server tests, lint and build passed.
- Real synthetic-browser learner flow: course creation replay, lost-response
  recovery, chapter conflict reconciliation, reload/resume and responsive navigation.
- Real synthetic-browser teacher flow: selected class retained across five sections.
- Previous backend validation artifacts cover ownership, revocation, session memory,
  evidence identities, learning arithmetic, budgets and source/version boundaries.
  These historical counts were not rerun or added together during this audit.
- Honest unavailability and source-excerpt labels avoid presenting offline output
  as a live AI result. Independent review still cannot certify factual correctness.

## Live API evaluation sequence

1. Identify provider, compatible base URL, model and supported output schema. Put
   the credential in ignored local configuration; never in source, browser code or
   the report. Verify current provider-specific behavior and prices before enabling.
2. Agree a small maximum call/spend allowance; verify the application's reservation
   settings against the selected provider. Use an isolated synthetic database.
3. Start with short text: grounded explanation, missing evidence, misconception,
   simpler explanation, worked example, MCQ/key/grading, chapter progression, and
   reference/correction recall in the same chat versus isolation in another chat.
4. Exercise timeouts, invalid JSON, rate limits, interrupted responses, duplicate
   retries and exhausted budgets. Report failures without counting fallbacks as
   successful live generation.
5. Measure observed latency, reported usage/cost, citations and answer quality.
   Test OCR and actual MCP providers separately when their runtimes/accounts exist.

Credentials enable evaluation; they do not by themselves close the findings above.
