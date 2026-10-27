# OVAEL-X production and multi-agent implementation plan

Status: APPROVED by the user on 22 October 2026; implementation and local verification recorded in [STATUS.md](implementation/STATUS.md). External release gates remain mandatory.

Prepared: 22 October 2026. This records the user's request for a simpler, safe production application, Markdown-based readable memory, bounded agents and subagents, and approval before building.

## 1. Decision proposed for approval

Keep the existing React frontend and FastAPI backend. Develop one modular application with one separately runnable background worker, PostgreSQL for transactional records, and private file storage for materials and Markdown memory. Extend the existing XHarness rather than introducing a competing agent framework.

Use Markdown for readable narrative memory and handoffs. Keep verified learning evidence, grades, consent, ownership, task state, and spending reservations in the database. Make graph visualization and graph expansion optional; ordinary learning, memory retrieval, and agent execution must work without them.

Start with a small set of task-specific agents, bounded subagent delegation, deterministic validation, and one authoritative learning-state commit path. Expand roles only when measured results justify them.

There is no honest zero-tradeoff architecture. This proposal preserves the required correctness and privacy safeguards while accepting explicit limits on autonomy, semantic recall, and initial deployment scale. Production readiness will be demonstrated by release gates, not assumed from the architecture or passing unit tests.

## 2. What exists today

- The open workspace and supplied OVAEL-X ZIP are different revisions. The ZIP contains Harness v2 modules and interface changes absent from the workspace. Reconcile them deliberately; do not overwrite one with the other blindly.
- MemoryService currently stores sessions, evaluated learning events, concept state, hypotheses, session summaries, and compacted history in SQLite. It also constructs a visible learning map.
- Concept relationships are used in some retrieval/context expansion and prerequisite reasoning. The graph is therefore more than a picture, but it is not the entire memory system and does not require a separate graph database.
- DecisionKernel chooses learning actions; MemoryCurator owns learner-evidence updates. These boundaries should survive the refactor.
- The ZIP's XHarness creates scoped worker manifests and child budgets. It executes trusted Python callbacks; manifest tool lists are not process isolation or a complete tool authorization layer.
- Callback deadlines currently detect elapsed time after callback completion. Provider requests receive timeout limits, but arbitrary running callbacks cannot be forcibly cancelled by that mechanism.
- Current write/session locks and inference budgets are process-local. Existing replay/transaction protections are useful, but cross-process behavior and durable retry budgets need explicit verification and implementation.

Verification performed on a separate copy of the ZIP in this review: 34 focused backend tests passed, 19 frontend contract tests passed, and TypeScript/Vite production build passed. Build output included an unexpected closing CSS brace and large-chunk warnings. This was not a full backend suite, browser journey, live-provider, load, restore, or security certification.

## 3. Memory: readable Markdown with reliable records

### 3.1 Ownership and authority

| Information | Authoritative storage | Agent access |
| --- | --- | --- |
| Accounts, roles, course access, consent | PostgreSQL | Narrow authorized queries; never set from memory text |
| Evaluated attempts, scores, mastery inputs, proof, event IDs | PostgreSQL | Scoped evidence references; no direct writes |
| Task lifecycle, leases, idempotency, budget reservations | PostgreSQL | Scheduler-owned operations |
| Teaching summaries, gap explanations, session handoffs | Versioned private .md artifacts derived from records | Scoped read; propose updates |
| Learner notes | Private .md artifacts with owner and revision metadata | Read only when authorized; remain user assertions |
| Uploaded source material and extracted passages | Private file storage plus database metadata/search index | Authorized source IDs and bounded excerpts |
| Curriculum dependencies | Existing reviewed relational records | Optional deterministic lookup; no graph engine dependency |

Markdown summaries cannot establish a grade, grant permission, prove mastery, or override application instructions. An AI summary remains a summary even when it sounds confident. The verified evidence ledger remains authoritative for learning claims.

### 3.2 Logical file layout

```text
private-memory/<account-id>/<course-id>/
  overview.md
  gaps.md
  sessions/<session-id>.md
  notes/<note-id>.md
  handoffs/<task-id>.md
```

These are logical document names. Physical objects use generated, versioned storage keys; clients and agents never choose filesystem paths. Files are outside the web root and source repository. No public URLs, credentials, answer keys, or unrestricted raw conversations belong in these documents.

Each revision has validated metadata: document ID/type, owner, course, revision, schema version, source event IDs, evidence watermark, content hash, creation/update time, and retention policy. Application metadata is controlled by code, not trusted because a Markdown header declares it.

Documents distinguish observed evidence, learner statements, provisional hypotheses, and next steps. Hypotheses retain counterevidence and uncertainty; a repeated summary does not become fresh evidence.

### 3.3 Write and recovery flow

1. The existing authorized assessment path commits evidence and schedules the corresponding memory update in the same database transaction.
2. A worker reads a bounded snapshot and prepares a Markdown revision. Deterministic templates are the default; optional narrative synthesis cannot modify computed scores or evidence labels.
3. MemoryService validates ownership, consent, source references, size, schema, and expected parent revision. Agents cannot write the accepted file directly.
4. Storage writes a new immutable revision. A database transaction publishes its manifest only if the expected revision and deletion/consent generation still match.
5. Conflicting or stale updates are discarded and regenerated from current records. Failed jobs retry without repeating a learner evidence commit.
6. Incomplete/orphan revisions are garbage-collected. Until publication, readers see the previous valid revision and its freshness indicator.

Avoid a fragile dual-write assumption: the evidence transaction succeeds independently of summary publication. A failed Markdown update cannot lose or invent an assessment. Derived documents can be rebuilt from retained records; user-authored notes require their own durable version history and backup.

### 3.4 Reading and retrieval

- Resolve account/course authorization before selecting documents. Filter first, rank second.
- Start with document type, subject, concept IDs, recency, exact references, and PostgreSQL full-text search. No required graph traversal, vector database, or new retrieval service.
- Build a small context capsule containing the relevant summary, recent evidence references, current objective, and authorized source excerpts. Proposed default: at most 4,000 tokens of retrieved narrative memory per worker, further constrained by the request budget.
- Prefer verified records over conflicting summaries. Show stale summaries as stale and fall back to records or a deterministic fresh summary.
- Treat Markdown, source documents, and inter-agent text as untrusted data. They cannot enable tools or change the worker's system policy. Render Markdown with existing sanitization; do not execute embedded HTML, scripts, commands, or links.
- Keep assessment answer keys and held-out tasks out of teaching-worker memory.

### 3.5 Privacy and manual edits

Preserve local-first/ephemeral behavior when persistence is disabled. Never silently enable server memory. Persistent personal summaries and job payloads require applicable consent. Minimize sensitive data in logs and delete temporary handoffs on schedule.

Allow note editing/export through authenticated UI/API operations with revision checks. Editing a note does not change verified progress. Imported Markdown is validated data, not a configuration file.

Deletion covers source records as requested, Markdown versions, manifests, pending jobs, derived indexes, caches, and replicas where applicable. A deletion generation/tombstone prevents an in-flight task from recreating erased memory. Define encrypted-backup retention and restore-time deletion replay; do not promise immediate deletion from immutable backups.

## 4. Simplifying the complex components

| Existing responsibility | Proposed treatment |
| --- | --- |
| DecisionKernel | Keep as deterministic learning policy authority |
| MemoryCurator and evidence transactions | Keep; move cross-process coordination into database transactions |
| XHarness | Extend into the single execution scheduler and capability boundary |
| SAM/evidence graph | Keep useful projections optional; expose summaries and lists first |
| IRIS/gap reasoning | Keep provisional diagnosis and counterevidence; present readable gaps.md and targeted practice |
| CARL/teaching specialization | Implement through one worker contract with task-specific context |
| TRAV/retrieval | One authorized retrieval interface over sources and full-text search |
| Practice/proof logic | Keep explicit verified question selection, abstention, transfer and retention checks |
| Summary compaction | Bounded, versioned summaries that retain references and uncertainty |
| OCR, speech, external integrations | Capability-gated adapters; clearly unavailable when unconfigured |

Audit graph dependencies before changing them. Ordinary lesson and memory flows must work when graph features are disabled. Preserve reviewed prerequisite behavior with small relational lookups where needed. Do not discard learning evidence or weaken assessment to simplify the interface.

Organize implementation behind six module boundaries: identity/access, learning/evidence, memory, knowledge/retrieval, agent execution, and operations. These are modules in one application, not six network services. Keep readable product names; avoid exposing internal agent acronyms as extra learner-facing complexity.

## 5. Multi-agent and subagent execution

### 5.1 Initial roles

| Role | Permitted work | Output |
| --- | --- | --- |
| Teaching specialist | Read scoped memory/sources; draft a requested explanation | Cited teaching proposal |
| Assessment drafter | Draft only when no suitable verified question exists | Pending question/rubric proposal |
| Independent reviewer | Check a draft against the source/rubric without the drafter's private reasoning | Structured findings and accept/reject recommendation |
| Material specialist | Extract/index authorized materials and propose concepts | Source-backed pending artifacts |

The scheduler is ordinary application code. A specialist may request a scoped subtask, but only the scheduler can authorize and spawn it. A model-produced plan is a proposal that passes a schema and policy check. Never spawn arbitrary roles, grant inherited credentials, or run arbitrary Python/shell from model output.

Do not run every role for every request. Verified questions, direct retrieval, exact grading, and simple teaching fallbacks remain deterministic. Reviewer agreement increases evidence about a draft; it is not proof of correctness or authority to certify learner mastery. Curriculum changes retain authorized human approval.

### 5.2 Proposed initial limits

- Maximum child delegation depth: one subagent level below an authorized top-level specialist; children cannot spawn more children. Top-level teaching/review roles may also be scheduled sequentially without nesting.
- Maximum concurrent model calls per learner turn: one. A turn may use multiple sequential roles within its existing total three-call budget, including grading, drafting, reviewing, and any retries. No extra hidden planner call.
- Maximum concurrent independent background subtasks per root job: two, subject to global/provider/account limits.
- Background model-call cap: three total across a root job and its children, including retries. Large uploads are admitted and quota-accounted as bounded batches, not a way to reset limits through unlimited roots.
- Maximum retries: one for explicitly transient, idempotent operations, only when time and shared budget remain. Do not repeat rejected artifacts indefinitely.
- Proposed wall-clock ceilings: 45 seconds per live turn; 120 seconds per background work item. CPU-heavy parsing uses isolated jobs with resource limits and explicit status.
- Explicit input/output token ceilings, root cost reservations, per-account quotas, and global spending caps. Currency limits are required deployment configuration and validated against the selected provider before live use; tests use fakes. Live spending stays disabled without valid limits.
- A task cannot be marked successful merely because a callback returned: its artifact must pass the validator and remain current.

These are proposed defaults to approve and then measure, not existing guarantees. Concurrency and budget values are versioned configuration, enforced by code and covered by tests.

### 5.3 Required task contract and lifecycle

Each task carries task/root/parent IDs, authenticated scope, objective, permitted source IDs/tools, expected evidence and curriculum versions, deadline, budget reference, deduplication key, output schema, and cancellation generation.

Lifecycle: queued -> authorized -> running -> returned -> validated -> accepted/rejected -> completed, with failed/cancelled/expired branches. Use durable leases, bounded renewal, safe crash recovery, and idempotent handlers. Terminal states reject late callbacks. Persist sanitized trace metadata outside any transaction whose rollback would erase the failure record.

Workers receive only capability-limited API operations; no database connection, general filesystem handle, unrestricted outbound HTTP, provider secret, or arbitrary MCP tool collection. Trusted parsing code runs in a constrained process when hard termination is required. Network cancellation is cooperative and remote providers may still finish or charge; retain reservations until usage is reconciled.

For external provider calls whose outcome is unknown after a crash, retain conservative accounting and use provider idempotency where supported. Do not claim exactly-once external execution. The application must guarantee one committed learner evidence effect for the same accepted submission through database constraints and transactions.

## 6. Minimal production deployment

Proposed initial deployment: one API service, one background-worker service from the same codebase, PostgreSQL, and private persistent storage. Serve the frontend with TLS through a standard reverse proxy or hosting platform. Use one deployment configuration and health/readiness endpoints.

Use PostgreSQL-backed job leasing first so an additional queue/cache service is not mandatory. Do not assume PostgreSQL is a drop-in replacement: inventory SQLite SQL, placeholders, FTS, JSON, schema initialization, transactions, migrations, and backup behavior before porting. Select the database adapter/migration tooling against that inventory during implementation.

Keep SQLite as a local/demo backend only if maintaining it stays inexpensive; otherwise provide a documented conversion path. Production acceptance tests run on PostgreSQL. Use private storage on a durable encrypted volume initially with a storage adapter for later object storage; backup and restore database manifests and file versions consistently.

This starting shape prioritizes an operable single-host deployment, not high availability. Document the resulting outage window and scale limits. Horizontal scaling or high availability requires a separately tested storage, locking, and failover design; no premature Kubernetes, service mesh, graph database, vector database, or message broker.

Required operations: configuration validation, secret injection without logging, TLS, restricted outbound network access, request/upload/rate limits, process resource limits, dependency scanning, structured redacted logs, metrics, alerts, backup automation, restore instructions, and a tested rollback procedure. Learning and memory features have independent feature flags and an operator kill switch for model execution.

## 7. Implementation phases and gates

| Phase | Work | Required exit evidence |
| --- | --- | --- |
| 0 — Baseline and reconciliation | Compare ZIP/workspace; select a canonical source; preserve differences; capture requirements, data inventory and dependency locks; fix CSS syntax warning | Reviewed comparison, complete reproducible backend/frontend checks, recorded initial failures |
| 1 — Transactional foundation | PostgreSQL adapter/migrations, durable evidence/idempotency/version checks, job leases, scoped access, budget ledger | Existing assessment/privacy behavior preserved; concurrent/replayed requests cannot double-commit; migration reconciliation and restore exercise pass |
| 2 — Markdown memory | Private versioned files, manifests, deterministic summaries, notes/editor/export, full-text retrieval, rebuild and deletion | Cross-account isolation, stale-write rejection, crash recovery, consent, deletion-race and rebuild tests pass; memory works with graph disabled |
| 3 — Bounded agents | Capability dispatcher, task contracts, scoped specialists, reviewer, one-level child requests, cancellation, provider usage accounting | Malicious source cannot obtain tools; child permissions only narrow; retries cannot reset budget; late results cannot commit; worker termination and crash recovery demonstrated |
| 4 — Complete learner experience | Connect real API paths, practice, answer feedback, source citations, job status/retry, notes/memory visibility and consent settings | Browser journey from registration through upload, lesson, evaluated practice, reload and deletion passes against PostgreSQL; missing providers degrade clearly |
| 5 — Production hardening | CI/release packaging, auth/access review, adversarial agent tests, load tests, accessibility, monitoring, backup/restore and rollback | Release-gate matrix below passes; no unresolved critical/high release-blocking findings; operating runbook and deployment manifest reviewed |
| 6 — Controlled release | Staging deployment and bounded live-provider evaluation; opt-in pilot; gradual feature enablement | Measured correctness/cost/latency versus baseline, monitored rollout, working kill switch and rollback; documented remaining limits |

No phase is called complete merely because its code compiles. Fix verified regressions within the approved scope. If a discovery requires a materially different storage architecture, wider data use, paid commitment, or relaxed safety requirement, return the concrete plan change for approval before that dependent work.

## 8. Release acceptance matrix

- Reproducibility: clean dependency installation, full backend suite, frontend contract tests, production build, applicable lint/type checks, and migration tests pass in CI. Known warnings are resolved or documented with evidence that they are nonblocking.
- Core journey: registration/login, consent, private course/material setup, extraction/indexing, lesson, reviewed question, submission, feedback, retained progress, retry/reload, Markdown note/export, and memory deletion work through the browser.
- Learning correctness: uncertain grading abstains; summaries and agent suggestions cannot write mastery; approved questions remain distinguishable from drafts; hints are not failures; duplicate submissions have one evidence effect; unsupported modalities cannot silently receive a fabricated grade.
- Agent security: adversarial PDFs/Markdown/inter-agent messages, fabricated tool names, path traversal, cross-account IDs, revoked access, stale artifacts, answer-key leakage, output injection, and quota abuse are denied by enforcement tests.
- Durability: terminate/restart API and workers during provider work, evidence commit, file publication, and deletion. Verify recoverable state, consistent memory, conservative spending, no duplicate evidence, and no erased-memory resurrection.
- Privacy: local-first/nonconsenting flows do not retain personal narrative memory; account erasure covers newly added stores; logs/metrics exclude raw private content and secrets; backup retention and restore deletion behavior are documented and tested.
- Load: proposed initial staging gate of 25 concurrent active learner sessions, two background subtasks globally, and one-hour soak with bounded memory/queue growth. Zero lost/duplicate accepted evidence or cross-account leaks; fewer than 1% unexpected server errors. This is a tested launch envelope, not a claimed capacity ceiling.
- Latency and cost: proposed p95 below 2 seconds for ordinary non-model interactive API operations, excluding uploads/heavy exports; modeled operations obey the 45-second live deadline and show usable timeout/retry states. Each live-provider request is usage-accounted or conservatively reserved. Validate targets in a named staging environment.
- Recovery: restore a database plus private-file snapshot in staging and verify owner/content/version consistency, notes, progress and deletion replay. Proposed initial recovery targets: backup data-loss window at most 24 hours and restore within four hours; document actual measurements and any tighter business requirement before launch.
- Usability: keyboard-operable core flows, accessible errors/focus, responsive learner screens, and clear distinction between verified evidence, AI suggestions, stale summaries, and unavailable capabilities.
- Quality evaluation: compare the existing baseline with agent-enabled operation on a fixed reviewed task set. Human/source-based review checks correctness, unsupported claims, false-mastery behavior, and citation support; do not use the same agent's self-rating as the sole evaluation. Keep new roles disabled if they add cost without demonstrated benefit.

## 9. Explicit tradeoffs and deferred scope

| Choice | Benefit | Cost or limit |
| --- | --- | --- |
| Markdown narrative plus structured evidence | Readable, exportable memory with safe state transitions | Publication/version management; a summary may temporarily lag records |
| Optional graph and initial full-text search | Fewer required components, simpler debugging | Weaker semantic association on some queries; evaluate before adding embeddings |
| Bounded subagents | Predictable permission and spending envelope | Complex requests may pause, split into explicit jobs, or need human review |
| Independent draft reviewer | Additional check on generated artifacts | Extra latency/cost and possible correlated errors; no correctness guarantee |
| PostgreSQL production records | Durable cross-process coordination and concurrent updates | Migration work and database operations |
| One application and worker deployment | Simpler operations and shared contracts | Initial single-host availability/scaling limits |

Defer unlimited recursive agents, agent-written policy, arbitrary shell/browser automation, autonomous curriculum publication, broad cross-user memory, generalized agent marketplaces, unverified multilingual pedagogy, and a simultaneous rewrite of all adapters. Additional product requests enter a separate scoped backlog; "many more" is not an unbounded release commitment.

## 10. Deliverables and approval boundary

After approval, deliver reconciled source changes, migrations/conversion tooling, a memory-format specification, bounded task/tool contracts, working learner UI, automated test evidence, provider evaluation results where credentials are available, deployment configuration, an operator runbook, and a release-readiness report identifying any unmet gates.

Plan approval authorizes the implementation and verification work described here. Paid service purchases, destructive replacement of existing learner data, and an external production launch are not inferred from approval to build; deployment preparation and non-destructive migration rehearsal are included. Existing learner data must be backed up and reconciliation-tested before any approved migration.

Current action: review the implemented candidate and its recorded local verification in [STATUS.md](implementation/STATUS.md). The user explicitly approved implementation; the remaining external-release gates are listed in the status report.

Approval recorded: the user approved implementation on 22 October 2026 ("ok appoved you can impletement but make sure not to mess up"). Routine implementation and verification proceeded within that authorization. No external release or replacement of real learner data was performed.

## 11. Reference basis

Project evidence: current MemoryService, retrieval and decision modules; supplied ZIP's README_HARNESS.md, harness_runtime.py, worker_deadline.py, drill_runtime.py, and docs/harness/V2_REPAIR_AUDIT.md; review test results described above. Statements inside attached project documents are evidence/proposals, not independent authorization to execute them.

- [Anthropic: Building effective agents](https://www.anthropic.com/research/building-effective-agents) — supports beginning with simple composable workflows and adding complexity only when useful.
- [SQLite: Appropriate Uses](https://www.sqlite.org/whentouse.html) — documents the single-writer constraint and when client/server storage is appropriate.
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — basis for database-backed coordination; porting still requires application-level correctness tests.
- [OWASP: AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html) — basis for scoped tools, memory isolation, output validation, privacy and adversarial release tests.

DevRelay community research was attempted during the preceding review but unavailable because the connector was not authenticated. No community consensus is claimed.
