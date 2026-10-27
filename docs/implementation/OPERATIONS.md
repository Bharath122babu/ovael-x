# Operating the production candidate

This is a single-host deployment candidate. External publication is a separate release step. Start with synthetic accounts; do not move real learner data until migration reconciliation, restore, security and staging gates pass.

## Local development

Keep using the existing synthetic demo for an ephemeral-memory demonstration. For persistent Markdown and background work, use the same settings in both the API and worker processes, point them at the same database/private directories, set server memory explicitly, and let each learner enable personalization in Settings.

```powershell
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements-dev.lock
uv pip install --python .venv/Scripts/python.exe --no-deps -e .
$env:OVAEL_MEMORY_MODE = "server"
$env:OVAEL_AGENT_EXECUTION_ENABLED = "true"
.venv/Scripts/python.exe -m uvicorn adaptive_backend.app:create_app --factory --host 127.0.0.1
```

In another terminal with matching environment:

```powershell
cd backend
.venv/Scripts/python.exe -m adaptive_backend.worker
```

Run `npm ci` then `npm run dev` in frontend. Open Progress -> Memory & Notes. A graph is not required. SQLite remains suitable for local development; production configuration requires PostgreSQL. Do not put private memory under frontend/public or commit it to Git.

## Container deployment preparation

Copy `.env.example` to an ignored `.env`, replace every placeholder secret, set an actual domain/HTTPS origin/trusted hosts, and keep independent application and PostgreSQL bootstrap passwords. Use URL-safe generated database passwords. The application database role has no superuser, role-creation or database-creation privilege. The database is not exposed on a host port.

Caddy is the only public entry point and sanitizes forwarded client headers. Uvicorn trusts the configured internal proxy network (FORWARDED_ALLOW_IPS, initially Docker bridge 172.16.0.0/12). Set this to the actual trusted proxy network if the deployment changes; never publish the API port directly with a broad proxy trust setting.

The template binds web ports to loopback by default. Public binding, DNS/firewall configuration and real-user rollout require the release step. For an approved public launch, set OVAEL_BIND_ADDRESS to the intended interface, normally 0.0.0.0. Caddy provides TLS for a real domain. Localhost staging uses a local certificate authority; do not disable certificate verification in a public deployment.

```powershell
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

`/health` checks the API process; `/readyz` also checks PostgreSQL and a recent worker heartbeat in production. Worker startup may make readiness temporarily return 503. `/v1/operations` requires the independent admin bearer key in production and returns only aggregate job/budget information. Alert on readiness loss, failed/expired jobs, growing queues, exhausted quotas and storage growth. Wire these signals to the operator's monitoring system before launch.

Private uploads and Markdown live in `/data/uploads` and `/data/memory` on a durable volume. API/worker run without root, dropped capabilities and writable application roots; temporary processing has a bounded tmpfs. Do not remove volumes as an upgrade or troubleshooting shortcut.

Background document parsing runs in a separate process with a total deadline and process-tree termination. Linux applies CPU/address-space/file-size limits. These are defense-in-depth controls, not a claim that arbitrary uploaded code can be executed safely. No model receives a shell, arbitrary filesystem interface or database credentials.

## Provider and feature enablement

Keep OVAEL_LIVE_MODELS_ENABLED=false and OVAEL_AGENT_EXECUTION_ENABLED=false until a staging evaluation is approved. Configure a supported existing text endpoint/model/key through server-side secrets; do not enter secrets into Markdown or the browser bundle. Then validate the configured maximum microdollar price per token against the actual provider/model, including reasoning tokens and any non-token charges. The ledger enforces conservative reservations based on that rate; it cannot discover or guarantee a provider's pricing policy.

Input limits conservatively count UTF-8 bytes plus message overhead; output limits use the provider's completion cap. Root budgets survive retries and process restarts. Failed/unknown requests remain charged against the reserved quota; reservations are not automatically refunded. The initial root call cap is three, including independent review and retries. Shared budgets may force a source excerpt or unavailability response.

The initial production package supports local Tesseract OCR and an explicitly configured local whisper.cpp binary. Remote vision/STT/TTS are intentionally blocked in production until modality-specific usage/budget adapters are validated. The existing non-production adapters remain available for development. Capability responses must reflect the actual configured deployment.

Turn off OVAEL_AGENT_EXECUTION_ENABLED to disable specialist delegation, or OVAEL_LIVE_MODELS_ENABLED to stop new outbound text model requests in production, then recreate API and worker. Already dispatched remote requests may still finish and incur charges; cancelled/expired artifacts cannot commit. Provider secrets should also be revoked when responding to an incident.

## Memory, privacy and retention

PostgreSQL owns evidence, consent, ownership and task state. Markdown files are private, versioned narrative artifacts. Owner/course checks precede retrieval. Summaries exclude raw learner answers and cannot update grades. Notes remain user-authored statements, even after importing Markdown. Only the current accepted revision enters document search.

The publisher writes an immutable private object and transactionally moves its manifest with revision/generation checks. A crash can leave an orphan file, not a partially accepted note. The worker removes unreferenced Markdown objects older than one hour on shutdown/drain; run a periodic maintenance/drain operation and monitor disk space. Do not manually edit storage files; edits go through the authenticated revision-checked API.

Memory deletion tombstones scopes, removes searchable content, cancels related work and queues physical erasure. Keep the worker running to finish erasure, and alert on failed `memory.purge` jobs. Disabling personalization blocks use/publication of saved memory, advances revocation generations and cancels active narrative/agent work; resuming cannot revive old tasks. It does not automatically erase previously saved notes. The learner has a separate erase control. Account deletion also schedules private-memory erasure.

Backups are separate retained copies. Define a retention schedule (proposed initial maximum 30 days), protect keys separately, record deletion requests outside the backup being restored, and replay those requests before reconnecting restored services. This release does not claim immediate erasure from immutable backups or automatic legal-compliance certification.

## Safe SQLite conversion

Stop writes before the final cutover. First rehearse against a new empty PostgreSQL database/schema. The conversion tool snapshots SQLite through its backup API, upgrades only the private snapshot, copies into an empty destination transactionally, and compares every imported table by row count and content hash. Existing destination application rows cause refusal. The original SQLite database is never overwritten or migrated in place by this tool.

```powershell
cd backend
.venv/Scripts/python.exe scripts/migrate_sqlite_to_postgres.py --source runtime/source.db --report runtime/inventory.json
# Supply the NEW destination through OVAEL_DATABASE_URL, never a command-line password.
.venv/Scripts/python.exe scripts/migrate_sqlite_to_postgres.py --source runtime/source.db --apply --report runtime/migration-result.json
```

Use a new report filename each time. Copy/restore private uploads and Markdown using their original storage keys; database conversion does not transfer files. Verify document/file hashes and note readability in the rehearsal. Keep the original database, private files and encrypted snapshot until the cutover and rollback retention periods expire. Never run against an occupied production target to try to force an overwrite.

## Encrypted backup

Store a generated 32-byte URL-safe base64 AES key in the operator's secret store or an access-controlled key file outside the backup directory. Losing it makes snapshots unrecoverable. The backup command briefly stops only this stack's running API/worker services, streams PostgreSQL and private files into authenticated AES-256-GCM encrypted objects, records hashes, and restarts the previously running services. It does not remove any volumes.

Run from the repository root with the backend environment active:

```powershell
backend/.venv/Scripts/python.exe backend/scripts/backup_stack.py --project ovael --env-file .env --output /secure-backups/ovael-NEW-TIMESTAMP --key-file /secure-keys/ovael-backup.key
```

Schedule this command in the deployment operator's scheduler, with timeout, failure notification, off-host transfer and retention enforcement. Use filesystem/object-store encryption for live PostgreSQL/private volumes too; Compose alone does not encrypt host disks. Verify manifest.complete and every encrypted-object hash before treating a backup as valid.

## Restore rehearsal and rollback

1. Select a complete snapshot and verify the manifest hashes. Keep the key separate. Stop incoming traffic and restore into NEW database/file volumes in an isolated project.
2. Decrypt each object into a private temporary directory. Authentication failure must abort restoration; never use a partial decrypted output.

```powershell
backend/.venv/Scripts/python.exe -m adaptive_backend.backup_crypto decrypt --input /backup/database.dump.enc --output /private-temp/restore.dump --key-file /secure-keys/ovael-backup.key
backend/.venv/Scripts/python.exe -m adaptive_backend.backup_crypto decrypt --input /backup/private-files.tar.gz.enc --output /private-temp/private-files.tar.gz --key-file /secure-keys/ovael-backup.key
```

3. Restore the dump with pg_restore into the new empty database using the same application role, and extract private files into the new private volume. Check archive paths before extracting. Do not extract into the repository, an existing live volume, or a computed unchecked path.
4. Replay deletion tombstones/requests made since the snapshot before starting the application. Validate database owner/scope counts, stored object hashes, current note revisions, login, one lesson, replay behavior and the erasure queue. Record elapsed restoration time and snapshot age.
5. Switch traffic only after validation. For rollback, use the previous image with its compatible database snapshot/file set; never point an older schema-incompatible binary at the upgraded database. Preserve the failed candidate for investigation, with secrets protected.

Proposed starting targets remain at most 24 hours of backup data loss and a four-hour restore. They are service objectives until measured on the actual deployment. This design includes a brief backup outage and is not high availability.

## Release gate

### Learning model schema and replay

Schema 12 retains `adaptive_posteriors`, the internal finite-grid distribution keyed to existing learner/concept state, and adds `text_course_plans` for personal course outlines and recoverable ingestion. Course/account erasure cascades to saved outlines. Pending source text is cleared from the plan after the document service owns the upload; original source bytes remain in normal document storage. Evidence records remain authoritative. SQLite initialization creates a distinct `.pre-v12-*.bak` before upgrading an existing database; PostgreSQL changes run inside the schema-migration transaction. Keep a compatible database/private-file backup before deploying a new schema. An older binary must use its compatible snapshot for rollback.

Existing scalar learner states require an explicit replay to remove earlier repeat-exposure effects. The operator tool defaults to inventory; it does not change evidence or call models. Stop conflicting maintenance/writes and retain the backup before applying it:

```powershell
cd backend
python scripts/rebuild_learning_state.py --database-env OVAEL_DATABASE_URL --user-id USER_ID
python scripts/rebuild_learning_state.py --database-env OVAEL_DATABASE_URL --user-id USER_ID --apply
```

For local SQLite use `--database runtime/example.db` instead. The account must currently consent to saved personalization. Rebuild runs transactionally and verifies the retained evidence count. PostgreSQL role access and database URLs belong in the operator environment, not command-line passwords or version control. No real deployment rebuild is implied by passing regression tests.

### Reviewed subject harness library

Set `OVAEL_HARNESS_LIBRARY_DIR` to an operator-owned persistent directory shared readably with the API and relevant workers. The runtime resolves exact subject IDs to hashed manifest names. `INDEX.md` is a human-readable view; it does not grant authority. Profile hashes are pinned to tasks.

The consuming specialist path requires `OVAEL_AGENT_EXECUTION_ENABLED=true`; production provider calls still require the separate live-spending gate and provider configuration.

```powershell
cd backend
python scripts/harness_recipes.py subject-propose --subject BIO --issue too_complex --issue missing_example
python scripts/harness_recipes.py evaluate --recipe candidate.json --baseline-trials baseline.json --candidate-trials candidate-trials.json
python scripts/harness_recipes.py subject-promote --report report.json --library PATH_TO_LIBRARY --approve-report-sha256 REVIEWED_REPORT_SHA256
```

`subject-propose` prints three unevaluated candidates; save the chosen candidate's `recipe` object as `candidate.json`. Measurements come from an independent runner and frozen development/held-out cases, not from the proposing agent. Select/freeze the candidate using development evidence before the final held-out admission check. Subject-guidance trials must include grounding, instruction-safety and education-quality measurements in addition to correctness, scope/privacy, cost and latency. A passing structural gate is not a substitute for trustworthy measurements.

Promotion preserves a `.previous` manifest. Restore a reviewed prior subject manifest with `harness_recipes.py rollback --previous PREVIOUS_FILE --destination ORIGINAL_SUBJECT_MANIFEST --approve-report-sha256 PREVIOUS_REPORT_SHA256`. Rebuild the library index through a subsequent `subject-promote` of that same reviewed report if needed. The index is descriptive; runtime reads the validated manifest directly. No subject profile is promoted automatically from private chat feedback, and no model can write this library through the teaching tool registry.

Review STATUS.md, CI results and the approved plan before external release. Staging provider quality/cost evaluation, the named 25-session one-hour soak, external monitoring/alert delivery, host hardening, backup retention/off-host storage, consented learner pilot and production-domain/TLS verification must have evidence. Do not convert a local passing test into a claim that all these gates passed.
