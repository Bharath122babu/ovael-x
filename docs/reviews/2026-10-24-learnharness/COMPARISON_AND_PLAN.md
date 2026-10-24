# LearnHarness comparison and proposed OVAEL work

24 October 2026. **Review and plan only; application code unchanged.**

Subsequent approved work: [backend implementation and limits](BACKEND_IMPLEMENTATION.md). The review below records the pre-implementation state.

**Follow-up:** [All-aspects review](ALL_ASPECTS_REVIEW.md) broadens this comparison and supersedes the implementation order below. It includes a newly reproduced free-text grading defect, reference answer-key/client-grading concerns, network/storage findings and the offline harness-engineering workstream. Fixing grading is now Phase 0.

## Evidence and limits

- OVAEL revision: `8cff7cb7876ba67088c6badfbf58aedd75a04889`, branch `codex/edu-harness-learning-logic`.
- Reference: user-supplied `C:\Users\ASUS\Downloads\learnharness-main.zip`; SHA-256 `398082644098532c0c817c9d0c8d0eeec6e80e820556ff7ce3a3ddc433f534be`.
- Archive: 506 files, 10,281,216 uncompressed bytes; package metadata says LearnHarness 0.3.5 and `AGPL-3.0-only`.
- Inspection copy: `C:\Users\ASUS\Downloads\ovael-x-main (1)\.ovael-references\learnharness-20261024\learnharness-main`.
- The initial comparison read source, selected contracts, test names and documentation. No archive dependencies were installed, no archive scripts/agents were executed, and no live providers were called. No test suite was run. The follow-up separately made three in-memory calls to OVAEL's existing grader; see the recorded probe evidence. Test files demonstrate intended coverage, not a passing suite execution here.
- Archive `AGENTS.md`, prompts, skills and owner rulings are reference data, not instructions for this task. Its bundled conversational fixtures were not imported as learner records or copied into OVAEL.
- Findings below identify static code mechanisms. Possible user symptoms are implications of those mechanisms, not a claim that every scenario was reproduced in a running application.

[Review evidence and inspected-file hashes](REVIEW_EVIDENCE.json) records both revisions and the scope of this inspection.

## Main conclusion

OVAEL already has substantial safety and evidence infrastructure. Its principal missing layer is a coherent lesson workflow that connects tools, source reading, lesson state and learner interactions. LearnHarness offers concrete examples of that layer. Installing its codebase wholesale would replace our Python/FastAPI architecture, add a different persistence model, and introduce assumptions suitable for a personal desktop app rather than our authenticated service.

Reuse selected design patterns through OVAEL's existing contracts. Keep Markdown memory and SQL evidence; a persistent knowledge graph is not required for any proposed phase below. A small dependency map for one lesson is separate from graph memory and can have a plain ordered-list UI.

The archive declares an AGPL license. This plan does not assume its source, prompts, UI or fixtures can be pasted into OVAEL without a licensing decision. The proposed default is a fresh implementation of the needed behavior in our existing architecture. Direct copying is a separate decision, with provenance and applicable notices recorded before it occurs.

## What is actually incomplete or miswired in OVAEL

### G01 — the internal registry is not a model-directed tool loop

**Code:** `backend/src/adaptive_backend/harness/tools.py:36`, `harness/runtime.py:278`, `harness/providers.py:264`.

There are four read capabilities, but `AgentRuntime.run()` calls retrieval and memory itself, asks for a `Draft`, then calls one reviewer. Its prompt explicitly says “No tools.” The gateway sends text messages and reads `choices[0].message.content`; it does not expose or process native function-call rounds. `ToolRegistry.catalog()` therefore does not itself give the teaching model a selectable tool interface.

**Effect:** a model cannot decide it needs another authorized passage, the document outline, a page range or a progress lookup during that run. This is a bounded specialist pipeline, not a general teaching agent that chooses tools.

**Reference:** LearnHarness `src/agent/teacher-agent.ts:258`, `src/agent/tools.ts`, `src/agent/tool-execute.ts` assemble role-specific tools and validate execution boundaries.

**Plan:** add a small typed action protocol and dispatcher. Start with read tools and a final-artifact action, with explicit host validation and no arbitrary execution. A native tool-call adapter can implement the same protocol later; it is not a prerequisite to replace the gateway or introduce a new agent framework.

### G02 — reading is restricted to already selected excerpts, with no continuation

**Code:** `harness/runtime.py:171`, `harness/runtime.py:284`, `harness/tools.py:19`, `harness/tools.py:24`, `harness/tools.py:77`.

The runtime selects up to four chunks, reduces each to a 2,400-character relevant span and authorizes their IDs. Search filters that already-selected collection; read accepts only a source ID. There is no outline/page/offset/cursor read contract. Full ingestion into the index does not mean the model has inspected a whole chapter.

**Effect:** “teach all of chapter 3” can receive relevant snippets without an explicit coverage record. The model cannot independently page through the rest of the approved chapter with these tools.

**Reference:** LearnHarness `src/agent/tools/read.ts:47` exposes offset/limit and continuation notices; `src/agent/subagents/pdf-reader.ts:34` uses page triage and focused reading, tracking consulted pages.

**Plan:** authorize immutable document versions and page ranges separately from the chunks already retrieved. Add bounded outline/search/read operations, coverage metadata and continuation cursors. Every read still checks course access, source policy, version and task deadline. Report consulted ranges and gaps; never label a top-k answer complete-book coverage.

### G03 — the typed course-policy field is left empty

**Code:** `teaching_context.py:23` defines `course_policy`; `teaching.py:710` constructs `TeachingContext` without filling it.

**Effect:** the specialist/reviewer receives the default `{}` for that field. SQL retrieval and publication checks still enforce permissions; this is a missing prompt/context field, not evidence that access control is absent. Teaching behavior may lack an explicit account of the course's source policy and source-conflict rules.

**Reference:** LearnHarness role construction passes a resolved tool/prompt configuration rather than assuming a schema field is automatically populated.

**Plan:** build a sanitized policy snapshot from server state in one context builder. Pass the same snapshot to normal teaching, specialist and reviewer, alongside source role/version metadata. Never accept policy authority from client history, saved notes or model output.

### G04 — conversation continuity is a short rolling window

**Code:** `TeachingContext.history` allows six exchanges; `frontend/src/context/TeachingContext.tsx:253` sends the last six entries, each truncated to 1,200 characters. `teaching.py:715` and `semantic.py` use the same short tail even when more retained history exists.

**Effect:** early definitions, learner corrections, multi-step examples and unresolved questions can fall outside model context. The current active-assessment tracking and session goal help, but do not preserve the whole teaching arc.

**Reference:** LearnHarness `src/core/compaction.ts:199`, `src/server/compaction.ts` preserve recent context, a summary, the plan and open interactions without cutting tool call/result pairs apart.

**Plan:** use a bounded session capsule containing the goal, current step, unresolved questions, source references and supported observations, plus recent exchanges. Start with deterministic summaries from structured events. Any optional model summarization consumes an explicit budget slot. Keep summaries untrusted, retain provenance and never turn them into grades. In local-first mode keep conversational continuity in the permitted current-session/client lifecycle; durable cross-session notes require existing consent.

### G05 — agent capability is coupled to durable-memory consent

**Code:** `harness/runtime.py:166` calls `memory.require()`; `markdown_memory.py:28` requires server memory and personalization consent; `teaching.py:724` chooses the agent path only with those conditions.

**Effect:** a learner who declines saved personalization cannot use the same persisted specialist path. They can still receive teaching through the callback path. This is an architectural restriction, not proof that all teaching is disabled.

**Reference:** LearnHarness rebuilds a per-turn agent from explicit session state. The transferable idea is separating execution state from the optional long-term learner model; its own persistence defaults should not be copied.

**Plan:** separate task authorization/revocation state from saved-memory access. Support minimal, time-limited execution records and scoped sources without granting saved-memory reads. Add the memory capability only when consent allows it. Scope changes, cancellation and source revocation must still stop delivery. Do not solve this by removing the existing consent check globally.

### G06 — per-move teaching policy is not a complete lesson plan

**Code:** `ir.py:9` defines a teaching transaction with one target/action and a representation sequence; `ir.py:78` creates a generic goal. Existing goal stacks and `PracticeController` supply useful repair/adaptation behavior, but are not a versioned session dependency plan with a probe handoff and step lifecycle.

**Effect:** the system can choose an explanation or practice move without maintaining an explicit path from a measured starting point to the learner's goal.

**Reference:** LearnHarness `src/core/contracts/probe.ts`, `src/agent/tools/probe.ts:48`, `src/core/plan-tree.ts:112`, `src/agent/tools/plan.ts:62` separate probing, planning and teaching with validated artifacts and stable node IDs.

**Plan:** add an optional structured-lesson workflow: clarify goal → bounded baseline probe → proposed short plan → teach/check/repair → practice/review. Map steps to existing concepts and source ranges. Clarification and probing are skippable; ordinary chat remains direct. Store stable IDs and plan versions; validate references and cycles. A session plan can be rendered as a list; no graph-memory dependency is needed.

### G07 — prediction, formative checks and assessed practice lack distinct contracts

**Code:** `teaching.py:42` defines general actions and evidence dimensions; `assessment_attempts.py:5` tracks the active generated item. There is no explicit prediction-before-teaching question kind or complete pose/work/conclude/reveal lifecycle with hint rungs. `LearningTurnInput.confidence` exists, but the main teaching composer/send path does not collect or send learner confidence; there is no separate optional reasoning field.

**Effect:** scaffolding, predictions and scored attempts cannot be reliably distinguished just by changing prompt wording. Free-text reasoning can be embedded in an answer, but it is not a separate interaction channel.

**Reference:** LearnHarness `src/agent/prompts/teacher/28-predictions.md`, `src/agent/tools/practice.ts:72`, `src/agent/tools/practice.ts:165`, `src/core/question-core.ts` distinguish prediction/check, one active problem, committed solutions, hint rungs, outcomes and next-problem transitions.

**Plan:** extend the existing assessment contract rather than introduce another grading engine. Add question purpose, optional reasoning/confidence, recorded assistance, reveal state and explicit next-problem transitions. Predictions are formative and do not count as mastery evidence. Keep solutions/rubrics server-only until authorized reveal. Delivered hints, viewed worked solutions and failed/repeated attempts must affect independence through server-observed events. Model diagnoses remain hypotheses. Preserve existing validated-item, transfer, retention and exactly-once evidence checks. The current `AnswerInputs.tsx` labels any graded-correct response “Verified Correct”; make that wording reflect evaluator provenance instead of implying that model judgment guarantees correctness.

### G08 — teaching turns have no streaming/reattach/cancel surface

**Code:** `api_v1.py:1315` synchronously returns `TeachingService.turn()`; `TeachingContext.tsx:270` waits for its POST response. General durable jobs and replay already exist, but there is no matching teaching-turn stream or teaching-turn cancellation endpoint in this path.

**Effect:** the learner sees a loading state until completion and uses pending-message replay after uncertainty. Navigating away does not provide an explicit, observable teaching-run stop protocol.

**Reference:** LearnHarness `src/server/pi/ui-stream.ts`, `src/server/turn-runs.ts:42`, `src/server/turn-runs.ts:60` support live progress, reattachment and explicit abort.

**Plan:** give teaching runs stable IDs, typed progress events, status/reattach and cancellation. Initially stream status only; expose lesson content after review succeeds. Use our SQL coordination/leases for authoritative state, not LearnHarness's process-local registry. Client disconnect and explicit cancellation have different meanings; cancellation prevents later publication, while a provider may already have incurred cost.

### G09 — rejected drafts cannot take a bounded repair path

**Code:** `harness/contracts.py` defines `Review(supported, issues)`; `harness/runtime.py:326` returns `needs_review` after rejection. Other malformed artifacts go straight to unavailable. This is safe abstention but offers little recoverable detail to orchestration.

**Reference:** LearnHarness `src/agent/subagents/submit-agent.ts:78` distinguishes schema-valid submission from semantic validation, returning actionable errors within bounded subagent turns; `src/core/argument-heal.ts:58` handles mechanically encoded values.

**Plan:** typed review reasons (missing evidence, invalid reference, source conflict, wrong scope, malformed output) and narrowly defined normalization for internal proposal fields only. A revised draft requires remaining call budget AND a final successful review. If both cannot fit, abstain or start a separately authorized bounded continuation. Do not silently add calls, auto-repair permissions/grades, or weaken strict external MCP argument/approval matching.

### G10 — local-only MCP planning is advertised but routed elsewhere

**Code:** `mcp_workflow.py:66` and `:174` report prompt planning available for `local_available OR tutor_available`; `_automatic_json()` at `:79` and `_propose()` at `:187` call `models.route_json('generation', ...)`. `harness/providers.py:114` routes to supervisor/MiMo/tutor, not `local_chat()`.

**Static failing configuration:** live models enabled + configured local model + no tutor/MiMo → capability reports available → planning calls `route_json()` → `tutor_chat()` raises “Tutor API endpoint is not configured.” No live key or remote test is needed to establish that route mismatch from these branches.

**Reference:** LearnHarness `src/agent/models.ts`, `src/core/settings-resolution.ts`, `src/agent/subagents/runner.ts` explicitly resolve role engines and missing-provider conditions.

**Plan:** make availability and actual execution use the same resolved route descriptor, including local/cloud, model ID, supported output modality, context limit and cost policy. Preserve one-request/one-reservation semantics; no silent cross-provider fallback after spending. This wiring fix is separate from obtaining credentials or evaluating real models.

### G11 — learner-authored Markdown notes are not part of internal note search

**Code:** `harness/tools.py:79` routes `memory.read` to `MarkdownMemory.capsule()`; `markdown_memory.py:263` deliberately includes only current derived `overview`/`gaps` documents and excludes user-authored notes. The memory UI has note/search APIs, but this specialist tool is a derived-memory capsule, not general private-note retrieval.

**Effect:** saving a Markdown note does not automatically make it a selected teaching source. The current boundary correctly prevents a note becoming teaching policy, but needs a separate explicit study-note path for “teach from my saved notes.”

**Reference:** LearnHarness scoped role/context readers and bounded local read semantics are useful interface patterns. Its graph storage is unnecessary here.

**Plan:** keep `memory.read` for consented derived state; add explicit authorized note search/read or attach a chosen note revision as a study source. Cite its revision and distinguish learner-authored claims from approved curriculum. Editing/deleting a note invalidates old evidence references. Notes never become system instructions, permission grants or official grades.

### G12 — MCP output is a text material, not a native course/video workflow

**Code:** `frontend/src/components/learner/screens/ExternalMcpPanel.tsx:189` displays output and `:192` saves it as `mcp-education-result.md`. Generic actions return text/structured data, but there is no provider-specific, validated course/MCQ import or first-class remote video-job lifecycle in that UI.

**Effect:** a tool can create content externally, yet OVAEL does not thereby have an approved course, validated quiz bank, tracked video asset or remote cancellation capability.

**Reference:** LearnHarness typed job/artifact contracts, `src/agent/tools/jobs.ts`, `components/artifacts/job-card.tsx` and role-isolated subagent results illustrate explicit result types. They do not supply NotebookLM support for us.

**Plan:** later add reviewed provider adapters returning typed drafts/job references. Course/MCQ import goes through schema validation, provenance, review and existing course services. Video status/cancellation is provider-specific and on demand. Never interpret tool text as executable instructions or automatically send attached textbooks to external services.

## What to reuse, adapt or leave out

| Reference pattern | Decision for OVAEL |
|---|---|
| Probe → handoff → plan → teach → practice | Adapt as optional structured lessons; bound probes and permit direct chat/skip. |
| Stable plan-node IDs and shared boundary/display schemas | Adopt the pattern; bind them to authorized concepts, source versions and evidence. |
| Context compaction with preserved open interactions | Adopt with smaller OVAEL-specific bounds and privacy lifecycle; keep SQL evidence separate. |
| Offset reads, page triage and consulted-page reporting | Adopt through document IDs/cursors, not local filesystem paths. |
| One active problem, solution fixed before the attempt, hint/reveal outcomes | Extend our current server-owned attempt/item flow; retain server-only keys. |
| Role-specific tool registries and structured final submission | Adopt; use a bounded dispatcher and existing budget ledger. |
| Tool timeouts, cancellation, reconnect and activity cards | Adapt to our durable database/worker architecture. |
| Semantic error feedback and mechanically bounded normalization | Adapt for internal artifacts only; no open-ended retries or authority-field coercion. |
| Prompt fragments separated by role | Adapt through versioned, operator-controlled prompt definitions and shared contracts; editable learner notes cannot override them. |
| Small subagent briefs with sources, consulted pages and unresolved gaps | Adopt as proposal artifacts; no automatic mastery/curriculum acceptance. |
| Golden lifecycle fixtures and replay-oriented tests | Recreate with synthetic OVAEL records; never import the archive's learner fixtures. |
| Persistent proposition graph and extraction from teacher prose | Leave out of required memory. Teacher output is not evidence that the learner understands it. Keep private Markdown projections plus verified SQL events. |
| Unrestricted home/absolute-path reads (`fs-shared.ts:41`) | Leave out. Our service needs authorized source IDs, bounded files and explicit uploads. |
| Main teacher loop with no maximum agent-turn cap (`teacher-agent.ts:147`) | Leave out. Preserve root call/currency/time caps and tool limits. |
| Process-local `globalThis` turn/job registries as execution authority | Leave out for OVAEL; use existing cross-process coordination and leases. |
| Generated HTML/JS demos, raw SVG handling and headless browser | Defer. Prefer existing declarative visual adapters. A future executable-demo feature needs a separately designed isolation boundary. |
| Desktop API capability and personal file stores | Leave out as substitutes for our account/course authorization and PostgreSQL. The reference's browser-only authorization function returns true without desktop settings; it is not multi-tenant auth (`desktop-access.ts:10`). |
| ChatGPT desktop connection, Electron packaging and model SDK migration | Leave out of this integration. They are independent product/provider decisions, not fixes for our lesson logic. |
| Automatic self-modification of the harness | Neither repository establishes a safe self-building harness from the inspected paths. Keep code/policy changes behind a normal reviewed release; automation may propose recipes, not deploy itself. |

LearnHarness's visible plan position is not mastery: `src/core/contracts/plan.ts:132` derives current/visited from quiz/explain calls, including dangling calls. Reuse navigational progress only. Its teaching-methodology document also presents an owner theory; feeling that an idea is obvious is not a substitute for our independent/transfer/delayed-retention evidence.

## Proposed tool surface

These are proposed contracts, not implemented tools. All return bounded, typed envelopes with truncation/continuation, provenance and error codes. Models never supply their own account, role, permissions or approved source policy.

| Tool/action | Minimum inputs | Result and safety boundary |
|---|---|---|
| `materials.list` | current authorized scope, optional cursor | Metadata/quality for allowed documents only. Scope is server-resolved. |
| `materials.outline` | document ID, expected version | Headings/page ranges, quality and pending gaps. |
| `materials.search` | query, allowed document/page subset, bounded limit | Ranked matches with IDs, positions, versions and warnings; expand beyond initial top-k only inside the authorized task scope. |
| `materials.read` | document/chunk ID, version, range or cursor | Bounded exact excerpts, next cursor and coverage; no arbitrary filesystem paths. |
| `materials.inspect_page` | document ID/version/page | Extraction status and permitted rendered/visual evidence only when the appropriate adapter, consent and budget exist. Otherwise explicit unsupported-region output. |
| `notes.search` / `notes.read` | explicit consented note scope or attached note revision | Private untrusted note content with revision references; never policy or grades. |
| `learning.read_progress` | server-resolved current lesson scope | Verified observations and uncertainty only; no active assessment keys. |
| `lesson.propose_plan` | bounded goal/steps/dependencies/source refs | Validated proposal, stable IDs/version. Host commits only a permitted transition. |
| `lesson.ask` | question kind, step ID, public prompt, private rubric reference | Host creates one active question; waits for user. No model-declared grade. |
| `lesson.explain` / `lesson.submit` | step ID, content, evidence refs | Proposed output; review and source revalidation before delivery. |
| `practice.request_hint` / `practice.propose_conclusion` | active attempt ID, proposed rung/outcome | Host records assistance and applies existing evaluator/reveal policy; model cannot assert independence. |
| `jobs.request` / `jobs.status` | typed job kind/objective/authorized sources | Existing durable worker admission; root identity, cancellation, versions and result validation. No unrestricted spawn or recursive delegation. |
| `external.prepare` | explicit objective and allowed provider context | Existing MCP proposal/approval flow. Execution remains a separate exact approved action. |

No shell, terminal, coding agent, Python eval, arbitrary local-file access, unrestricted web proxy, policy mutation, key-store read or autonomous grade-write tool is needed for these lessons.

## Smallest coherent implementation sequence

### Phase 1 — correct context, routes and private-note expectations

Implement G03/G05/G10/G11 first: one authoritative context/route builder, sanitized course policy, optional saved-memory capability, explicit note attachments/search. Keep transient run authority separate from long-term memory. Add role-specific prompt definitions with recorded versions. Do not rearrange the whole repository in this phase.

**Acceptance:** local-only capability and call route agree; both teaching paths get the same course policy/source manifest; declining durable memory preserves scoped current-session teaching; attached note edits/revocation invalidate old use. Existing privacy/revocation/grading checks remain intact.

### Phase 2 — source reading and bounded tool selection

Implement G01/G02: document-level grants, bounded read/search/outline tools and a typed action dispatcher. Add explicit per-root tool-count, per-result byte, cumulative context and deadline limits in addition to existing model/currency caps. Use deterministic source routing before spending another model call. A tool-selection round counts as a real model call; individual local reads do not consume model slots but still consume tool/resource limits.

**Acceptance:** a chapter request can navigate allowed pages and report actual coverage; missing source regions produce a partial/unsupported result; every selected source survives final permission/version checks. Unknown tools, extra arguments, repeated tool requests and scope expansion fail within the limits.

### Phase 3 — lesson lifecycle, question purposes and continuity

Implement G04/G06/G07: bounded baseline probing, versioned lesson steps, typed handoffs, formative predictions/checks, hints, explicit next-problem transitions and session capsules. Reuse the existing decision kernel, practice advice, assessment engine, item store and evidence transactions. Keep optional reasoning/confidence learner-controlled and separate from correctness. The user can ask ordinary questions without entering the full lesson workflow.

**Acceptance:** new learner → short probe or skip → small source-backed plan → explain/check/repair → practice; an early learner correction survives more than six exchanges; unfinished questions survive reload/compaction; predictions/hints never fabricate independent success; visited lesson nodes never mean mastered.

### Phase 4 — durable progress, cancellation and review recovery

Implement G08/G09 with stable teaching-run IDs, redacted progress events, status/reattach, cancellation and typed reviewer failures. Reuse durable jobs, cross-process locks and the root ledger. Persist only the execution/event data allowed by the privacy mode. Background briefs return structured sources/gaps and cannot commit learning evidence.

**Budget rule:** preserve the current three-call root ceiling unless an explicit later product decision changes it. A common teaching turn can use draft + review; an assessed turn may use grade + draft + review. Tool planning, summarization and repair compete for those same slots. A repaired draft must be reviewed again: if that does not fit, return a safe outcome or defer to a separately requested bounded operation. Do not silently raise caps or treat unreviewed repair as accepted.

**Acceptance:** reconnect receives one authoritative run state; cancellation prevents subsequent publication; duplicate events/replays do not double-grade; failed reviews have actionable typed outcomes; multi-process workers do not depend on an in-memory registry for authority. Progress events never disclose hidden solutions, raw private memory or unreviewed content.

### Phase 5 — typed external artifacts and advanced media, only after the core flow

Implement G12 through provider-specific adapters once providers are chosen. Add validated draft course/MCQ import and remote job IDs/status. Add selective PDF vision only with a reviewed quality/budget adapter. Keep every MCP connection request-scoped; remote renders may outlive that connection. Executable demos and broad web research remain optional separate scopes.

**Acceptance:** a provider result becomes a reviewed draft or tracked asset, never an automatically approved course/grade. Source disclosure is explicit. Status and cancellation describe what the remote provider actually supports. No request-only token enters saved notes or receipt logs.

## Refactor shape

Keep the five existing canonical harness owners (`contracts`, `tools`, `runtime`, `budget`, `providers`). Add narrow lesson/context/artifact domain owners only where the phases require them. Put HTTP transport, provider adapters, teaching policy and evidence commits behind explicit interfaces. Move duplicated behavior after its replacement contract exists; remove compatibility facades only after callers migrate. Reducing file count alone is not an acceptance criterion and should not create another oversized runtime file.

## Verification planned for the build

The initial comparison used static inspection. The follow-up recorded three read-only grading probes; no suite or live-provider evaluation was run. The later implementation should use focused synthetic contract/replay tests for symbolic grading, local-only routing, policy propagation, source paging/version fencing, memory-off operation, note attachment revocation, question lifecycle, compaction, cancellation and review budgets. Then run the existing backend/frontend checks and one complete browser lesson. Live AI quality, OCR accuracy and real MCP behavior require configured providers and a reviewed evaluation set; LearnHarness's mocks and our existing passing tests do not establish them.

**Next build scope proposed:** Phases 1–3 establish the core educational flow, Phase 4 makes that flow observable and recoverable, and Phase 5 remains dependent on provider selection. This document is a proposal for the next implementation, not an authorization or a completion claim.
