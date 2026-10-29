# Memory and execution contracts

OVAEL-X 5.1 separates current-chat context, assessed learner evidence and optional persistent notes. This guide describes their ownership, consent and execution contracts. See the [architecture](../harness/ARCHITECTURE_REFERENCE.md) for their runtime relationships.

## Authority and storage

PostgreSQL is authoritative in production for accounts, ownership, consent, evaluated learning records, questions, jobs and spending. SQLite remains the development backend. Markdown is a readable projection or a learner-authored note; it cannot grant access, change a grade or certify mastery. Graph expansion is off by default and is not required by the memory path.

`memory_scopes` binds one user, subject and optional course to a revocation generation. `memory_documents` points to the current accepted revision. `memory_revisions` holds its immutable object key, hash, evidence references, generation and search text. No metadata claimed inside imported Markdown is trusted.

Physical files are generated UUID `.md` objects under the private configured directory, outside the web root. Each accepted revision has its own file. Only `overview`, `gaps` and `note` documents are currently published; session/handoff kinds are reserved schema vocabulary, not additional shipped UI features.

Notes contain 1–48,000 UTF-8 bytes without NUL; titles contain 1–120 printable characters. Imports become editable note drafts. Saves require the expected revision. A stale save returns 409 and the browser retains the unsaved draft. Export uses authenticated, non-cacheable responses. Search filters ownership and scope before full-text matching (PostgreSQL) or escaped literal matching (SQLite).

## Publication and consent

Evidence commits and refresh enqueueing share one database transaction. The worker creates deterministic summaries from at most 100 retained events, displays at most 40 references and omits raw answers. Incorrect observations are practice priorities with provisional causes, not diagnoses. Course summaries use only explicitly attributable course evidence; unattributed legacy evidence is omitted.

A publisher writes and fsyncs a new private object, then checks authorization, consent, generation, expected revision, source existence and job lease before committing its manifest. Database coordination excludes concurrent privacy changes. A crash before acceptance can leave an orphan, not a half-published document. Periodic maintenance is still an operator responsibility; the worker collects old unreferenced objects on shutdown/drain.

Pausing personalization denies reads/publication, advances the scope generation and cancels active narrative/agent work and inference roots. Resuming requires new authorization; a task from before the pause cannot revive. Saved notes remain until the learner chooses erasure. Erasure tombstones documents, clears searchable text, cancels work and queues physical file removal. Pending purge work cannot be cancelled through the learner API. The worker must remain operational to complete physical erasure.

Versioned backups are separate retained copies. Retention and restore-time deletion replay require the operating procedure; immediate erasure from immutable backups is not claimed.

## Bounded specialists

The existing XHarness owns a closed role dispatcher. There is no general model-controlled shell, file browser, SQL interface or arbitrary task spawning. Trusted application/parser code retains the credentials it needs; this is not a claim that the whole Python process has no database access.

| Role | Allowed capability names | Result |
| --- | --- | --- |
| Teaching | Scoped material reads; session reads when bound; consented note/memory/progress reads where permitted | Cited explanation proposal |
| Assessment draft | Scoped material list, outline, search and read | Ungraded proposal; no automatic bank publication |
| Material | Scoped material list, outline, search and read | Source-based proposal; extraction uses the separate parser pipeline |
| Reviewer | Scoped material reads and bound-session reads | Typed accept/reject findings |

Teaching uses bounded authorized excerpts and current-session context; optional persistent notes and summaries follow their consent and scope contracts. Learner notes are not promoted into policy. Source text, objectives, memory and other agent messages are data. The dispatcher, schemas and access checks determine capabilities independently of model text.

Root tasks bind identity, scope, objective, source IDs, curriculum/source fingerprint and memory generation. Deadlines and call/token/currency bounds are joined through their durable root. A scheduler can authorize one reviewer child at depth one; children cannot expand identity, course, root or source IDs. Parent and reviewer share the root budget. Final acceptance revalidates scope, cancellation and source/curriculum versions under database locks. AI review is a check, not a guarantee of factual correctness.

The draft requires strict JSON containing nonempty `markdown` and supplied `citations`. Unknown fields and fabricated source IDs fail. Review requires a boolean `supported` and an issues list; any issue prevents acceptance. Runtime failures return a clear unavailable/review result without changing learner evidence. Specialist proposals never directly commit grades or mastery.

## Work and spending

Durable jobs use idempotency keys, expiring leases, unique fencing tokens and at most two execution attempts. At most two background leases can be active globally; one worker processes one item at a time. Reusing an idempotency key with different work fails. Lease-expired, cancelled or superseded workers cannot publish a successful result.

Each model HTTP request needs a new durable reservation. Roots allow at most three calls, including grading, generation, independent review and retries. Account/global daily reservations are transactional. Unknown outcomes remain conservatively reserved. Observed usage does not automatically refund quota. Pricing configuration must cover the actual provider's charging behavior before live use.

Live turns default to 45 seconds, background jobs to 120 seconds. Managed text HTTP requests have a total deadline, response byte cap and no redirects. Background document parsing uses a trusted child process with process-tree cancellation and Linux resource limits; media parsing permits only file/pipe protocols. These controls do not make arbitrary uploaded code safe to execute. Production local code execution is disabled.

Production configuration disables live model spending by default. Configure provider access and conservative spending limits before enabling it. Every fallback attempt reserves a fresh semantic and durable slot. Tutor calls within a root prefer a fallback that has already succeeded, while review and the three-call ceiling remain in force. Remote vision, STT and TTS are blocked in production until modality-specific budgeting is supported; local OCR uses its configured runtime.
