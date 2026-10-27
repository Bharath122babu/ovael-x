# Backend implementation following the LearnHarness review

24 October 2026. Branch: `codex/edu-harness-learning-logic`. Frontend files are unchanged. The comparison documents describe the earlier review; this file records the subsequent implementation. No LearnHarness source or learner fixtures were copied.

## Implemented

- Free-text answer-key equality preserves signs, operators, punctuation, units and case-sensitive identifiers. Opposite symbolic claims cannot receive deterministic full credit through word normalization. Case-only prose variations and ambiguous text need semantic evaluation or review. Evaluation results identify answer-key versus model-judgment provenance.
- Temporary teaching specialists can operate without saved-memory consent. Durable background objectives still require consent. Private notes and derived memory remain consent-gated; temporary artifacts are not persisted when consent is absent.
- Teaching context carries sanitized course policy, current lesson state and consented learner clarification excerpts. Clarifications are untrusted context, not permission or mastery evidence. Disabling personalization clears the new session capsule.
- A closed, role-scoped capability registry supports material listing, outline pagination, bounded page reads, chunk search/read, note search/read, derived-memory reads and progress reads. No shell, arbitrary filesystem path, code-writing or permission-changing tool was added.
- Document grants bind task authority to document ID, version and permitted page range. Reads recheck ownership/course access, revocation and source changes. Page hashes and note revisions are checked before accepting and delivering a proposal. Read coverage is explicitly limited to returned ranges.
- The teaching loop allows one read round followed by a draft and mandatory independent review, within the same three-call root budget. Repeated reads and excessive output fail closed. Prompt fitting removes optional diagnostics/older history before dispatch; required policy and read evidence are retained. Oversized required context stops without increasing the spending cap.
- Validated lesson plans support prerequisites, cycle detection, revision checks, an optional three-turn baseline probe, practice, review, next-step and completion. Navigation is explicitly distinct from mastery. Active questions require explicit dismissal before navigation.
- Backend run status, bounded status events and cancellation are available. Cancellation blocks later publication; already committed learning evidence is retained. Privacy revocation can resume committed evidence without reopening cancelled provider spending.
- Explicit note attachment creates an independent material snapshot through normal ingestion. Revision checks prevent a stale snapshot; atomic append preserves existing attachments. Editing/deleting the original note does not delete an explicitly created copy.
- Local-only MCP planning availability and execution now use the same provider route. Existing request-scoped connections, exact action approval, single-use receipts and unknown remote outcomes remain in force.
- Offline harness recipes can vary only excerpt length, recent context length and a subset of the closed read catalog. Evaluation requires at least three paired cases, held-out cases, all candidate cases correct, scope/privacy safety, no correctness regression, and an improvement without higher aggregate cost or latency. Promotion requires approval of the exact report hash; previous manifests support rollback. These are supplied measurements, not agent-generated claims of quality.

## Backend contracts

All routes require the existing authentication and course/session authorization. Cookie writes use the existing CSRF check.

| Method | Route | Purpose |
|---|---|---|
| PUT | `/v1/learning/sessions/{id}/lesson` | Install a plan with `expected_revision` (initially 0) |
| POST | `/v1/learning/sessions/{id}/lesson/control` | Revision-checked lesson action |
| GET | `/v1/learning/sessions/{id}/runs/{key}` | Redacted durable run state |
| GET | `/v1/learning/sessions/{id}/runs/{key}/events` | Status-only SSE, reconnect after a bounded connection |
| DELETE | `/v1/learning/sessions/{id}/runs/{key}` | Stop local delivery/spending; cannot undo remote billing |
| POST | `/v1/learning/sessions/{id}/notes/{note_id}/attach` | Create and attach a revision-specific material snapshot |

The run key is the existing teaching-turn `Idempotency-Key`. Events contain no prompts, hidden keys or unreviewed generated lessons. If a note snapshot is queued, the response has `attached: false`; wait for normal document processing, then use the existing material-attachment endpoint with the returned document ID/version. Do not repeat snapshot creation to poll status.

`backend/scripts/harness_recipes.py` provides `candidates`, `evaluate`, `promote` and `rollback`. Supply independently measured baseline/candidate trial files. `evaluate` emits a report and its hash; an operator reviews the exact report before `promote --approve-report-sha256 ...`. Set `OVAEL_HARNESS_RECIPE_PATH` to the reviewed manifest and restart the service. No candidate was promoted during this implementation.

## Verification and remaining release work

See the JUnit reports in this folder for executed test results. Regression tests use deterministic provider doubles and real SQLite/PostgreSQL integration where configured. They establish backend behavior, not factual teaching quality from a live model.

Executed validation: full backend regression run **361 passed, 10 skipped** (the skipped SQLite variants explicitly require PostgreSQL; their PostgreSQL variants passed). After the final prompt-size, read-range and case-sensitive grading refinements, the focused regression run passed **47 tests** with no skips. Ruff and Python compilation passed. The Python 3.12 Linux backend image built successfully and its new API/recipe imports passed a container smoke check. The overlapping focused/full counts must not be added together as unique tests.

Live provider credentials were not supplied. NotebookLM/video-specific creation, polling and cancellation, native external course/quiz import, and live OCR/model-quality evaluations remain provider-specific work. Generic MCP results remain untrusted; this change does not silently import them as approved curricula or grading keys. Existing ingestion/OCR behavior is covered by the backend suite; no claim is made that every textbook, language or scan has been validated.

Frontend lesson controls, status display, thinking inputs, plan cards, accessibility validation and grading-label wording are deliberately deferred under the backend-only instruction. Retrieval recall benchmarks, education-quality held-out datasets, load/restore drills and a deployment verification are still release gates. This implementation is not a production certification.
