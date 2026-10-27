# OVAEL-X — Final Unified Adaptive Learning Harness v1.0

**Status:** Approved design recommendation; not implemented or performance-validated.  
**Basis:** Current discussion; inspected `ovael-x-main(1).zip`, `OVAEL_v0.01-master.zip`, and the AI Synergy Hackathon 2026 Round 1 case file.  
**Target:** Online, server-backed adaptive educational application; modular monolith with PostgreSQL target; no unconditional multi-agent inference.

## 0. Executive decision

Use the current OVAEL-X `DecisionKernel` and event-based learning engine as the authority. Add an **X orchestration harness** for bounded work, **SAM** for evidence-graph projections, **IRIS** for uncertain gap forensics, **CARL** for pedagogy and dynamically specialized teaching workers, and **TRAV** for verified content and retrieval. Add a **deterministic practice/verification controller** and hardened assessment contracts. Do not make these new permanent LLM agents. Do not bring over the old `agents.py` as a control plane. Subject-specialist workers are configured dynamically by current task, course materials, tools, and objectives—not predefined subject names.

**Learning loop:** learner goal -> authoritative decision -> teaching/practice -> validated assessment -> event commit -> graph/state projection -> IRIS hypothesis update -> targeted practice/teaching -> independent transfer and retention verification. The loop terminates, pauses, or changes strategy under explicit stopping conditions.

## 1. Sources and constraints

### Verified in the newer repository
- `decision.py`: `DecisionKernel`, one `DecisionFrame` per turn, bounded semantic tiers and budgets.
- `learning.py`: BKT-style concept updates, assessment selection, graph edges, diagnostic functions.
- `proof_learning.py`: acquisition, independent, transfer, retention evidence.
- `causal_gap.py`: versioned causal-gap cases, support/counterevidence, abstention.
- `pedagogy.py`: `DynamicTeachingPolicy` with state-dependent program selection and outcome recording.
- `memory.py`: learning events, sessions, concept state, context capsules and privacy controls.
- `subject_runtime.py`: subject/course-scoped prompt contracts and allowed tools.
- `assessment_evidence.py`: structured answer evaluation.
- `learning_ir.py`: typed learning objects with source provenance.
- `database.py`: presently SQLite. PostgreSQL is a **planned migration**, not an accomplished feature.

### Verified in original v0.01
The old five lead names and conditional specialists are design precedents. Many specialists were deterministic Python functions rather than separately instantiated LLM agents. Preserve clean responsibility separation; discard repeated, model-first routing and fixed specialist menus masquerading as dynamic spawning.

### Hackathon alignment
Case 01 prioritizes AI-literacy access, language/device equity, faculty policy ambiguity, and whether polished assisted work demonstrates genuine understanding. It requires a case investigation, alternative framings, genuine AI interaction records, SRS, acceptance tests, source declarations, and explicit human authority. It does not reward architecture complexity alone.

## 2. Non-negotiable system invariants

1. **One authoritative learning decision:** existing `DecisionKernel` chooses and records the next learning action. X can schedule tools and workers but cannot issue a conflicting learning decision.
2. **Single logical evidence writer:** validated, idempotent event transactions through the current learning/memory transaction services; sub-agents cannot directly mutate mastery, progress, goals, grades or permissions.
3. **Evidence provenance:** each learning claim links to source item, rubric, assistance metadata, grading mode, evidence version and responsible evaluator.
4. **Hypothesis != fact:** graph edges and IRIS diagnoses proposed by models are marked provisional until checked; never silently promoted.
5. **Assessment independence:** practicing a teacher-generated item is not equivalent to passing a held-out, independent item; unobserved external assistance cannot be ruled out.
6. **User agency:** explaining, exploring, skipping, revising and asking for hints do not count as academic failure. Diagnostic participation is optional outside agreed assessment contexts.
7. **Scope isolation:** every operation is restricted by learner, subject, course/enrollment, authorization, source constitution and privacy preference.
8. **Bounded execution:** no infinite agent recursion; each work item has timeout, tools, token/cost budget, retries and max fan-out.
9. **Immutable auditability where retention is enabled:** record decisions and evidence revisions without falsifying history. Deletion/consent changes propagate to derived projections and caches.
10. **Graceful failure:** provider failure, ambiguous grading or missing sources produce abstention or safe fallback, not fabricated success.
11. **Multilingual semantic consistency:** original response and target concept identity are preserved. Translation is not allowed to silently alter math, code, named entities or evidence.
12. **No unsupported skill claims:** probabilities and heuristics are estimates; BKT/IRT parameters need calibration against valid items and users.

## 3. Architectural shape: modular monolith

```mermaid
flowchart TD
    UI[Student / Faculty Web UI] --> X[X: Harness / Scheduler]
    X --> DK[DecisionKernel: one authoritative DecisionFrame]
    DK <--> CORE[Learning Core: Evidence, BKT, IRT, Assessment, Proof]
    CORE --> SAM[SAM: evidence graph projections]
    SAM --> IRIS[IRIS: diagnostic hypotheses and gap ledger]
    IRIS --> PRACTICE[Practice + Verification Controller]
    PRACTICE --> DK
    DK --> CARL[CARL: adaptive teaching / specialist worker factory]
    DK --> TRAV[TRAV: course materials, IR and retrieval]
    CARL --> WORKERS[Ephemeral scoped teaching workers]
    SAM --> GRAPHWORK[Ephemeral graph extraction workers]
    TRAV --> GRAPHWORK
    WORKERS --> OUTPUT[Teaching / exercise artifact]
    OUTPUT --> UI
    UI --> GRADE[Independent assessment engine]
    GRADE --> CORE
    CORE --> PG[(PostgreSQL target: ledger + projections + graph)]
```

**X does execution orchestration; DecisionKernel does pedagogical control.** IRIS coordinates the diagnostic repair investigation, never the top-level session transaction. The practice controller proposes next-action candidates through the DecisionKernel; it does not override learner intent or access policy.

## 4. Role contracts

### X — Global harness
- Reads the approved DecisionFrame, authorizes work, creates worker manifests, handles dependencies, budgets, cancellation, retries, concurrency, idempotency and event tracing.
- Does not need a mandatory LLM call; only escalates genuinely semantic scheduling ambiguity.
- Workers are **not** independent authoritative controllers and may not recursively create children without explicit permission and budget ownership.

### SAM — Evidence / graph memory
- Owns projections for curriculum graph, learner evidence graph and diagnostic evidence links.
- Uses deterministic ingestion first; may commission a graph-extraction worker when new sources introduce nontrivial concepts or contradict prior graph structure.
- Validates proposed nodes/edges, their provenance, versioning, identity reconciliation and prerequisites (prerequisite edges should not introduce invalid cycles).
- Uses `learning_events`, `concept_edges`, `learning_ir_*`, memory compaction and source-version links already present; add missing typed proposal/revision tables instead of a separate graph database by default.

### IRIS — Gap forensics
- Consumes validated evidence and learning model estimates; generates multiple causal hypotheses and falsification/diagnostic probes.
- Can abstain and request more observations, distinguish a slip from a misconception, maintain counterevidence, and mark gaps `unverified`, `active`, `under_repair`, `resolved`, `reopened`, or `rejected`.
- Owns a structured **GapCase ledger** with a derived per-subject `Gaps.md` report. The Markdown report is **not** a writeable source of truth.
- Gives CARL a bounded `RepairObjective`; does not authoritatively grade the repair outcome.

### CARL — Teacher / runtime specialization
- Composes teaching candidates from current goal, learner condition, syllabus/source scope, IRIS objective, language and historical outcomes.
- Uses the existing `DynamicTeachingPolicy`; selects existing content or a deterministic action first.
- Requests temporary subject/task-specialized LLM workers via X only for content that actually needs synthesis (new explanations, nuanced feedback, new item proposals, visual step specification).
- Workers return source-linked candidate teaching artifacts; CARL does not mutate mastery or certify recovery.

### TRAV — Source & research service
- Ingests and indexes teacher/student-provided sources; supports course-scoped material policies and source-of-truth hierarchy.
- Uses existing OCR, retrieval, typed Learning IR and `SubjectRuntimeFactory`. Flags gaps, conflicts and missing sources.
- Conditional semantic extraction or research only when ordinary retrieval cannot answer the question; uploaded source text remains untrusted instructions.

### Practice & Verification Controller — deterministic service, NOT a sixth LLM
- Determines candidate practice mode (probe, worked example, fading, independent drill, transfer, delayed retention), item family, assistance bounds, attempt limits, difficulty and stopping criteria.
- Uses versioned policies and evidence signals, not static learning-style labels.
- Sends candidates to DecisionKernel for final selection and intent resolution.

### Independent Assessment Engine — authoritative assessment service
- Validates task/rubric before use, grades with code/rules where possible, sends ambiguous responses for one bounded semantic review, abstains when uncertain, quarantines faulty items, and separates item generation from held-out checks.

## 5. Subject workspace and session model

- **One persistent personal workspace per learner per subject.** Example: `user -> Dynamic Programming`.
- **Many study visits** within that workspace, each with a finite turn/session lifecycle; never require an always-on LLM or unlimited chat transcript.
- Courses/teachers create scoped syllabus/source branches inside subject workspace; do not leak an unauthorized teacher's materials into another class. Cross-course evidence reuse follows permissions and explicit consent.
- Workspace includes goal stack, concept graph projection, learner evidence links, `GapCase` state, model estimates, teaching policy history, review schedule and model budget accounting.
- Persistent *subject teaching specification* is cached/versioned; individual teacher workers are ephemeral. Switching subjects reloads the appropriate capsule and invalidates stale worker proposals.
- If personalization is disabled, uphold the existing temporary/local-first mode rather than silently saving long-lived memory.

## 6. Evidence graph design

### Graph A — curriculum/source graph
Concept nodes, objective nodes, source statements, skill links, justified prerequisites and relevant examples. Stable IDs and aliases across languages. Edges: `PREREQUISITE_OF`, `PART_OF`, `APPLIES_IN`, `SUPPORTED_BY`, `CONTRADICTS`. Prerequisites should be validated; generic relatedness need not be acyclic.

### Graph B — learner evidence graph
Events, question/item versions, solution-step observations, rubric dimensions, tagged skills and proof conditions. Edges: `ASSESSES`, `ATTEMPTED`, `EVALUATED_AS`, `SUPPORTS_SKILL`, `ASSISTED_BY`, `DERIVED_FROM`, `CHECKS_TRANSFER`.

### Graph C — diagnostic hypothesis overlay
Observed patterns, competing causal hypotheses, counterevidence, probes, interventions, outcomes, revision history. Edges: `HYPOTHESIZED_CAUSE`, `SUPPORTED_BY`, `CHALLENGED_BY`, `TESTED_WITH`, `RESOLVED_BY`.

Graph commits require source/evidence references, graph version and validation. LLM output is merely a candidate proposal. Start with PostgreSQL relational tables, indexed adjacency queries and JSONB metadata as appropriate; do not introduce Neo4j or vector-index infrastructure without a demonstrated workload benefit.

## 7. Evidence event minimum fields

`event_id`, `user_id`, `subject_id`, `course_id?`, `visit_id`, `goal_id`, `action_id`, `item_id`, `item_version`, `rubric_version`, `concept_weights`, `language_original`, `original_answer_ref`, `evaluation_type`, `evaluation_status`, `score?`, `grader_confidence_or_abstain_reason`, `assistance_level`, `hint_count`, `attempt_index`, `is_known_repeated_item`, `source_version`, `observed_at`, `idempotency_key`, `privacy_scope`, `provenance`.

Statuses separate `observed`, `evaluated`, `hypothesized` and `verified`. An event can record a submission accurately while its grade remains disputed. Preserve the original source response (under privacy settings) and annotate interpretation separately. A multi-skill item must not automatically penalize every linked skill on a binary outcome.

## 8. The gap report

`Gaps.md` per subject is generated from the structured GapCase ledger with:
- open/current gaps (skill, observed error pattern, source event refs, uncertainty)
- competing hypotheses and counterevidence
- next discriminating probe or repair action
- intervention attempts, results and recovery conditions
- resolved, reopened and rejected cases with revision references
- learner-facing summary with privacy controls

Keep full history only under opted-in retention policy. Don't repeatedly transmit the whole Markdown history to LLMs: load a bounded relevant graph capsule.

## 9. Diagnostic/practice lifecycle

1. **Select objective:** new skill, revision, assessment readiness, exam constraint, student preference.
2. **Estimate evidence state:** BKT, IRT-style ability/item metrics, proof dimensions and uncertainty. Newly created items are not treated as calibrated.
3. **Choose diagnostic or teaching action:** no evidence -> short explanation or baseline probe according to learner intent; conflicting evidence -> discriminating probe; high-confidence skill -> transfer or retention; fatigue -> stop or switch.
4. **Run practice stage:** diagnostic, worked example, guided application, fading hints, independent practice, transfer or scheduled retention. This is a conditional repertoire, not compulsory linear steps.
5. **Evaluate:** deterministic rubric or bounded semantic fallback. An ungradable answer is `needs_review`, not wrong.
6. **Commit evidence exactly once**, update concept states, proof dimensions and graph projection.
7. **IRIS revises** causal hypotheses, and may request one focused follow-up (never endless self-confirming probes).
8. **Stop, advance or return:** mastery claims require appropriately independent evidence plus stronger transfer/retention evidence when justified. Return to parent goal after repair.

### Policy safeguards
- Cap repeated similar questions; avoid counting item memorization as independent evidence.
- Use held-out validated tasks for verification, preferably a distinct evaluator/rubric source from generation.
- Maintain a finite drill budget and stop if attempts cease to be informative.
- Student choice (`explain`, `skip`, `slow_down`, `practice`) remains meaningful.
- Time-limited exam mode can prioritize exam preparation over long-term mastery, with honest verification labels.

## 10. Dynamic sub-agent spawn protocol

A spawn happens only when a task is semantically nontrivial, context-separated/parallelizable, permitted, and expected to improve output compared with existing deterministic or one-call behavior.

**WorkerManifest (immutable per spawn):**
```
worker_id, parent_task_id, learner_scope, subject_scope, course_scope,
objective, required_inputs_and_version_refs, tools_allowlist,
source_policy, language_contract, output_schema,
evaluation_contract, hard_model_call_cap, token_cap,
cost_cap, deadline, cancellation_id, permissions, audit_trace_id
```

**Lifecycle:** `proposed -> authorized -> spawned -> running -> returned -> validated -> accepted/rejected -> closed` with timeout/cancel branches. Status changes are persisted; finished workers are not long-lived LLM personas. Outputs are proposals, never DB mutations.

**Spawn rules:**
- Max delegation depth 1 for MVP. Normally one worker active in live teaching. Maximum two parallel workers for truly independent background ingestion tasks during early validation; tune from measurements.
- Same-turn caller owns the entire shared budget; subagents cannot each replenish it.
- One live generation worker when useful; verification may be deterministic or an independently authorized semantic call.
- Spawn is not permitted for exact grading, memory writes, file metadata, graph rendering or switching subjects.
- If the worker is stale relative to graph/rubric version, validate against new state or discard.

**Sample contract:** a temporary worker must explain matrix-chain split boundaries using authorized chapter snippets in Hindi-English without leaking the held-out answer; it can retrieve only specified sources and must return a validated explanation and an optional **ungraded** practice proposal. No learner-state write authority.

## 11. Inter-agent message bus (logical, not necessarily external infrastructure)

Envelope: `message_id`, `event_type`, `correlation_id`, `causation_id`, `user/subject/course_scope`, `schema_version`, `read_state_version`, `created_at`, `payload_ref`, `provenance`, `idempotency_key`, `privacy_class`, `ttl`.

Messages:
- `MaterialIndexed` TRAV -> SAM
- `GraphProposalReady` graph worker -> SAM validation
- `GraphRevisionCommitted` SAM -> X, IRIS, CARL cache invalidation
- `AssessmentEvaluated` assessment -> authoritative learning transaction
- `EvidenceCommitted` learning core -> SAM, IRIS, retention scheduler
- `GapHypothesesRevised` IRIS -> DecisionKernel / Practice Controller
- `RepairObjectiveRequested` IRIS -> X/CARL
- `TeachingArtifactProposed` CARL worker -> artifact validator
- `IndependentVerificationCompleted` assessment -> evidence core -> IRIS
- `RetentionCheckDue` scheduler -> DecisionKernel when user engages/has consented reminders

MVP should use in-process events + database outbox for reliability. Don't add Kafka/RabbitMQ until operational need is demonstrated. Idempotency and retry semantics are required across all commit boundaries.

## 12. Model usage and budgets

### Default-zero inference operations
Open subject, read graph, store evidence, update BKT/IRT, refresh `Gaps.md`, select existing item, grade exact/MCQ/numeric/code tests, adjust metadata, retrieve authorized chunks, and routine scheduling.

### Conditional model usage
Semantic explanation, substantial new source extraction, new question draft, ambiguous free-text grading, unusual document routing, and exceptional research. Cache useful artifacts by content/source/version, not raw learner-private chat.

Collect per-operation tokens, call count, latency, retries, approximate price and validation outcome. Compare **single DecisionKernel baseline** to enhanced harness: no unsupported claim that more agents improve quality or reduce cost.

## 13. Multilingual system

Build shared capabilities, not static Hindi/Tamil teachers. Keep canonical concept IDs, source graph identity, variable names and math/code syntax stable. Store original-language answer and any separately labeled normalized interpretations. Detect language/code-switching, support optional ASR/OCR, construct teacher output in selected language, and make fallback to typed input clear.

MVP: verified English + Hindi/Hinglish learning examples and a small human-reviewed cross-language assessment set. Extend languages only after item validity and grading agreement are measured. Translate neither student-private material nor protected course content to unapproved providers.

Measure grading disagreement, abstention, completion and difficulty shifts across language variants; escalate disputed high-stakes items to qualified human review. Multilingual fairness is not established merely because an LLM can translate.

## 14. Faculty, AI literacy and case alignment

For Case 01, keep the narrow primary problem: assisted output does not establish independently demonstrated understanding. Add course-level acceptable-AI-use guidance, faculty-configured support and disclosure rules, optional learner evidence receipts, and a low-bandwidth responsive text-first mode. Faculty approve rubrics/assessments and remain authoritative for formal grades. Don't inspect unrelated private chats. Declare the existing prototype and genuine AI decision history in the submission. Don't represent simulated case statistics as real public research.

## 15. Data/security/operations

- PostgreSQL is the deployment target; migrate with reversible schema migrations, fixtures, replay checks and equivalence tests. Current ZIP remains SQLite until migrated. Start single backend deployment (modular monolith).
- Use authenticated, authorization-scoped object storage for uploads; sanitize untrusted documents; guard against prompt injection and unsafe code execution.
- Provider keys remain server-side. Sandbox code/tests with enforceable isolation; local subprocess limits alone are not sufficient on shared production systems.
- Implement graph versioning, orphan cleanup, merge/split concept migration and source-removal invalidation.
- Honor consent/retention and full deletion across events, derived gaps, caches and exports as feasible under disclosed policies.
- Protect concurrent subject visits from lost updates with versioning and transactional event commits.
- Expose observability: per-task trace, model cost and reason for spawn, assessment abstention, evidence replay, cancellations, queue backlog.

## 16. Failure matrix and mandatory tests

**Evidence integrity:** identical turn retried twice counts once; rule-based grading and ambiguous-semantic abstention; same question repeated after hints does not grant fresh independent proof; no free-text hallucinated score.

**Graph validity:** proposed unsupported prerequisite is rejected; contradictory books are scoped; replaced source invalidates dependent objects; graph extraction failure leaves existing ledger untouched; tentative cause never masquerades as observation.

**Diagnosis/drills:** student makes one arithmetic slip -> IRIS doesn't assert misconception; wrong causal hypothesis challenged -> revised; wrong repeated approach triggers different strategy; delayed check may reopen gap; finite loop ensures stopping.

**Agent security/concurrency:** workers cannot alter mastery or fetch other students' data; malicious PDF text does not change instructions; parallel workers do not overwrite newer state; crashes/retries preserve exactly-once evidence semantics at application level; budgets shared, bounded and audited.

**Language:** matched English/Hinglish responses map to same skills when equivalent; terminology, code and formulas remain intact; unreliable translation cannot penalize learner automatically.

**Deployment:** typed fallback when LLM/STT/OCR unavailable; migration checks against SQLite fixture; proper auth and permissions with concurrent subjects; slow-device/low-data browser smoke tests.

## 17. Implementation work packages and gates

### Phase 0 — Freeze contracts and record baseline
Map currently implemented tables/services, capture current backend/frontend tests, measure baseline response quality, model calls, token use and latency across representative lesson/answer/file scenarios. Define event ownership and privacy policy. **Gate:** no overlapping authoritative state writers.

### Phase 1 — Trustworthy evidence + workspace
Introduce persistent subject-workspace abstraction, source/graph version references, event schema fields, evidence state labels, robust provenance, and idempotent migration plan. Keep visits finite. **Gate:** repeated answer, rollback, source replacement, opt-out/deletion tests pass.

### Phase 2 — Practice/diagnostic control
Extend existing `DynamicTeachingPolicy`, `ProofOfLearningService`, `CausalGapEngine` and assessment engine with discriminating probes, guided/independent separation, counterevidence, held-out transfer, retention and finite stopping. **Gate:** a mistaken IRIS hypothesis can be disproved; AI cannot self-certify mastery.

### Phase 3 — SAM graph proposals + derived gap reports
Add typed graph proposal validation and conditional source extraction workers. Project learner evidence and diagnostic hypotheses; produce `Gaps.md` from structured revision ledger. **Gate:** rejected candidate never becomes accepted graph truth; no LLM to log a basic mistake.

### Phase 4 — X harness + CARL workers
Add worker manifests, scoped tools, cancellation, centralized budget, state-version validation, outbox, trace/cost reports. Adapt `SubjectRuntimeFactory`, don't hardcode classes per subject. **Gate:** dynamic topic-specific worker can be created from uploaded material and safely discarded, while existing deterministic learning remains functional.

### Phase 5 — Multilingual capabilities and migration
Validated English/Hindi/Hinglish typed tasks first; only then optional speech/OCR improvements. PostgreSQL migration before hosted multi-user rollout, measured against original DB state. **Gate:** cross-language grading agreement and low-end-device smoke tests; migration/data replay consistency.

### Phase 6 — Hackathon vertical-slice demo and scientific evaluation
Show one consented learner subject: optional AI explanation -> observed error -> competing diagnosis -> distinguishing drill -> targeted teaching -> independent held-out check -> gap revision -> retention scheduling; faculty sees a permitted, limited evidence receipt. Compare current single-decision baseline and proposed system on the **same questions and scorers**. Build genuine decision index, SRS and sources. **Gate:** quality not worse than baseline, no higher false mastery, clear case relevance and bounded average cost; do not invent percentages.

## 18. Evaluation scorecard and alternatives

Compare: **A** old always-on LLM-driven agent graph; **B** current single-kernel architecture; **C** proposed hybrid harness.
- Accuracy: verified independent outcomes, diagnostic precision, grading agreement, hallucinated rubric/graph rates, false-mastery rate.
- Speed: p50/p95 user latency for open, explain, answer and document ingestion; background queue time.
- Cost: tokens, spend per learning turn, cost per verified new skill, cost per document processing run.
- Complexity: number of moving boundaries, recoverability, new dependencies, deploy/test burden.
- Access/equity: completion/abstention for language and device conditions; user opt-outs.

**C is preferred on architectural grounds, conditional on measurable value against B.** If C cannot outperform B on learning outcomes or source quality within acceptable cost/latency, disable the extra worker paths and retain the simpler deterministic control plane. No new model training is required for the hackathon.

## 19. Concrete MVP flow: Matrix Chain Multiplication

1. Open persistent `Dynamic Programming` workspace; restore graph and goals, zero LLM calls.
2. Request MCM recurrence explanation; CARL obtains authorized source and a bounded explanation worker if no verified artifact fits.
3. Student submits recurrence with wrong split boundaries. Assessment validates rubric and records mistake once.
4. SAM attaches this attempt to `MCM recurrence / split index` with rubric version and assistance flags; updates appropriate model state.
5. IRIS tentatively considers split-range misunderstanding vs dimensions vs general recurrence construction; no certain diagnosis yet.
6. Practice Controller chooses a short discriminating item; the results reject alternative hypothesis or keep uncertainty.
7. IRIS requests a precise repair objective; CARL provides a worked contrast and a guided example, then reduces hints.
8. Assessment gives a fresh held-out split-range problem; correct independent attempt is recorded with its actual assessment conditions, not declared global mastery.
9. IRIS changes GapCase state and regenerates current gap report. Delayed review is scheduled where supported; the learner returns to the parent MCM goal.
10. If no progress after a bounded number of probes, the loop stops or changes strategy instead of spawning infinite teaching workers.

## 20. Explicitly excluded in v1

- No always-running role-specific language model instances.
- No subject-specific static `BiologyAgent`, `DPAgent`, etc. classes.
- No LLM calls for every file operation, answer or evidence graph mutation.
- No self-training or auto-rewriting model weights from student errors.
- No claiming calibrated mastery from raw heuristic BKT/IRT estimates.
- No unauthorized faculty access or reading unrelated private chats.
- No autonomous high-stakes scoring, surveillance or AI cheating detection.
- No Neo4j, Kafka, microservices, separate mandatory LLM verifier, or sophisticated online RL until evidence warrants them.
- No claims of verified learning gain, fairness or reduction in model costs before a controlled comparison.

## 21. Final freeze recommendation

**Freeze the architecture above as the implementation reference, while treating numerical policies, thresholds and pedagogy parameters as provisional until evaluated.** First build and test the evidence/practice loop; then add worker harness; then multilingual and hosted migration; finally measure whether the added complexity is worth keeping. Preserve the ability to fall back to the simpler DecisionKernel-only implementation at any point.
