# OVAEL-X Harness v2 — Independent Release Audit

**Basis:** compare `OVAEL-X-Harness-v1-Integrated.zip`, its source tree, and this incremental v2 repair build. Do not misrepresent implemented capabilities or scores as calibrated learning performance.

## Verified implementation changes

| Finding in previous audit | v2 outcome | Evidence / limitation |
|---|---|---|
| Missing assistance metadata counted independent | **Fixed** in `evidence_policy.py`, `practice_controller.py`, `causal_gap.py`, and graph projection | Unknown remains unknown; an explicit, traceable question ID is needed for diagnostic item counts |
| Practice controller only recommended stages | **Partially fixed** by `drill_runtime.py` plus endpoints | An approved-question answer can be graded and recorded end-to-end, but not every stage has automated question generation/hint fading |
| Same attempt might update memory multiple times | **Protected** with run state, unique event attribution, transactionally committed BKT/proof updates and idempotent replays | A multi-process/PostgreSQL concurrency test is still required |
| SAM could not discover new concepts | **Fixed at proposal/approval level** with `sam_extraction.discover` | Exact source-quote validation and human approval; no guarantee a model's suggested concept is pedagogically correct |
| Evidence graph missed multi-concept attempts/hypotheses | **Improved** in `subject_workspace.py` | Read-only recent attempt projections include primary and tagged concept links; full learner-state edges beyond that remain limited |
| `Gaps.md` had shallow summaries | **Improved** with evaluated mistake history and revision references | Recent preview capped for performance; streaming export covers complete retained history without raw responses |
| Workers had no persistent trace/real provider deadline | **Improved** with `worker_deadline.py`, deadline-aware provider timeout and `harness_worker_runs` | Arbitrary Python callbacks cannot be preempted; telemetry writes can be rolled back with a failed enclosing transaction |
| Frontend did not expose evidence graph/drills | **Partially fixed** with additional graph-screen evidence, mistake and practice UI | Full browser build and end-to-end interaction not independently verified |
| Multilingual unverified | **Not in scope per user direction** | Old preference control retained; no new claims |

## Correctness, privacy and limits

1. The original DecisionKernel remains authoritative for policy, while the existing MemoryCurator and ProofOfLearningService own state mutations. New specialist workers cannot commit mastery.
2. Review status for questions is explicit (`metadata_json.validated=true` or `review_status='approved'`). If no verified question is available, the API returns `needs_validated_item` instead of hallucinating an assessment.
3. Deterministic grading is limited to supported rubric formats. Unsupported visual/code formats and uncertain free-text answers abstain; they do not update mastery.
4. The new practice UI reports conditions observed in *this interface*, not definitive proof the student did not use AI elsewhere.
5. Source proposals require a *verified owned* chunk and an exact quote, but a human must still check the concept's meaning and scope. Edge approval validates subject ownership and prerequisite cycles.
6. A user sees only their own learner history. The bounded JSON report omits raw responses; full Markdown history streams without response text. Server-memory persistence is opt-in through deployment configuration and personalization consent.
7. Existing `local_first` behavior is not an offline-only app. In that mode, durable drill creation is blocked to avoid silently persisting ephemeral learning history.
8. Provider calls are still prompt-configured role execution, not a research-grade autonomous multi-agent society. Dedicated plan decomposition, child-agent cancellation and measured routing benefit remain gaps.

## Test evidence

Backend tests collected: **233** total.

- Regression group A: **79/79 passing**, exit code 0 (`adaptive`, `api`, `assessment_evidence_v4`, `audit_2026_10_14`, `audit_fixes`, `audit_regressions`, `bugfix_regressions`, `code_theory`, `decision_ai_architecture`).
- Regression group B: **53/53 passing**, exit code 0 (`causal_gap`, `final_hackathon`, `final_system_design`, `frontend_integration`, `harness_v1`, `harness_repairs_v2`, `hidden_architecture`, `learning`, `material_routing`) when the suite contained 7 v2 repair tests.
- Regression group C1: **67/67 passing**, exit code 0 (`learner_redesign` excluding missing-MCP case, `memory_retrieval`, `october_backend_regressions`, `product_system`).
- Regression group C2: **32/32 passing**, exit code 0 (`proof_learning`, `release_core`, `v5_safety_contract`, `visual_learning`).

**After** those group runs an eighth repair test (streaming all 106 retained mistakes) was added, and its repair module plus selected regression groups passed. This results in **233 tests collected, 232 passing in grouped verification and one dependency-blocked**, counting the separately rerun eighth repair test. Counts are not a single uninterrupted full-suite run.

Frontend: Node contract tests **19/19 passed**; production `tsc`/Vite build blocked by absent npm/React packages. The module's TypeScript compilation has not been certified.

Smoke: `backend/scripts/harness_smoke.py` completed successfully with zero model calls. New reviewed-item submit test demonstrates exactly-one evidence event and one proof-learning record; this is synthetic, not a real learner benchmark.

## Not yet complete — do not claim otherwise

- Robust dynamic multi-agent planning, independent reviewer workers, execution isolation, hard callback cancellation.
- Fully automated practice curriculum across diagnostic probes, scaffold fading, unfamiliar held-out tasks and delayed retrieval.
- Comprehensive question bank calibration, psychometric validity of BKT/IRT parameters and cross-skill assessment validity.
- PostgreSQL migration, concurrency/load testing, observability/monitoring operations, deployment and security pen-testing.
- Full frontend production build, browser journey testing, accessibility audit.
- Real model-provider usage/cost telemetry; comparison of student outcomes against baseline, AI literacy and campus case evidence.
- Hackathon Round 1 written case investigation, presentation, actual AI-decision logs and human contribution index.

## Deployment / next gates

1. Install full backend dependencies including `mcp`; rerun complete backend suite on a clean environment.
2. Run `npm ci`, `npm run build`, `npm run test:contracts` and browser end-to-end tests.
3. Configure PostgreSQL migration strategy separately from this SQLite-backed prototype; verify replay and privacy erasure after migration.
4. Review and approve a realistic Dynamic Programming question bank and teacher book; perform a full student-journey exercise in the UI.
5. Collect consented pilot data and compare independent assessment, false-mastery rate, diagnostic accuracy, cost and latency against the original baseline.
6. Only then begin the specific AI Synergy hackathon packaging and outcome claims.

**Judgment:** materially improved and test-supported prototype, but **not production-complete or a demonstrated hackathon winner**.
