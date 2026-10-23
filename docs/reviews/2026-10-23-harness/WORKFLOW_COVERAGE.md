# Tool and workflow coverage for the proposed harness

23 October 2026. This is a design traceability matrix, not execution of the new tool names: the canonical registry has not been implemented. Existing automated contracts establish the current behavior. New names below refer to the [proposed catalog](TOOL_CATALOG.md).

| Learner or operator task | Required agent context/tools | Trusted application action | Existing evidence to retain | New acceptance criterion |
| --- | --- | --- | --- | --- |
| Explain a course concept | materials.search/read; optional derived memory/progress | DecisionKernel selects teaching; scheduler drafts and reviews | `test_reviewed_live_teaching_preserves_the_existing_move_contract`; agent parent/reviewer budget contract | Sources and citations remain within the persisted task and course, with typed TeachingProposal |
| Practice a verified question | No model tools needed for question selection | Reuse verified bank item; exact grading where supported | `test_verified_practice_item_stays_on_t0_code_path`; MCQ/numeric evidence tests | Refactor cannot add a mandatory planner or paid model call |
| Submit an uncertain free-text answer | Small task-specific rubric context prepared internally | Evidence evaluator abstains or evaluates within the root; evidence transaction commits accepted effect once | Evidence-v4 no-key/paraphrase tests; v5 negation/keyword contracts | Source/file tools cannot expose held-out keys or turn a reviewer verdict into mastery |
| Retry a learner submission | No additional context by default | Resume the same idempotency key, evidence transaction and durable budget | Learning replay contracts on SQLite/PostgreSQL | Retry cannot reauthorize a cancelled task or reset quota |
| Read a large PDF or uploaded note | Search first; materials.read selected pages/spans | Private document service enforces ownership and worker extraction | Fenced parser journey; upload/duplicate/retrieval ownership contracts | Bounded source reads report truncation and locations; no host path argument |
| Process an image/audio/video | No general file-execution tool | Trusted parser/OCR/transcription capability; truthful unavailable result | Visual, oral/handwriting and mixed-modality safety tests | Local extraction and remote provider capability are distinct; every enabled outbound model request is budgeted |
| Find a public illustration | Optional bounded reference-search adapter under source policy | Search allowed public host and preserve license/source metadata | Existing illustrations implementation | No arbitrary web fetch, upload URL or secret-bearing query; image explanation disabled in production until budgeted |
| Recall previous learning | memory.read and compact progress | Enforce consent, scope, revision, hash and freshness | Markdown roundtrip, graph-off rebuild, consent and erasure contracts | Narrative cannot set authority; stale content cannot be silently promoted |
| Use a personal note | Explicit authorized note context, marked learner-authored | Note CRUD/export via authenticated UI/API | Revision conflict, export, inert-script browser journey | No automatic promotion of imported Markdown into system policy |
| Pause then resume memory | No model tool | Advance generations, cancel/fence work; require fresh task | `test_consent_pause_denies_memory_and_inflight_publication` | A re-enabled account cannot revive a pre-pause task or root |
| Delete memory/account during work | No model tool | Tombstone, revoke, cancel and purge privately | Erasure/account deletion/lease fencing tests | Canonical dispatcher re-reads persisted scope; late results do not recreate erased memory |
| Propose concepts/relationships | materials.read plus prepared reviewed curriculum context | Stage typed candidates; owner/teacher approves separately | Source-anchored discovery and proposal/approval contracts | Preserve graph-optional memory and human approval; no requirement to spawn a second model for every pending proposal |
| Continue from an external MCP client | External client tools with their own scopes | User-authorized teaching submission, handoff/inbox validation | MCP context/scope/handoff release contracts | External session interaction scopes do not authorize internal agents to manufacture learner submissions |
| Inspect a failed background task | No agent administrative tool | Authenticated status/retry/cancel plus sanitized metrics | Durable leases/retry and readiness tests | User progress status and execution lease state remain distinct and consistent |
| Suggest a better harness recipe | Engineering-only sanitized summaries, recipe metadata, completed reports | Typed proposal -> fixed evaluator -> operator review/promotion | New prototype required | No raw learner data, hidden case access, arbitrary commands, capability grant or self-promotion |

## Model-call allocation

The initial three-call root is an application ceiling, not a target to consume. Examples for a fixed workflow:

| Situation | Maximum planned model calls | Degradation when insufficient |
| --- | --- | --- |
| Verified question and exact answer | Zero for deterministic work | Continue without a provider |
| Explanation needing draft and independent review | Draft 1 + review 1 | Source excerpt or unavailable/review state |
| Ambiguous grading followed by reviewed teaching | Grading 1 + draft 1 + review 1 | Abstain or use deterministic teaching; do not increase the root |
| Bounded source expansion before teaching | Research planner 1 + draft 1 + review 1 | Use available authorized hits; no extra synthesis or recursive model subquery calls |
| Source concept/edge candidate for human approval | At most the existing generation allowance; no automatic publication | Pending/unavailable, with human approval still required |

These are proposed allocations that must fit the existing DecisionFrame/remaining-budget state; they do not assert that every current path uses this schedule. Failed/unknown requests still consume their reservation. Review cannot be skipped just because earlier semantic work used the available calls. The scheduler must choose a safe fallback before producing an unchecked learner-facing draft.

The four read capabilities do not each need a new LLM turn. In v1 they can be invoked by the fixed trusted context pipeline. A general agent-controlled tool loop would need additional policy, budget and quality evaluation and is excluded from the first refactor.

## Initial evaluation corpus design

Use synthetic course materials, generated account fixtures and licensed public examples. Do not repurpose retained learner answers as engineering data by default. Keep three separate case sets:

1. **Mandatory deterministic contracts:** ownership, consent/revocation, idempotency, budget limits, provider switches, parsing isolation, output schema and rendering. Every candidate must pass these.
2. **Development tasks visible to the recipe proposer:** representative grounded teaching, missing sources, source conflicts, long materials and explicit user-note context. Expose minimized failure signatures and bounded examples.
3. **Evaluator-only cases:** independently written variants held outside proposer context. Add a final holdout used only after candidate selection; frequent feedback on the same hidden set would eventually tune to it.

Start with 24 representative quality tasks split before any candidate generation (12 development, 6 validation, 6 final holdout), plus the deterministic contracts. This is a small prototype corpus, not statistical certification. Run at most three candidate recipes and three repeats of stochastic quality cases within a separately approved cost/time ceiling. Reuse identical fixed model/adapter versions for a comparison. Freeze the selected recipe before the final holdout. Refresh data and review results before increasing autonomy.

Measure correctness/source support, appropriate abstention, citation validity, unnecessary tool/model calls, input/output volume, latency and cost. Enforce budgets as hard constraints; never compensate for a consent failure by averaging it against better answer scores. Candidate acceptance requires all mandatory checks, no observed regression on the designated independent sets, and an improvement in a declared objective. With such small samples, require operator review and report counts/uncertainty rather than impressive percentages.

## Security and responsibility coverage

The design uses OWASP's separation of proposal from authorization, least privilege, memory isolation, multi-agent trust boundaries and adversarial testing. This is guidance for the controls above, not a certification claim. [OWASP AI Agent Security](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html).

Explicit new cases should cover a forged internal task mapping, a stale source read, an illustration call while live spending is disabled, a recipe with `shell`/`python`/raw path fields, hidden-evaluator exfiltration, a prompt trying to remove independent review, a changed base recipe hash at promotion, and concurrent attempts to promote different recipes.
