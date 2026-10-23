# Implementation and local verification

22 October 2026. The approved changes are implemented as a **production candidate**. Local tests do not authorize an external release or establish production certification. No real learner migration, public deployment or paid provider evaluation was performed.

**Integration update, 23 October 2026:** the confirmed illustration-explanation spending bypass is now blocked before network I/O in production, with truthful UI capability reporting. The educational harness now has five canonical implementation owners and a persisted-task read-tool registry. Generic outbound MCP now supports on-demand discovery, prompt/manual proposals, exact single-use approval, cancellation, durable admission and outcome reporting; providers are intentionally unconfigured. Additive schema version **10** adds credential-free MCP receipts and connection leases. See [the integration guide](MCP_INTEGRATION.md) for delivered scope and remaining boundaries; the prior audit remains historical evidence.

## Automatic selection update (23 October 2026)

The learner now enters an outcome; the harness selects the configured service/tool and prepares arguments. Manual selection is under Advanced. Only the selected MCP service is contacted. Missing information may produce a clarification, and paid/content-creating actions still require the existing exact-action approval. One/two model calls share a bounded root. Harness² was reviewed as reference data and was not installed or executed.

Verification: **317 backend tests passed, 10 skipped** (327 collected); 45 frontend contracts, lint/build, six browser flows and the Linux candidate build/smoke passed. [Automatic-selection evidence](../reviews/2026-10-23-harness/AUTOMATIC_SELECTION_VERIFICATION.json), [Harness² review](../reviews/2026-10-23-harness/HARNESS2_AND_AUTOMATIC_SELECTION.md). Earlier counts below describe the prior revision.

## Current integration verification (23 October 2026)

- Backend: **301 passed, 10 skipped**, 311 collected, including isolated real PostgreSQL schemas; zero failures/errors.
- New MCP/capability contracts: 23 passed across SQLite/PostgreSQL and actual HTTP MCP transport.
- Frontend: 45 contracts, lint, TypeScript/Vite build passed; existing large-bundle warning remains.
- Browser: four synthetic workflows passed, including approval before execution, inert script markup, material import, cancellation/unknown outcome and a narrow-viewport overflow check. No page errors.
- Linux candidate image built; canonical imports and schema-10 application/registration/capability smoke checks passed.
- [Machine-readable verification](../reviews/2026-10-23-harness/INTEGRATION_VERIFICATION.json) and [MCP setup/limits](MCP_INTEGRATION.md).

The earlier verification table below describes the prior candidate. These new checks do not verify real provider generation or authorize public release.

## Delivered

- Kept the existing React/FastAPI application and learner interface. Reconciled the supplied ZIP's newer Harness v2 backend selectively; preserved the workspace's finite-number/difficulty guards and frontend work. The original source is preserved in baseline commit `3f2c857` and the source ZIP recorded in [reconciliation.json](reconciliation.json). Runtime data/dependencies are not part of that source backup.
- Added production PostgreSQL support, database coordination for learning/session writes, durable idempotency/budget records, additive schema version 10, and a conversion tool that refuses occupied targets and leaves the original SQLite file unchanged. SQLite still works locally.
- Added private versioned Markdown notes, authenticated import/edit/export, scoped full-text search, deterministic evidence-based overview/gaps, freshness indicators, consent controls, deletion fencing and physical-erasure jobs. Graph expansion is optional and off by default. Markdown cannot change grades or permissions.
- Extended XHarness with closed specialist roles and one independent reviewer child. Scope/source permissions only narrow; final acceptance checks revocation, source/curriculum versions and shared root limits. At most three calls share each root, including retries. Proposals never directly update learning evidence.
- Added durable workers, bounded attempts and global lease admission, task status/cancellation, document parsing in a constrained subprocess, total managed-provider HTTP deadlines, conservative token/currency reservations, and model-execution switches.
- Added Docker/Compose packaging with PostgreSQL, API, worker and same-origin Caddy frontend; a non-superuser application database role; private persistent storage; restricted API/worker containers; readiness, aggregate admin metrics, shared mutation rate limits, dependency locks, encrypted backup tooling and an operator runbook.
- Added the learner Memory & Notes screen and truthful queued/material processing updates. Production personalization starts off. Missing providers produce clear unavailability or ungraded review results.

Read [memory and agent contracts](MEMORY_AND_AGENTS.md) for the shipped behavior and [operations](OPERATIONS.md) for configuration, migration, restore and rollback instructions. The [approved plan](../PRODUCTION_MULTI_AGENT_PLAN.md) remains the release acceptance reference.

## Verification evidence

| Check | Local result | Evidence |
| --- | --- | --- |
| Backend suite | 278 passed, 10 intentional skips; 0 failures/errors across 288 cases | [JUnit results](backend-results.xml) |
| PostgreSQL coverage | Memory, consent, erasure, budget concurrency, source revocation, real parser subprocess, learning replay, migration, plus eight existing release contracts on a real PostgreSQL 18 server | `backend/tests/test_production_*.py`, `test_migration_and_backup.py`, `test_postgres_release_contracts.py` |
| Frontend | 45 contract tests passed; lint/TypeScript and production build passed | `npm run lint`, `npm run test:contracts`, `npm run build` |
| Backend static checks | Ruff and compileall passed | `ruff check src scripts tests`, `python -m compileall -q src scripts` |
| Browser against the container stack | Registration/recovery acknowledgment, opt-in default, note rendering/inert script injection, stale-save draft preservation, export, worker summary, mobile layout, background upload, pause/resume and deletion passed; no page errors | [Browser results](browser/results.json), [desktop](browser/memory-desktop.png), [mobile](browser/memory-mobile.png), [processed material](browser/materials-processed.png) |
| Concurrency smoke | 25 learners; 1,950 HTTP requests; 0 HTTP errors; 25 idempotent replays; all semantic answers explicitly abstained with no evaluator configured | [Smoke report](load-smoke.json) |
| Encrypted backup/restore | Two encrypted objects authenticated and restored into a new database/directory; eight selected table comparisons matched; two notes readable; six Markdown revision hashes verified | [Restore rehearsal](restore-rehearsal.json) |
| Dependency checks | Python locked dependencies: 0 known vulnerabilities; npm production dependencies: 0 advisories at scan time | [Verification summary](verification.json) |
| Containers | Clean Linux production image build and local PostgreSQL/API/worker health checks passed; HTTPS loopback browser journey passed | Compose files and browser evidence |

The ten skips are the SQLite variants of nine PostgreSQL-only contracts and the PostgreSQL migration-target case; their PostgreSQL variants ran. Existing general tests still primarily exercise SQLite; this is not a claim that every historical test ran on both engines. The initial source baseline had 219 passes and one PDF-render dependency failure, recorded in [baseline results](baseline-backend.xml); the locked environment installs the missing dependency and the final suite passes.

The smoke test requested 30 seconds of activity per learner, after session setup. It is not the planned one-hour soak. Its latency includes fast reads and setup/answer mutations; consult the JSON rather than treating its combined p95 as a live-model teaching SLO. Zero answers were silently assigned grades. Verified grading and reviewed-agent behavior are separately exercised by deterministic/fake-provider contracts; live semantic grading requires a configured evaluator.

The restore took about seven seconds on a small synthetic local snapshot. This is a rehearsal result, not a deployment-scale RTO. No deletion occurred after that snapshot, so restore-time deletion replay was not established by this run. Encryption/tampering and non-destructive SQLite-to-PostgreSQL conversion have additional automated coverage.

Production images install hash-locked dependencies, including Pillow 13 and the patched shared KaTeX dependency. The [Pillow 13 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html) informed the security update. Dependency advisories change over time; repeat scans for release. Vite reports large Mermaid/layout/vendor chunks; this is a documented loading/performance concern, not a build failure. The ZIP's reported CSS syntax warning is absent from the retained frontend build.

## Remaining external-release gates

1. Configure an approved text provider, verify its actual maximum pricing/usage behavior, and measure draft/reviewer/grade quality, costs, latency, adversarial behavior and supported language performance. Live spending remains disabled in the production template. Remote vision/STT/TTS need modality-specific budget validation before production enablement.
2. Run the named 25-session one-hour soak, with live-provider scenarios where appropriate. Perform process-crash/fault campaigns at commit/publication/deletion/provider boundaries on the deployment; the local suite covers rollback, leases, revocation and retries but not that full operational campaign.
3. Finish production host/network controls, restricted egress, container/OS image scanning, external security review, real-domain TLS/DNS, alert delivery, storage encryption, periodic cleanup, retention enforcement and off-host encrypted backups. Compose prepares the application, not the host's complete security policy.
4. Rehearse full recovery and compatible-image rollback on the chosen host, including post-snapshot deletion replay, owner/operator access, login and a complete learner journey. Measure deployment-sized RPO/RTO. Keep real data untouched until reconciliation succeeds.
5. Complete broader accessibility checks, the complete course/assessment browser matrix, a consented learner pilot and monitored rollout. The independent reviewer does not certify factual correctness. Human curriculum approval remains required.

The first four implementation phases have local evidence for their principal code paths; phase 5 has substantial local hardening but unmet operational gates; phase 6 has only isolated synthetic staging. No claim is made that every gate in the plan is complete. The initial deployment remains a single-host service with a brief backup outage and finite throughput, not high availability or unlimited autonomous agents.

## Running and reviewing

Use the commands in [OPERATIONS.md](OPERATIONS.md) for local development or a freshly configured container stack. Never use the synthetic test accounts/secrets as production credentials. The isolated verification project is named `ovael-local-verify`; the separate database test container is `ovael-production-test`. Their private environment, test credentials, backups and restore scratch files are under ignored `backend/runtime/`, not tracked source. These temporary services were stopped after verification; their test volumes are preserved.

Implementation changes are prepared on `codex/edu-harness-learning-logic` in the private `Bharath122babu/ovael-x` repository, based on upstream `main`. The [learning-logic repair report](../reviews/2026-10-23-learning-logic/IMPLEMENTATION_REPORT.md) records the additional approved fixes and verification. This work does not merge into `main`, create a pull request, deploy publicly, or migrate real learner data.
