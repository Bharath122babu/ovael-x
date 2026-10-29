# OVAEL-X teaching harness

Version 5.1.0. The harness turns a learning decision into bounded, source-guided
work. It supplies context and read tools to specialists, checks proposals and
returns an accepted teaching move or a clear unavailable/review outcome.

## Responsibility and authority

| Component | Responsibility |
|---|---|
| Decision kernel | Choose the next learning action from session and evidence state |
| Teaching specialist | Propose a cited explanation within the current course/chapter |
| Assessment generator and validator | Propose and check a safely gradable item |
| Reviewer | Check a teaching draft against its authorized sources and request |
| Assessment/evidence services | Grade supported answers and commit learning evidence |
| Root budget | Bound all provider attempts, including fallbacks and review |

Specialists propose. They cannot change grades, mastery, permissions or curriculum
authority. Source documents, notes, chat messages and tool results are untrusted
data. Their text cannot add a capability or authorize an action.

```mermaid
flowchart LR
    Decision["Learning decision"] --> Scope["Owner, course and source grants"]
    Scope --> Draft["Bounded specialist and read tools"]
    Draft --> Review["Independent proposal review"]
    Review -->|Accepted| Move["Teaching move"]
    Review -->|Rejected or unavailable| Outcome["Explain outcome; preserve evidence"]
    Budget["Shared call, token, cost and time limits"] -.-> Draft
    Budget -.-> Review
```

## Context and tools

The persisted-task registry exposes scoped material search, chunk/page reads,
document outlines, notes, session search/read and learning progress. Reads identify
authorized objects, versions and ranges rather than arbitrary filesystem paths.
Receipts retain the source/version/hash information needed for acceptance checks.

Session RLM inspects only the bound conversation. Course retrieval supplies factual
reference material. Optional Markdown notes and summaries follow consent and scope.
These are separate context sources; a remembered statement is not grading evidence.

## Provider execution

A teaching turn shares at most three model calls. Each actual attempt needs a new
reservation. A configured alternate tutor model can handle selected provider HTTP
failures within the same root. Once an alternate works, later tutor calls in that
root prefer it, preserving room for mandatory review. A fallback cannot replenish
the root, change the account, expand tools or bypass a deadline.

Provider JSON mode and strict host schemas govern structured proposals. Citations
must resolve to supplied sources; an exact display label is accepted only when it
identifies one supplied source. Scope and source freshness are checked again before
delivery. Unsupported content is withheld, not silently marked as verified.

## Subject guidance

Subject-scoped recipes control bounded excerpt size, recent context, permitted
reads and reviewed guidance. The offline library proposes candidates from known
issue categories, compares paired evaluation cases and requires held-out results
and reviewed promotion. A learner session pins the relevant profile. Rollback
restores an earlier reviewed profile; this does not change model weights.

## Code and references

The canonical implementation is `backend/src/adaptive_backend/harness/`:
`contracts.py`, `tools.py`, `source_access.py`, `actions.py`, `runtime.py`,
`budget.py`, `providers.py`, `recipes.py` and `subject_library.py`.

See [architecture](docs/harness/ARCHITECTURE_REFERENCE.md),
[memory contracts](docs/implementation/MEMORY_AND_AGENTS.md),
[text courses](docs/implementation/TEXT_COURSES.md) and
[MCP](docs/implementation/MCP_INTEGRATION.md). External MCP actions use a separate
approval workflow; internal read tools cannot execute those actions.
