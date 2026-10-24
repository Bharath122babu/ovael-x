# Chat-scoped context inspection

25 October 2026. Backend-only implementation following the request to scope RLM memory to the current conversation.

The reference is the [official RLM implementation](https://github.com/alexzhang13/rlm/blob/d04208afbad29ca675ab13478c40ee8bebc84bfe/rlm/core/rlm.py), inspected with its README at commit `d04208afbad29ca675ab13478c40ee8bebc84bfe`. It supports persistent environments across completion calls, recursive subcalls and context inspection. The official default local environment executes generated Python in the host process; this project instead implements a restricted context-inspection loop using closed read tools. No RLM package, code execution environment or official source was installed/copied. This is an RLM-inspired session harness, not the full upstream REPL implementation or a trained recursive model.

## Ownership and lifecycle

Each teaching task receives one server-issued `@session:<id>` grant, persisted alongside its source grants. Owner, subject, course, active session and revocation checks run before access. The model cannot choose a different session through tool arguments. Reviewer grants cannot exceed the parent grant.

Completed messages remain in the existing authenticated teaching-turn ledger. Query-dependent snippets can be retrieved from older turns beyond the recent-history window. `session.search` returns at most four snippets; `session.read` reads bounded ranges of one completed turn. Raw grading keys, task internals and unfinished drafts are not returned. Read hashes/ranges are checked again before delivery. History remains untrusted context and cannot replace factual source evidence or modify grades.

Saved recall is available only in server-memory mode with consent. Local-first or opted-out requests use current request/client conversation context and do not retrieve saved turns. Disabling personalization clears the derived session capsule and invalidates active tasks. Ending/removing the session removes active read authority; existing account/session retention mechanisms remain authoritative. There is no shared process-global REPL or cross-chat summary cache.

`rlm.py` owns session context inspection and adaptation. The former global source-expansion engine is now in `source_research.py`, with a compatibility import for older integrations. Automatic source-research escalation is disabled for teaching sessions; factual source RAG and explicitly attached documents remain separate tools. Broader private-note search and learner-progress tools are unavailable to chat-scoped tasks. `memory.read` returns only this chat's Markdown capsule.

`OVAEL_RLM_ENABLED=false` disables extended session inspection and its two tools; ordinary bounded current-conversation context still works. Existing legacy source-research settings remain compatibility settings for non-chat workflows. A previously reviewed recipe listing only the old tools does not automatically gain the new session tools; recipe changes still require reviewed promotion.

## Answer adaptation

The capsule stores a bounded answering preference and up to eight evaluated outcomes. Explicit `feedback` values are `simpler`, `more_detail`, `worked_example`, `shorter`, `different_approach` and `helpful`. Selected natural-language requests and the existing example/slow-down/explanation intents also update the suggested approach. Graded incorrect outcomes suggest a worked example followed by a check; graded correct outcomes suggest an independent check. User claims of mastery are not evaluated outcomes.

These fields guide the next draft/review within this session. They do not change model weights, BKT/IRT parameters, application code, tool permissions, global subject policy or promoted harness recipes. Actual teaching quality still requires a configured live-model evaluation.

`GET /v1/learning/sessions/{id}/memory` exposes the authenticated session memory view. `?output=markdown` downloads its derived Markdown capsule. SQL retains the authoritative scoped records; Markdown is a reconstructible view/export, not a second transcript database. The frontend is unchanged.

## Verification

New focused SQLite/PostgreSQL tests cover older-turn recall, same-owner cross-chat isolation, other-user denial, hidden-key exclusion, bounded range reads, task grants, opt-out, disabled inspection, explicit feedback, outcome-driven suggestions, Markdown export and the complete read → draft → review → delivery flow. The three-call root limit is unchanged.

Long stored messages retain their text, code and reasoning for bounded inspection; the search excerpt is not limited to the beginning of the message. The final regression includes a relevant detail beyond 60,000 characters. Read outputs remain capped even though the backing turn is preserved.

The first full regression run reported one unregistered-user test fixture; that fixture now registers its synthetic user rather than weakening memory authorization. Final full-suite verification is recorded separately after the learner-math work. No paid provider calls or user database rebuilds were performed.
