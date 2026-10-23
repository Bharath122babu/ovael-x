# Harness refactor: build plan for approval

Version 2, 23 October 2026. **Integration authorized.** After research, the user explicitly requested completion of the integration and chose “Finish generic MCP; configure providers later.” The current build closes the vision bypass, consolidates the execution owners, adds the internal read registry and completes on-demand MCP proposal/approval/execution. See [implemented scope and limits](../../implementation/MCP_INTEGRATION.md). The broader domain rearrangement, richer role outputs and offline recipe-improvement prototype below remain roadmap items, not completed features. This plan makes the next build concrete: changes, compatibility, validation and rollout boundaries are below. Read the [research findings](RESEARCH_FINDINGS.md), [workflow coverage](WORKFLOW_COVERAGE.md) and [tool catalog](TOOL_CATALOG.md) with it.

## Proposed scope

Repair the confirmed spending-control gap, consolidate OVAEL's existing harness and budgets, implement narrow source/memory/progress capabilities, improve code ownership, and add a manually triggered offline recipe-improvement prototype. Preserve private Markdown memory, deterministic learning policy, graded evidence, source ownership, consent and the learner UI. Keep the established Python/FastAPI stack and current production Python line initially.

No coding tools are added to learner agents or the recipe proposer. No general shell, Python execution, code editing, Git, package installation, unrestricted filesystem, arbitrary URL fetch or deployment capability is part of their toolset. Existing code-answer learning remains a separate constrained subject feature.

## 1. Repair the confirmed control gap first

Files: `illustrations.py`, applicable capability responses/UI controls, and focused regression tests.

- Fail before network I/O for production illustration explanations until a validated vision-specific budget adapter exists. A live-text-model switch does not authorize vision spending. Keep public image search/attribution and existing non-production behavior distinct.
- Make capability reporting reflect whether reference-image explanation is actually supported. Show unavailable text rather than implying a caption has been visually verified.
- Add mocked tests for production with configured vision credentials and live-model switches both off and on, unavailable configuration, unsupported URLs and retained development behavior. Assert that the production-disabled route creates no HTTP client/provider request.
- Inventory direct provider call sites. For each, prove it either uses the shared root/gateway or is explicitly unavailable in production. Optional summaries/classification that currently fail closed without a durable root must not silently become paid features merely because code moves.

Exit: the [recorded bypass](READONLY_PROBES.json) is closed by tests. Dependency audit results do not substitute for this application-level check.

## 2. Establish one execution contract and tool registry

Build a small canonical registry for `materials.search`, `materials.read`, `memory.read` and `learning.read_progress`, exposed per role/audience. Reuse existing domain services and authorization checks; do not copy their SQL/business rules into every handler. Internal administrative/evidence functions remain ordinary trusted application code.

The dispatcher resolves a persisted task by ID, not a caller-supplied task dictionary. It binds principal, role, subject/course, permitted sources, revocation generation, root budget/deadline, output kind and policy/recipe version. Validate strict arguments, run the registered handler, enforce result/work bounds, and recheck cancellation/source versions before acceptance. A model-specified handler path is invalid.

Preserve the distinction between internal agent capabilities and the eight existing external MCP client tools. Generate shared metadata where compatible, keep existing external names as aliases if needed, and enforce scope independently in the common handler. An external client may submit the learner's authorized answer; an internal agent may not manufacture learner evidence.

Use role-specific outputs:

| Role/workflow | Accepted output | Commit authority |
| --- | --- | --- |
| Teaching | Cited TeachingProposal with uncertainty/source versions | Reviewed learner-facing explanation; no grades |
| Assessment drafting | Typed AssessmentProposal with protected candidate answer/rubric fields | Existing validation/selection policy; generated unvalidated items do not establish mastery |
| Material summary | Source-backed MaterialProposal | Non-authoritative summary/candidates |
| Curriculum concept/edge proposal | Typed CurriculumProposal restricted to permitted IDs/relations | Pending owner/teacher approval; no automatic publication |
| Reviewer child | ReviewVerdict with bounded findings and evidence references | Supports/rejects a proposal, never certifies mastery |

Preserve the three-call root, existing exact/no-model paths, one reviewer child maximum, narrowing permissions, bounded background work, cancellation and conservative unknown-outcome accounting. Do not add a mandatory model planning call; the [workflow allocation](WORKFLOW_COVERAGE.md) already uses the available calls for grading, draft and review in the most demanding live turn.

### Durable version binding

Pure code moves need no database change. Persisting a new execution contract may require a separately identifiable additive schema migration: one `execution_contract_json` field on agent_tasks, with validated schema/policy/recipe hashes and output kind. Its contents never grant permissions beyond compiled policy. Keep existing account/evidence/Markdown tables and files intact.

If this migration is needed, update both database adapters and conversion/backup tests together, with a pre-upgrade snapshot. Document the next schema version explicitly. Empty legacy contract metadata cannot authorize a new dispatcher action: drain old work under its compatible implementation, or cancel only non-authoritative old agent proposals with a clear retry status. Preserve evidence replay and document/erasure jobs. Never change a completed submission's answer hash to make a policy version fit. Downgrade uses a compatible snapshot/image, not an older binary pointed at a newer schema.

Exit: strict unknown-tool/field/role denial, forged-context tests, cross-user/course denial, source revocation, consent pause/resume/erasure fencing, hidden-key protection, call-budget concurrency, and equivalent existing public move/receipt contracts on SQLite and actual PostgreSQL.

## 3. Consolidate source ownership incrementally

Target harness implementation:

```text
harness/
  __init__.py       # small stable public facade, no initialization side effects
  contracts.py      # task/output types, reviewed policy and execution context
  tools.py          # canonical read capabilities and audience-aware registry
  runtime.py        # orchestration, validation, reviewer and recovery boundaries
  budget.py         # SemanticBudget interface plus durable ledger ownership
  providers.py      # gateway, bounded I/O, switches and usage observation
```

Move/merge mapping:

| Existing modules | Target | Caller order |
| --- | --- | --- |
| `inference.py`, `budget_ledger.py` | harness/budget | Gateway, semantic helpers, teaching/turn transactions, workers |
| `worker_deadline.py` execution context | harness/contracts | Gateway, harness and parser/worker deadline users |
| `models.py`, `provider_http.py` | harness/providers | One gateway facade; retain configured adapters and deterministic fallback behavior |
| `agent_runtime.py`, `harness_runtime.py` orchestration | harness/runtime | Teaching first, then assessment and source concept/edge callers; do not drop trusted paths before parity |
| Their manifest/output schemas and role maps | harness/contracts + tools | Replace duplicated policy descriptions with canonical references |
| `jobs.py`, `durable_work.py` | One operations queue/status owner | Preserve user progress versus execution-lease semantics and existing jobs/status APIs |

Temporary explicit compatibility imports can keep tests/scripts/CLI paths working during migration. Remove them after all internal callers move and the documented public compatibility requirement is satisfied. Avoid wildcard exports, runtime sys.path manipulation and a permanent layer of forwarding wrappers.

After the harness is stable, organize remaining backend code into the eight areas in [the audit](AUDIT_AND_PLAN.md): API, identity, learning, knowledge, memory, harness, persistence and operations, with app/config as the composition root. Split api_v1 into a few cohesive routers; move route helpers into a shared API boundary. Separate document extraction from curriculum approval. Keep cheap health and constrained-parser process entry points separate where their initialization/isolation requirements justify it.

The seven existing flat execution files can converge on five implementation files plus a facade. Whole-project physical file count is not a success metric: fixing oversized mixed-responsibility files can require splits. The targets are one owner per responsibility, explicit dependency direction and no competing execution policy. No microservices or new agent framework are introduced.

Exit: HTTP/CLI/MCP contracts and learner UI remain compatible; no application-factory imports from domain/harness code; no import cycles or duplicate policy owners; full backend/frontend checks and relevant PostgreSQL/browser flows pass. Update tests that read source paths to keep their actual security/behavior intent; do not delete assertions simply to accommodate moves.

## 4. Add a bounded offline recipe-improvement prototype

Start manually, with synthetic fixtures. The proposer reads only sanitized failure summaries, promoted recipe metadata and completed aggregate evaluation reports. It returns a typed CandidateRecipe. A trusted fixed evaluator runs it outside learner state. No autonomous source-code rewriting or recurring schedule is added.

Initial editable fields are deliberately limited:

- A selected existing workflow/role and reviewed explanation-style/prompt reference.
- A subset of already permitted read capabilities.
- Search limit 1–4, excerpt size within the reviewed context ceiling, optional derived-memory size within 0–4,000 characters, and bounded progress context.
- Context-block selection/order while keeping authority/provenance labels and immutable policy intact.

Reject arbitrary executable strings/import paths, new network destinations, unknown tools, system-policy replacement, increased call/depth/time/spending ceilings, skipped required review, grade/consent changes and evaluator access. The proposer cannot change the hard bounds or promote itself. New executable capabilities require a separate reviewed implementation.

Use a versioned recipe artifact with base recipe hash, proposed changes, rationale/failure category and evaluation report hash. Proposals remain outside the active recipe set. A trusted promotion step requires the exact reviewed artifact and matching base hash; publish a versioned manifest/recipe with the application release or another explicitly reviewed operator action. No new broadly accessible promotion HTTP endpoint is required for the prototype. Record lineage and retain the previous promoted version for rollback. Bind a running task to its starting version rather than silently loading newer instructions halfway through work.

Evaluation: at most three candidates initially; deterministic safety/privacy/replay contracts must all pass. Use the pre-split 24-task prototype corpus and repeated quality runs in [WORKFLOW_COVERAGE.md](WORKFLOW_COVERAGE.md), with independent validation and a final frozen holdout. Declare the optimization objective and resource ceiling before running. Report sample sizes/uncertainty; do not treat a small pass-rate change as proof of improvement. Keep the model/adapter fixed for comparisons. Real-model experiments require configured credentials and an agreed spending ceiling; none are used in this research.

Exit: a rejected/malformed/adversarial candidate cannot affect the live harness, read held-out answers, modify tests, access raw learner data or increase its authority; approved recipes remain reversible and their evaluation cost is recorded.

## 5. Keep interpreter adoption a separate measured change

The [research comparison](PYTHON_RUNTIME_COMPARISON.json) uses isolated Python 3.12.10 and stable 3.15.1 with identical pinned dependencies and unchanged source. It does not establish a universal speedup. Do not change `requires-python`, the production Docker base, the user's PATH, or the current project environment as part of the structural refactor.

Selective lazy import/deferred-service work is an optional follow-up experiment, with its own first-use, registration, native-library, concurrency and Linux container tests. Keep security settings, required routes, database migration and tool policy initialization eager. Promote a 3.15 production image only after a relevant measured benefit, full target-platform validation, security review and compatible rollback. Free-threading and experimental JIT are separate decisions, not implied by normal 3.15 adoption.

## Verification and rollout

Preserve the existing implementation baseline and research snapshot. Before each stage, record source state and protect any data that a migration may touch. The first source changes should be small, reviewable security fixes; then move one caller family at a time. Do not combine source rearrangement, schema change and interpreter adoption into one irreversible transition.

Required checks include existing backend and frontend contracts, actual PostgreSQL integration, caller-specific grading/proposal tests, malicious tool/source/recipe cases, browser registration/consent/upload/practice/replay/note/export/erasure, no duplicate evidence, consistent memory files, and migration/restore where metadata changes. Repeat image/dependency scans at release. The previous public-release gates (real provider evaluation, soak, host/monitoring/backup operations and learner pilot) remain applicable.

Approved implementation would proceed through these internal verification gates without asking again about routine file moves or test repairs. Report any change that would widen data use, grant tools, weaken a safety requirement, add a paid commitment or require a public launch before doing that dependent work.

## Original proposed approval scope (historical)

Approve stages 1–4 for incremental implementation: close the spending-control gap, unify contracts/tools/budgets, consolidate and organize source, and build the manual offline recipe prototype with its fixed evaluation gate. Keep production Python on the current line while retaining 3.15 as an isolated experiment. No public launch, live learner-data migration, paid-provider run, unrestricted self-modification or recurring automation is included in this approval.

## Additional learning-logic plan — approved and implemented

The later user request to audit textbook uploads, OCR, note-grounded teaching, regular chat and adaptation is covered by [Learning logic audit and implementation plan](../2026-10-23-learning-logic/AUDIT_AND_PLAN.md). The user subsequently approved implementation. See the [repair report and verification](../2026-10-23-learning-logic/IMPLEMENTATION_REPORT.md) for the resulting source changes, regression journeys and remaining external-release gates.
