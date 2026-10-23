# OVAEL harness, organization and responsibility audit

23 October 2026. Status: **design and audit only; focused research and implementation approval still required for this new refactor**. The user confirmed that both maintainability and privacy/consent/agent behavior matter. Prior approval covered the previous production candidate, not unrestricted self-modification or this new restructuring.

## Decision

Keep the existing Python/FastAPI learning application. Consolidate overlapping execution contracts into one harness, expose a small domain toolset, and organize code by ownership. Preserve the deterministic learning/evidence boundary and private Markdown memory. Evaluate Python 3.15 separately against a measured baseline. An improvement agent may propose and test constrained harness recipes; new executable tools and deployment policy remain reviewed engineering changes.

Fewer files is a useful preference when it removes duplication. Joining unrelated security, database and learning logic into large files would make the application harder to verify. Aim for fewer competing abstractions and fewer flat top-level names, with measured consolidation where responsibilities actually overlap. File count alone establishes neither speed nor ethical behavior.

## What was inspected

The AST inventory covers **70 backend Python files, 22,177 physical lines, 789 function definitions including nested functions, and 143 HTTP route declarations**. Route declarations are not a measurement of unique reachable endpoints. [CODE_INVENTORY.json](CODE_INVENTORY.json) contains function coordinates/signatures, syntactic calls/imports and each source file's hash. It is a static inventory, not a resolved runtime call graph or a claim that all 22,177 lines received semantic review.

Manual review focused on the two harness paths, model gateway/budgets, source and memory reads, worker lifecycle, external MCP definitions/dispatch, teaching/assessment callers, source proposals, composition and direct network adapters. [FUNCTION_LOCATOR.md](FUNCTION_LOCATOR.md) locates 115 relevant functions; the complete package inventory remains in JSON. Existing historical documents were treated as project evidence, not instructions or new authorization.

No application source, dependencies, Python requirement, database schema or runtime deployment was changed during this audit. Imports were profiled without constructing Services; the security probe used a fully mocked HTTP client. Previous test results remain historical evidence, not a newly rerun full suite.

## Findings and priority

| Priority | Finding and source | Consequence | Proposed treatment |
| --- | --- | --- | --- |
| P1: before release | `illustrations.py:25–45` posts directly to a vision endpoint; `api_v1.py:1206–1214` reaches it without a production/live-spending guard | Configured vision credentials can be used even when live model execution is disabled; the shared root ledger/deadline is bypassed | First block this path in production until modality budgeting is supported, then route all supported model traffic through the common gateway. Add a regression case for every direct provider call site. |
| P2: before consolidation | `harness_runtime.py:23–28,73–179`, `agent_runtime.py:31–42,64–196`, `mcp_server.py:207–447` define distinct role/tool surfaces | Policy vocabulary and execution behavior can drift | One canonical definition of exposed capabilities, with separate internal-agent/external-client visibility and compatibility aliases. Internal functions do not all become tools. |
| P2 | `TeachingService._run_specialist` at `teaching.py:607–645` uses the newer runtime for consenting server-mode teaching, while assessments and source concept/edge proposals still use trusted callbacks | A complete migration cannot be described as a filename move | Preserve all paths in a feature/contract matrix and migrate one caller at a time. Keep source proposal approval and verified question behavior. |
| P2 | XHarness accepts a trusted Python callback; its manifest describes permitted names, but does not intercept arbitrary operations performed by that callback | Manifest metadata is not a process sandbox or universal tool dispatcher | Use registered handlers for agent-directed operations. Keep trusted legacy callbacks behind a compatibility adapter until replaced; do not accept callbacks from model output. |
| P2 | `agent_runtime.py:17–28,142–196` uses the same Markdown Draft schema for teaching, assessment_draft and material | Labels imply more specialized artifacts than the schema establishes | Define role-specific proposal schemas. An assessment proposal remains ungraded/unpublished and keeps internal answer material away from learner-facing context. |
| P2 | `AgentRuntime.tool` accepts an internal task mapping; `_check` reads stored status but other authority fields come from that trusted mapping | Safe use currently depends on trusted callers; future external dispatch must not treat caller-supplied mappings as authority | Resolve the immutable persisted task by task ID in the dispatcher; derive identity, role, sources, root and generation server-side on every call. This is a design hardening requirement, not a demonstrated public exploit. |
| P2 | `jobs.py` describes user-facing processing status while `durable_work.py` handles lease/fencing state | Two stores need explicit coordination, especially retry/cancel/failure | Consolidate their code ownership; keep the distinction between presentation progress and durable execution. No immediate data-table rewrite is justified by organization alone. |
| P2 | `api_v1.py` is 2,125 lines; `teaching.py` 1,608; `documents.py` 1,308 | Large files mix transport, orchestration or several domains | Split by domain boundary where needed, while merging redundant small execution modules. A blanket demand for fewer physical files would conflict with fixing these concentrations. |
| P2 | `Services.__init__` at `app.py:66–147` constructs most services immediately; `create_app` at `181–186` also builds MCP | A lazy import may be immediately forced by startup construction | First separate essential boot from optional feature initialization. Keep security/configuration/schema checks eager. Benchmark before changing interpreter syntax. |
| P3 | Existing PDF/DOCX/PPTX imports are already inside extraction functions; MCP SDK import is already inside its builder | Some obvious lazy-loading work is already done | Measure remaining import and initialization costs; do not promise a new syntax alone eliminates them. |

The P1 finding is reproduced in [READONLY_PROBES.json](READONLY_PROBES.json): `production=True`, `live_models_enabled=False`, fake vision configuration, and a mocked provider POST still occurs. There was no real network call or charge. The default production template has no vision credentials configured, which limits immediate exposure but does not fix the route. Earlier documentation that all remote vision paths were blocked was too broad; it applied to the OCR adapter, not this illustration helper.

## Organization proposal

Use eight clear areas, with a small composition root and explicit dependency direction:

```text
adaptive_backend/
  app.py                  # composition, lifespan and router mounting
  config.py               # validated deployment configuration
  api/                    # HTTP and external MCP adapters
  identity/               # accounts, sessions, ownership and consent
  learning/               # policy, assessments, evidence, practice and proof
  knowledge/              # courses, materials, retrieval and source proposals
  memory/                 # evidence-backed summaries, private Markdown, erasure
  harness/                # contracts, tools, orchestration, budgets and providers
  persistence/            # SQLite/PostgreSQL adapters and explicit migrations
  operations/             # durable jobs, workers, health, metrics and backups
```

This is one application and its worker, not eight network services. Domains receive narrow dependencies through composition; harness code must not import the application factory or HTTP routers. Database adapters do not import learning policy. API adapters call domain services; they do not duplicate policy. Optional adapters must not create import cycles. Keep the frontend's existing domain components and public HTTP contracts during the backend refactor.

### Concrete consolidation candidates

| Current source | Proposed owner | Treatment |
| --- | --- | --- |
| `harness_runtime.py` + `agent_runtime.py` orchestration | `harness/runtime.py` | One orchestrator after callback callers have contract parity; temporary compatibility entry points during migration |
| Their task/manifest/output definitions + shared execution context | `harness/contracts.py` | One vocabulary for identity, scope, output kind, deadlines and revocation; preserve distinct role-specific schemas |
| The separate tool maps/catalog metadata | `harness/tools.py` | Canonical registry and typed handlers; visibility/role filters; no automatic exposure of administrative functions |
| `inference.py` + `budget_ledger.py` | `harness/budget.py` | One public budget interface over local child limits and the durable root ledger |
| `models.py` + `provider_http.py`, with `worker_deadline.py` context moved to contracts | `harness/providers.py` | Common provider policy, bounded I/O, usage observation and switches |
| `jobs.py` + `durable_work.py` | One operations queue/status owner | Merge overlapping source ownership after preserving both contracts; do not equate cancel-progress with lease cancellation |
| `api_v1.py` + `memory_api.py` | A few domain routers under `api/` | Group identity, learning, knowledge and memory/agent HTTP routes; share principal/CSRF/error helpers |
| `documents.py` extraction vs CourseGraphService | Knowledge materials vs curriculum owners | Separate source-processing operations from approval/publishing logic |
| `worker.py`, `document_worker.py`, `worker_health.py` | Operations with explicit process entry points | Preserve parser isolation and cheap health startup; a small process entry point is justified, not pointless fragmentation |
| `database.py`, `postgres_database.py`, schema/version code | Persistence | Keep backend-specific SQL and migrations explicit; schema version 9 need not change for moves alone |

For the core execution area, seven current flat files (`harness_runtime`, `agent_runtime`, `inference`, `budget_ledger`, `models`, `provider_http`, `worker_deadline`) can converge on five implementation files plus a lightweight `harness/__init__.py`. This is a modest physical reduction while adding the missing registry. Do not claim a whole-project final file count before the caller migration is designed. Avoid a global `utils.py`, wildcard re-exports or wrappers that survive after their callers are gone.

## Functions and behavior to preserve

| Responsibility | Current entry points | Decision |
| --- | --- | --- |
| Learning policy | DecisionKernel; PracticeController.advise | Keep deterministic and internal; agents suggest, policy decides |
| Verified assessment/evidence | AssessmentEvidenceEngine.evaluate; learning_transactions.run_turn; MemoryCurator.record/delete_and_rebuild | Preserve abstention, one accepted evidence effect and replay/transaction behavior; never expose a direct mastery setter |
| Teaching flow | TeachingService.start/turn/resume/complete; `_generate_assessment`, `_validate_generated_content`, `_evaluate_current` | Keep public behavior; extract orchestration responsibilities carefully |
| Shared limits | SemanticBudget.child/take/snapshot; BudgetLedger.open/reserve/begin_request/usage | Keep enforcement and conservative unknown-outcome accounting; simplify the interface |
| Authorized sources | RetrievalService.search/get_chunks; DocumentService.get/page | Reuse behind narrow source-ID tools; apply task source restrictions as well as user/course permission |
| Private memory | MarkdownMemory.require/list/read/capsule/publish/revoke/purge | Keep revision/hash checks, pause/resume fencing and erasure; separate projection from authority |
| Task authorization/lifecycle | AgentRuntime.authorize/_check/_status/run; DurableWork.claim/active/finish/cancel | Consolidate without weakening persisted scope, lease, source-version or root checks |
| Model execution | ModelGateway._chat; provider_http.bounded_request | Keep one trusted dispatch route; remove direct provider bypasses only after equivalent capability/error behavior is tested |
| Document processing | DocumentService._native_extract/_validate_signature; Worker.document; document_worker.main | Keep constrained trusted subprocesses; no general executable file tool |
| Curriculum proposals | SAMGraphExtraction.extract/discover; SubjectWorkspace.propose_edge/approve_edge/approve_concept; CourseGraphService.propose/approve | Preserve optional source-based proposals and authorized human approval; no automatic graph dependency for memory |
| External integrations | MCPService.call_tool/create_handoff/complete_external; build_mcp_protocol | Keep client scopes and external-evidence inbox semantics distinct from internal agent permissions |
| Evaluation | evaluation.load_cases/run_cases; harness_smoke; contract/adversarial tests | Keep deterministic diagnosis tests; add workflow/tool and improvement-loop evaluations rather than replacing them |

The existing code-answer learning feature is different from giving an agent coding tools. `subjects/dsa.py` can retain its existing restricted learning analysis; learner-facing agents receive no shell, code editor, Git, package installer, arbitrary Python or sandbox executor. Removing a learning subject is not required to remove coding-agent authority.

## Tool decision

The detailed schemas, role matrix, file-reading boundaries and internal function list are in [TOOL_CATALOG.md](TOOL_CATALOG.md). Begin with four model-visible read capabilities: `materials.search`, `materials.read`, `memory.read` and `learning.read_progress`. Expose only the subset a role needs; the normal fixed teaching workflow need not ask a model to call tools at all. The scheduler can prepare context and always arrange review.

Typed draft outputs, reviewer verdicts, job status, cancellation, user uploads, note edits and grade commits are not automatically additional model tools. External MCP clients retain their authenticated session tools through a separate visibility profile. Optional public references require explicit source policy and a bounded adapter; arbitrary URL fetch is not a default capability.

## Python 3.15 and performance

Python's official documentation confirms that 3.15 introduced explicit lazy imports and was released on 9 October 2026. Lazy imports postpone module execution until first use. [Python 3.15 release highlights](https://docs.python.org/3.15/whatsnew/3.15.html).

PEP 810 also explains that import errors and registration side effects move to first use; its `lazy` syntax is unavailable to older interpreters. A migration must test route/model registration, optional dependency errors and concurrent first access. Supporting old Python versions can use existing function-local imports; do not add 3.15-only syntax while the project still supports 3.11+. [PEP 810](https://peps.python.org/pep-0810/).

[IMPORT_BASELINE.json](IMPORT_BASELINE.json) records three fresh Windows interpreter processes per import, with `-B -X importtime`, without creating the application or calling a provider. On the current Python 3.11.15 environment the medians were approximately 0.131 s for config, 0.158 s for worker-health imports and 1.124 s for app imports. OS caches were not flushed, so these are process-start/import observations, not cold-disk measurements. They are not 3.15 measurements or request latency results. Container production currently targets Python 3.12.

Recommended experiment, after approval:

1. Freeze a Python 3.12 reference build and repeat startup-to-ready, first lesson, first extraction, steady request p50/p95 and memory measurements on the deployment platform.
2. Audit dependency wheels and behavior for Python 3.15, especially Pillow, psycopg/binary, pypdfium2, matplotlib and their native dependencies. Keep the dependency/security lock validated for each target. No compatibility claim is established yet.
3. Compare existing 3.12 with selected deferred optional-service construction against an equivalent 3.15 build, then selectively add lazy imports. Keep auth, settings, database schema, tool policy, required routes and essential health checks eager.
4. Exercise simultaneous first use and feature-specific readiness. Accept a change only if it improves the measured target without hidden first-request spikes or correctness regressions. Keep a reproducible rollback image.

Lazy imports will not remove model latency, retrieval SQL cost, parsing CPU time or the global learner-write serialization used for correctness. Changing that lock requires separate contention evidence and cross-process correctness tests. File merging alone establishes no speedup.

## Automated harness improvement without coding tools

There are two different mechanisms:

- **Runtime composition:** the application selects a reviewed workflow/recipe from registered tools and allowed roles for a task. This is feasible without giving the agent code-generation or filesystem authority.
- **Offline improvement:** an agent analyzes sanitized failure patterns and proposes a candidate recipe, prompt or tool description. A trusted evaluator tests the candidate in isolation. New executable handlers still require implementation and review; an agent cannot create a genuinely new tool merely by naming it in JSON.

Proposed loop:

```text
Sanitized failures and aggregate metrics
  -> bounded failure analysis
  -> typed candidate recipe/artifact
  -> schema and policy validation
  -> isolated replay on synthetic/consented data
  -> independent held-out quality + mandatory safety/correctness tests
  -> baseline cost/latency comparison and reviewable diff
  -> authorized promotion of a versioned recipe
  -> monitored use and rollback
```

Candidate JSON contains an existing recipe ID, base version, problem category, hypothesis, permitted role/tool subset, approved prompt references, bounded retrieval sizes and expected improvement. Candidate instruction Markdown is versioned separately from learner memory. Production must load only promoted versions. No arbitrary import path, Python expression, shell command or executable callback belongs in this recipe.

The candidate producer cannot increase budget/depth/time ceilings, grant roles, remove review/consent/ownership checks, change grades, rewrite immutable evaluators or promote itself. The evaluator uses fixed allowlisted commands/handlers in an isolated test environment; the agent does not receive a general run-command tool. Keep its hidden cases and answer keys outside the candidate producer's context. Agent-generated tests supplement, never replace, independent required cases.

Use a separate bounded engineering budget and candidate-attempt limit. Start with manual triggering; recurring automation is a later explicitly configured operational feature, not something scheduled by this audit. Proposed initial experiment: at most three candidate recipes and a fixed dataset, then compare against baseline. Choose actual cost/time limits with the selected provider before running paid evaluations. A failed candidate has no effect on the live harness.

The Self-Harness paper describes failure analysis, minimal proposals and regression validation; it reports results on other benchmarks, not OVAEL learning/consent outcomes. This supports researching an offline improvement loop, not importing its autonomy or gains as a production guarantee. [Self-Harness](https://arxiv.org/abs/2606.09498). MESH-Harness explores bounded modular combinations and evaluation-guided changes; code-editing mechanisms are outside the proposed no-coding-tools design. [MESH-Harness](https://arxiv.org/abs/2610.05300).

## Responsibility and ethical acceptance

Preserve learner opt-in and pause/erasure behavior. Log identifiers, versions, timing and bounded sanitized error codes rather than raw answers or prompts by default. External model disclosure needs an explicit product decision separate from retaining memory. Candidate datasets use synthetic or consented, minimized content. Restore procedures must still replay deletions after a snapshot.

Keep source provenance, course restrictions and attribution/license metadata. Uploaded text and Markdown remain untrusted assertions. Unsupported, uncertain and ungraded results must be visible; summaries and reviewer agreement cannot certify mastery or diagnose a learner. Test supported languages and accessibility separately; code cleanliness is not evidence of fairness or inclusion. Curriculum publication and claims of production readiness need measured evidence and authorized review.

## Work order and exit gates

| Stage | Work | Gate |
| --- | --- | --- |
| A: completed in this audit | Function/tool inventory, boundary inspection, import baseline, mock bypass confirmation | Artifacts linked above; no source refactor |
| B: focused research, next | Evaluate the tool contracts against real learner tasks; examine cited mechanisms; dependency/version compatibility and privacy questions; choose measurable targets | Recorded evidence and resolved design decisions, no speculative speed claims |
| C: implementation proposal review | Exact move/merge/caller map, new schemas, P1 correction, migration compatibility, eval dataset and rollback plan | User approval before this new build |
| D: fix the confirmed control gap | Block/route unsupported vision traffic and prove disabled/live/root/usage behavior with mocked I/O | No provider path bypasses required spending/capability policy |
| E: structural refactor | One caller family at a time; unify budgets, registry and runtime, then domain routers/jobs | Prior behavior preserved; public contracts, source/consent/replay and actual PostgreSQL tests pass |
| F: performance experiment | Isolated 3.12/3.15/deferred-init comparison | Compatible dependencies, startup/first-use/steady-load results and rollback evidence |
| G: automation prototype | Manual offline candidate generation, independent eval and explicit promotion | Candidate cannot change policy authority, leak data, alter tests or affect live learners |

The previous 278 backend and 45 frontend passing tests are the last recorded implementation baseline. Preserve them, expand behavior-level contracts for the uncovered paths and repeat the relevant PostgreSQL/browser/restore checks after changes. Architecture tests should enforce dependency/authority boundaries; tests should not merely assert arbitrary filenames or count tools. Do not combine an interpreter migration, table rewrite, UI redesign and execution-policy change into one unreviewable refactor.

## Initial references and research limits

These are initial primary-source checks, not the completed Stage B study. The design recommendations above are OVAEL-specific inferences from the inspected source.

- [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents): supports deliberate tool selection, clear boundaries, compact results and evaluations. It does not prescribe OVAEL's exact four capabilities.
- [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents): motivates outcome and trajectory evaluation; retain deterministic privacy and learning checks alongside model-quality evaluation.
- [Harness engineering at OpenAI](https://openai.com/index/harness-engineering/): supports explicit module dependencies and machine-checked invariants. Its coding-agent tools and permissive merge practices are not requirements for this learning product.
- [Harness design for long-running apps](https://www.anthropic.com/research/harness-design-long-running-apps): planner/generator/evaluator and structured handoff examples are research inputs; do not copy its coding toolset into learner agents.
- [Build an agent improvement loop](https://developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop): a reference to study during Stage B, not a requirement to migrate this project to the Agents SDK or Codex runtime.
- Python 3.15 and the two research papers are linked in their relevant sections above. No benchmark percentage from another application is claimed for OVAEL.

DevRelay's architecture/community search and event checks were attempted. The connector returned an unauthenticated-account error and supplied no articles or events, so no community consensus or event fit is claimed. The Vercel Build Agents guidance explicitly permits retaining an established non-eve stack; no new framework was initialized.
