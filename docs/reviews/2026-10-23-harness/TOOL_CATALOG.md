# Proposed OVAEL harness tool catalog

23 October 2026. **Specification for research/review, not implemented tool names.** Current code and findings: [AUDIT_AND_PLAN.md](AUDIT_AND_PLAN.md). This catalog separates model capabilities from trusted application functions and external-client APIs.

## Four core read tools

Names are provisional; test them with the actual model and learner workflows. A capability is exposed only when a task requires it. The fixed draft/review workflow can prepare context deterministically without a general model-controlled tool loop.

| Capability | Model-supplied inputs | Server-controlled inputs | Bounded output | Existing implementation to reuse |
| --- | --- | --- | --- | --- |
| `materials.search` | Query; optional concept filter within the task; requested limit | Principal, subject/course, source policy, allowed source IDs, permissions, root and deadline | Up to 4 hits initially: source/chunk handle, short excerpt, location, provenance/verification state, version, truncation | `RetrievalService.search` at `retrieval.py:125`; task source filtering in `AgentRuntime.tool` |
| `materials.read` | An authorized opaque chunk/document handle; page/span; requested size | The same task scope, accepted source version and remaining context budget | Text section and page/line citation; freshness/hash/version and provenance; no storage path | `RetrievalService.get_chunks` at `336`; `DocumentService.get/page` at `199/250` |
| `memory.read` | Permitted document kind or note handle; bounded search if needed | User consent and server-memory mode, subject/course, revocation generation; allowed kinds for this role | Accepted current narrative, evidence references, stale/provisional flags; no raw answer ledger | `MarkdownMemory.capsule/list/read` at `263/56/78` |
| `learning.read_progress` | Current concept or bounded recent-evidence view | The current learner and authorized subject/course, evidence visibility policy | Evaluated aggregates, a few evidence references, uncertainty and provisional gaps; never hidden keys or unrestricted histories | MemoryService evidence projections, learner/proof/twin/gap domain services; define a smaller dedicated projection |

Suggested starting limits are 300 characters per search query, four search hits, at most two pages or a short text span per document read, and about 8,000 characters per tool result, further constrained by the shared request context budget. These are proposals, not current guarantees. Respect the provider's actual token limit too; character counts alone are not token accounting. Partial results must say `truncated` and provide an opaque continuation if pagination is justified.

The task's server-side context cannot be replaced by arguments such as `user_id`, filesystem path, `include_secrets`, unrestricted `course_id`, raw SQL or a new role. A model requesting an unauthorized ID must fail without leaking whether another user's object exists. Recheck scope/consent/version after retrieval and before accepting the final artifact.

## File reading without a general filesystem tool

“Read a file” means reading the learner's permitted material or accepted memory object by its application handle. It does not mean opening `C:\...`, traversing folders, listing the source checkout or returning server configuration.

| Material | Processing boundary | What an agent receives |
| --- | --- | --- |
| Plain text / Markdown | Validate size/encoding; store with private generated keys | A bounded text span with provenance. Front matter, scripts and embedded instructions are data. |
| PDF / DOCX / PPTX | Existing trusted document extraction in the constrained worker | Extracted page/section text and location. No archive extraction or parser invocation chosen by model text. |
| Image / scanned page | Trusted OCR or approved, separately budgeted vision adapter | Extracted text or an authorized image representation with uncertainty; unavailable when capability is disabled. |
| Audio / video | Trusted local/approved transcription with file/pipe protocol restrictions and deadlines | Bounded timestamped transcript. Do not infer pronunciation, handwriting form or visual correctness from transcript text. |
| Learner notes | Consent, owner, revision and hash checks | Explicitly authorized note text marked as learner-authored assertion; it cannot change policy or mastery. |
| Answer keys / held-out assessments | Internal assessment/evaluator boundary | Not accessible through teaching or ordinary file reads. |
| `.env`, secrets, DB files, source checkout, host paths, symlinks | Outside learner tool policy | No access. |

For larger documents, search first and read selected passages. Do not load the entire repository or every retained note into a learner prompt. Source licensing/attribution metadata should travel with citations where available. Missing extraction, permissions or confidence produces a structured unavailable/review result, not invented contents.

## Roles and outputs

| Proposed role | Read tools normally needed | Output contract | Authority excluded |
| --- | --- | --- | --- |
| Teaching | materials.search/read; memory.read; learning.read_progress when relevant | TeachingProposal: cited Markdown, source versions, uncertainty | No grade, mastery update, file mutation or new tool |
| Assessment drafter | materials.search/read; compact progress projection if task needs calibration | AssessmentProposal: typed stem/options/rubric and internal candidate answer data, pending validation | No publication, self-validation, existing held-out-key read or direct evidence commit |
| Material summarizer | materials.search/read | MaterialProposal: source-based summary/concept candidates | No automatic curriculum mutation |
| Curriculum proposer | materials.search/read and reviewed curriculum context prepared by the scheduler | CurriculumProposal: permitted concept/edge candidates with evidence | No approval, cycle-rule bypass or required graph memory |
| Reviewer subagent | materials.search/read restricted to the parent's permitted source set | ReviewVerdict: supported, bounded issues and evidence references | No additional source permissions, child delegation or grade authority |

No role requires every tool by default. Merge existing `graph_candidate` and `concept_candidate` under a curriculum proposal workflow only after their distinct approval contracts have parity. One reviewer child at depth one remains the initial bound. The child's permissions are the intersection of task authorization, parent permissions and the role policy; merely inheriting the parent's full identity/credential set is insufficient.

The scheduler arranges independent review. A model-produced request for review is advisory; it cannot instantiate arbitrary roles. A review verdict validates a proposal, not the learner's mastery, and does not establish factual certainty. Typed proposal output is normally enough: adding a separate `save_artifact` model tool would duplicate the return contract.

## Functions the harness itself needs

These are ordinary trusted Python functions/methods, not a list of functions a model may execute:

| Function/operation | Required responsibility | Existing starting point |
| --- | --- | --- |
| Resolve task context | Resolve authenticated identity, course/source policy, consent, memory mode and evidence/source versions | `principal`, `require_scope`, current teaching/session authorization |
| Select workflow | Choose a reviewed workflow for the deterministic learning decision | DecisionKernel; TeachingService._run_specialist |
| Authorize task | Bind persisted task, root, role, allowed sources, generation, output schema and ceilings | AgentRuntime.authorize; XHarness.manifest |
| Build bounded context | Retrieve only relevant permitted records and narrative; preserve provenance and uncertainty | `_sources`, MarkdownMemory.capsule, teaching context builders |
| Dispatch authorized tool | Load persisted task by ID, validate arguments, authorize canonical ToolSpec, enforce deadline and output limit | AgentRuntime.tool, MCPService.call_tool semantics |
| Reserve and invoke model | Require a fresh reservation for every outbound call; account for retries/unknown outcomes | SemanticBudget; BudgetLedger; ModelGateway; bounded_request |
| Authorize reviewer | Narrow parent capability/source scope and share the same root | AgentRuntime.authorize parent_id path |
| Validate output | Strict role schema, allowed citations, provenance, safe rendering and current source/generation checks | Draft/Review; `_status`; assessment validators |
| Accept a proposal | Commit only a pending/reviewed non-authoritative artifact through its domain owner | Current agent task artifact and source proposal paths |
| Publish learning evidence | Commit one evaluated effect transactionally with accepted idempotency/version checks | learning_transactions + MemoryCurator; never model-invocable |
| Lease/checkpoint/recover | Safe retry, lease fencing and stage recovery; no duplicate accepted effect | DurableWork; teaching turn state |
| Cancel/revoke/erase | Advance generations, cancel work, fence late outputs and finish physical purge | Privacy services, MarkdownMemory.revoke/purge, work cancellation |
| Trace and evaluate | Record minimized versioned execution metadata; run fixed independent checks | Worker history, agent_tasks, metrics, evaluation and tests |

The implementation can group these operations into a few cohesive classes. This table does not require thirteen new one-function files or thirteen new services.

## Canonical registry and dispatch contract

Each developer-registered tool definition should include:

- Stable name and schema version, concise description and examples of appropriate use.
- Strict input/output schema; maximum query, page/span, output and runtime limits.
- Permitted audiences (internal agent or external MCP client), role/scope requirements and side-effect classification.
- Required consent/source policy and retry/idempotency behavior if it has side effects.
- A trusted registered handler, not an arbitrary import path or executable string from a recipe.

Derive runtime descriptions, allowlists and transport schemas from these definitions where compatible. Existing external names may remain aliases for compatibility. A transport wrapper cannot expand a handler's permissions. The common authorization layer derives user/course/task context; model output cannot choose another audience or grant scope.

Dispatch order:

```text
Resolve persisted task and authenticated principal
  -> require active root/task/generation/lease
  -> look up registered tool, role, audience and scope
  -> validate strict arguments and source IDs
  -> enforce bounded I/O and context/model budgets as applicable
  -> run trusted handler
  -> validate/limit result, check cancellation and record sanitized metadata
```

Not every tool call is a model call: source reads need bounded work/output/admission, while each actual model HTTP request needs an inference reservation. Maintain both limits rather than charging a database read as if it were provider generation.

Suggested result envelope: `status`, typed `data`, `citations`, `source_versions`, `truncated`, and optional sanitized `error_code`/`retryable`. Useful status values include `ok`, `unavailable`, `stale` and `needs_review`; ownership denials should not reveal another user's data. Do not return stack traces, credentials or unlimited exception text.

## Keep outside the internal learner toolset

- Shell/terminal, Python or arbitrary code execution; repository edit/patch; Git; package install; container/deployment administration.
- Arbitrary filesystem listing/read/write/delete, raw database queries, unbounded URL fetch, unrestricted external MCP discovery/calls.
- Direct grade/mastery/proof updates, consent toggling, erasure, account changes, answer-key access or curriculum approval.
- Tool registration, budget increases, evaluator changes, policy edits and self-promotion of a new harness.

User-initiated uploads, note editing/export/deletion, settings and job cancellation remain authenticated UI/API operations. Document parsing is a preprocessing job. The model can say a source is unavailable; it does not receive credentials to make that capability appear.

## External MCP remains a distinct audience

Currently there are eight client tools: get_learning_context, search_learning_material, get_learning_map, begin_teaching_session, next_teaching_turn, submit_teaching_suggestion, handoff_to_ovael and complete_external_session. Preserve their scoped client contracts during migration. An external client's authorized learner submission is not permission for an internal reviewer to fabricate a submission. External summaries remain candidates in the validation inbox, not accepted evidence merely because a model sent them.

Optional graph projection need not be loaded into ordinary teaching; decide separately whether the existing external get_learning_map contract should remain available when the UI graph is disabled. Avoid silently treating a visualization flag as an authorization rule.

## Tools for the offline improvement agent

Without coding tools, use a separate audience with bounded `engineering.read_failure_summary`, `engineering.read_recipe` and `engineering.compare_eval_report` capabilities. These read sanitized aggregates/promoted recipe metadata and completed reports, not learner raw data or hidden evaluator cases. The agent returns a typed CandidateRecipe. A trusted controller runs the fixed evaluation and presents its report; the agent cannot edit evaluator files, run arbitrary commands or promote the result.

Initially tune permitted prompt references/descriptions, tool subsets, context ordering and retrieval sizes within locked ceilings. New executable adapters, network destinations, roles or authority changes require engineering implementation and review. An automated agent can assemble known capabilities, but cannot safely invent a new implementation from a tool name alone.

## Required behavior checks before shipping

1. Unknown tool/field/role rejected; external-client scopes cannot be reused as internal task authority.
2. Forged task dictionaries, user/course IDs, foreign handles and expanded source lists cannot change authorization.
3. Path traversal, absolute paths, symlinks, oversized/binary payloads and archive instructions cannot obtain host reads or execution.
4. Source/Markdown/draft instructions cannot grant tools; HTML/script output remains inert; grading keys remain private.
5. Pause/resume, erasure, revoked enrollment, changed curriculum and stale source versions fence in-flight output.
6. Retries/concurrent children do not reset limits; every model path obeys live-spending/capability switches, reservations and total deadlines, including illustrations.
7. Tool timeouts, missing parsers/models and exhausted budgets return honest degraded results; unverified work cannot certify progress.
8. Candidate recipes cannot edit code, loosen ceilings, remove review, view held-out answers, alter tests or promote themselves. Independent cases, quality, cost and latency determine whether review is justified.

Research should now test this proposed surface against representative learner tasks and failure cases. Only then finalize schemas, file moves and implementation approval.
