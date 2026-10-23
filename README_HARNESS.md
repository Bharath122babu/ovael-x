# OVAEL-X Harness v2 — Evidence & Practice Repair Build

This is an **incremental extension of ovael-x-main**, built on top of the earlier integrated v1 harness. It is an engineering prototype, not a claim of production readiness or guaranteed hackathon performance.

## What changed in v2

- **Evidence provenance:** Missing hints/attempt metadata stays unknown, not independent. Practice and IRIS use a common conservative classification. Repeated identified questions do not increase the count of distinct diagnostic items.
- **Full learner practice path:** A reviewed question can be selected, answered, deterministically evaluated and committed once using OVAEL-X's existing MemoryCurator, BKT/IRT state, and ProofOfLearningService. Unverifiable answers abstain without writing mastery. Idempotent replays do not double-count results. Completed attempts cannot be reused as fresh drills in the reviewed practice history.
- **SAM concept discovery:** Verified owned textbook chunks can yield source-quoted *pending* concept proposals even for an initially empty curriculum. An authorized subject/course owner must approve each concept. Existing graph-edge approval remains separate.
- **Subject evidence and IRIS:** The graph projects evaluated attempts, concept tags and provisional gap hypotheses without storing raw responses in the response payload. The interactive gap preview shows recent mistakes and revision references; a streaming Markdown endpoint exports the entire retained mistake history.
- **Harness controls:** Task-scoped worker manifests, shared model-call budget, per-provider request deadlines, and sanitized execution history (server-memory mode only). Timeouts are NOT guaranteed to cancel arbitrary Python callbacks.
- **Frontend:** Evidence/gap preview, full `Gaps.md` export, and a reviewed-question practice interaction added to the existing learner graph screen.
- **Privacy:** Persistent drill data and worker-history storage require `OVAEL_MEMORY_MODE=server` and appropriate personalization consent. Local-first remains the default.

**Multilingual expansion is deliberately out of scope for this repair.** Existing v1 language functionality is preserved for compatibility, not claimed as verified multilingual pedagogy.

## Start

```bash
cd backend
python -m pip install -e .
export OVAEL_MEMORY_MODE=server  # only with informed learner consent
PYTHONPATH=src pytest -q tests/test_harness_repairs_v2.py tests/test_harness_v1.py
PYTHONPATH=src python scripts/harness_smoke.py
uvicorn adaptive_backend.app:create_app --factory --reload
```

On Windows PowerShell:

```powershell
$env:OVAEL_MEMORY_MODE = "server"
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_harness_repairs_v2.py tests/test_harness_v1.py
```

The frontend lives in `frontend/`: install locked dependencies with `npm ci`, run `npm run dev` for development, and `npm run build` before any deployment. A full build could not be validated in this container because npm dependencies were unavailable.

## New v2 endpoints

All require the existing authenticated account and subject/course authorization:

- `POST /v1/harness/subjects/{subject_id}/graph/discover`: propose source-quoted concepts from one verified, owned chunk; one bounded model invocation when a provider is configured.
- `POST /v1/harness/graph/concepts/{proposal_id}/approve`: authorized human approval; commits a validated proposed concept.
- `POST /v1/harness/subjects/{subject_id}/drills`: select a human-approved/validated question, excluding prior assigned items; returns no answer key. Requires server mode.
- `POST /v1/harness/drills/{run_id}/answer`: deterministic evaluation; if graded, commits a new event and updates learning/proof state in one transaction. If not gradable, returns `needs_review` and commits nothing.
- `POST /v1/harness/drills/{run_id}/verify`: links a previously evaluated matching event, without regrading or mastery writes.
- `GET /v1/harness/drills/{run_id}`: read status (own user only).
- `GET /v1/harness/subjects/{subject_id}/gaps.md`: streamed complete retained mistake-history Markdown, without raw learner responses.
- `GET /v1/harness/subjects/{subject_id}/workers`: sanitized worker history when durable memory is enabled.

Existing graph, gap, edge-proposal, practice-advice, language-preference and teaching APIs remain available.

## Verification

- **232/233 collected backend tests passed** in four independently completing test groups; **1 excluded** because the required external `mcp` package was not installed.
- **19/19 frontend Node contract tests passed.**
- **8/8 new repair regression tests passed.**
- The no-model harness smoke script passed.
- Full frontend production build **not certified** (React/type dependencies unavailable).
- No live-model reliability, educational gain, language equivalence, PostgreSQL, scale, security penetration or cross-platform installer benchmarks performed.

See `docs/harness/V2_REPAIR_AUDIT.md` for precise limitations and implementation gates. The earlier v1 audits are retained for historical comparison.
