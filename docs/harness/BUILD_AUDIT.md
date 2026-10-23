# OVAEL-X Harness — Engineering Release Audit

Date: 2026-10-17. Branch/package: `OVAEL-X-Harness-build`.

## Scope and provenance

This is an **incremental, executable integration** with the user-provided `ovael-x-main(1).zip`. The older `OVAEL_v0.01-master.zip` informed the five logical role names but no old agent controller was copied. The implementation is a **hackathon prototype**, not a production deployment or validated educational intervention.

The architecture reference is `ARCHITECTURE_REFERENCE.md`. It describes a broader target; features not explicitly identified below as implemented remain roadmap items.

### Shipped in this build

| Mechanism | Implementation | Verification |
|---|---|---|
| **X / dynamic workers** | `harness_runtime.py` validates task-specific role, subject/concept/course scope, tool allowlist, timeout target, permissions, and bounded child inference budget. `teaching.py` routes semantic explanations and new item drafts through the harness; runtime objective and language are passed to `semantic.py` prompts. Worker traces appear in teaching decisions. | `test_harness_v1.py` worker budget + live fake-provider tests |
| **SAM / evidence graph** | `subject_workspace.py` joins curriculum nodes/edges, actual learning-event evidence nodes, concept states, and separated diagnostic cases, without disclosing learner answers. Existing `learning_events` and `concept_state` remain authoritative. | Graph isolation and event-driven tests |
| **SAM / dynamic graph extraction** | `sam_extraction.py` spawns a bounded model-powered worker over a verified owner-scoped source chunk. It proposes a maximum of five edges between **existing** concepts. Invalid output is rejected atomically. An authorized private-subject owner must separately approve edges; prerequisite cycles are blocked. Course-derived approvals persist in `harness_course_edges` rather than contaminating global `concept_edges`, and are visible to source-scoped teaching workers. | Mock-provider extraction, proposal and cycle tests |
| **IRIS / gap memory** | `Gaps.md` generated on demand from existing versioned `CausalGapEngine` cases, including abstention, counterfactual checks, and provisional labels. It is an export, not a separately editable source of truth. | Existing causal-gap tests and workspace tests |
| **Practice Controller** | Deterministic `practice_controller.py` chooses initial/guided/probe/repair/independent/transfer advice. Explicit learner help requests are never overridden. The DecisionKernel receives practice advice and may choose a diagnostic action after repeated weak evidence. | Repeated-error, supported-gap, no-evidence, learner-intent tests |
| **Multilingual first slice** | Per-user/per-subject English, Hindi or Hinglish preference; supported language added to dynamically compiled teaching prompts without changing mathematical notation. The graph screen allows selecting language. | API + prompt integration tests; **not** cross-language educational fairness validation |
| **Frontend** | Graph screen exports generated `Gaps.md` and displays per-subject teaching language controls. Existing study map remains available. | Frontend Node contract suite passed; full `npm run build` not run due unavailable dependency tarball |
| **Privacy** | Authenticated, owner/enrollment-filtered API routes; no raw answers in the new graph endpoints; explicit memory deletion removes workspace records and pending graph proposals; user deletion removes them too. | Scoped API and memory deletion tests |

### Existing mechanisms preserved (not rewritten)

`DecisionKernel`, `TeachingService` transactional/replay behavior, `AssessmentEvidenceEngine`, `LearningIR`, `DynamicTeachingPolicy`, `ProofOfLearningService`, BKT/IRT-style updates, source constitution/retrieval, privacy model, and authentication. There is **no new autonomous mastery writer**.

## Tests and environment

Commands:

```bash
cd backend
PYTHONPATH=src pytest -q tests/test_harness_v1.py
PYTHONPATH=src pytest -q -k 'not test_real_http_mcp_discovery_call_and_revocation'
PYTHONPATH=src python scripts/harness_smoke.py
cd ../frontend
npm run test:contracts
npm ci && npm run build    # in a networked CI environment
```

Environment blocker: the original repository declares `mcp>=2,<3`, but the container does not have `mcp` installed, so `test_real_http_mcp_discovery_call_and_revocation` fails on import. This does **not** certify that real MCP discovery works. The frontend lacks `zwitch` in the local npm tarball cache, so an offline `npm ci` and a real frontend production build cannot be certified here.

**No live paid model calls, human learning-outcome study, real multilingual fairness evaluation, or PostgreSQL deployment were performed.** Faked provider callbacks validate the harness control contract, not model quality or live provider behavior.

## Deployment and architecture cautions

1. **SQLite remains the authoritative DB**; PostgreSQL migration, rollback/replay and concurrent-server load tests are unfinished.
2. **Worker deadline enforcement is soft**: wall time is checked after callback. Hard cancellation must be enforced by gateway-level timeouts / worker process isolation before production; in-process Python callbacks are not a security sandbox.
3. Dynamic worker tools are narrow callback contracts, not general arbitrary tool execution. Workers cannot initiate arbitrary nested workers. This is intentional for safety and cost.
4. The new graph extraction handles **existing concept IDs only**. Reliable novel-concept identity creation/merge, cross-document source conflict handling and source-version invalidation require another gated implementation phase. Approved course-graph overlays are rendered and offered as teaching context, but are not yet incorporated into the global BKT prerequisite-diagnosis algorithm.
5. `Gaps.md` is a **downloadable projection** of structured cases. It is not written as an independently mutable physical file for each student on the server, to prevent sync problems and leaks.
6. Item-response/knowledge-tracing parameters inherited from the old engine are **not empirically calibrated**. Generated questions are never presumed to have known psychometric difficulty.
7. The present practice controller makes bounded, interpretable recommendations. A comprehensive held-out item bank, spaced-repetition scheduler and measurable policy optimization still require development.
8. English/Hindi/Hinglish is currently a **prompt and preference path**. Cross-language grading equivalence, OCR/ASR reliability and low-end mobile perf remain unverified.
9. Institution rollout requires faculty control and consent/policy workflows, privacy/regulatory audit, isolation/load tests, and independent correctness evaluation.

## Definition of done for later production launch

- PostgreSQL migration verified on full fixtures with replay equivalence and rollback.
- Hard worker deadline/cancellation, concurrency caps, actual provider tokens/pricing traces, source invalidation and durable job-outbox.
- Calibrated held-out assessment items, delayed retention evaluation, false-mastery rate analysis, bilingual human-reviewed assessment set.
- Low-bandwidth mobile E2E browser test, safe fault injection, and properly permissioned faculty feedback flows.
- Independent comparison against the existing single-kernel baseline showing benefit greater than additional agent cost.

## Hackathon Round 1 evidence policy

The case booklet is a **scenario**, not a verified real college survey. Report its data as case-supplied simulated signals. Submit a narrow problem framing: AI-assisted polished work is not independently verified understanding. Include this working prototype, the actual test logs, a human-written rationale selecting that framing over access-only or policy-only tools, and **genuine conversation/source logs**. Do not invent validation results, student pilot outcomes or a completed submission.

### Persistence mode reminder

The upstream application's default `OVAEL_MEMORY_MODE=local_first` deliberately scrubs server-side learning shadow state. To exercise a **durable server subject evidence graph**, explicitly configure `OVAEL_MEMORY_MODE=server` and require learner personalization consent. Never secretly merge local-first shadow events into durable learner memory. The `Gaps.md` export is empty when the authorized durable ledger has no cases.

### Canonical graph relationship IDs

SAM model outputs the human-friendly `prerequisite`, `related`, `part_of`, `applies_to` values. After human approval the adapter commits the graph relations as `PREREQUISITE_OF`, `RELATED_TO`, `PART_OF`, `APPLIES_TO`, matching the existing learner engine and retrieval queries. Incorrect casing would make the graph appear valid while not affecting learning, so unit tests check the canonical mapping.
