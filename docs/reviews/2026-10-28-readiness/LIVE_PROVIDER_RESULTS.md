# Live Gemini and NotebookLM setup — 28 October 2026

## Actual outcome

Live Gemini connectivity and source-cited teaching work, but the complete teaching/
MCQ acceptance journey has not passed. NotebookLM transport and restricted tool
discovery passed; Google authentication timed out without the user completing login.
No notebook, uploaded source, quiz or video was created in a Google account.

## Models and fallbacks

The supplied credential authenticated against Google's model-list endpoint. This
catalog is saved under ignored runtime storage; listing is not a quota/quality test.

| Model | Live result | Configuration |
|---|---|---|
| gemini-3.1-flash-lite | Source-grounded JSON answer and reviewed teaching | Primary |
| gemini-3.5-flash-lite | Source-grounded JSON smoke answer | Configured fallback |
| gemini-2.5-flash-lite | HTTP 404 on compatible chat endpoint | Excluded |
| gemini-3.8-flash | HTTP 503 during smoke | Excluded from current chain |

Other catalog models, including expensive/zero-quota, embedding, image and speech
models, were not generation-tested. Text-only scope remains in effect. Actual cost
was not established from an invoice; available usage token counts are retained in
ignored local reports. No claim is made that these calls were free.

The gateway supports at most two explicit fallback models, deduplicated, on selected
provider HTTP failures. Authentication, budget/deadline and invalid JSON failures
do not trigger model switching. Each attempted provider request still enters the
shared root ledger; this is not a route around its call/cost limits. The configured
same-provider model fallback was unit-tested, not deliberately induced live.

## Defects found and changes

- Corrected the Gemini OpenAI-compatible URL: the gateway previously appended an
  extra `/v1` after `/v1beta/openai`.
- Structured requests now request provider JSON mode, scoped so ordinary prose
  requests do not inherit that mode. Live plain-prose replies previously failed
  the strict draft contract.
- Exact, uniquely matching citation display labels can resolve to their supplied
  source IDs. No fuzzy matching occurs; scoped chunk access is still checked.
- Explicit practice intent reaches assessment generation even when lesson policy
  otherwise selects an explanation. Explicit English MCQ requests are forwarded
  as the requested answer type. Generated MCQ keys are requested as zero-based JSON
  integers; strict validation is retained.

The final backend journey delivered a reviewed opening explanation and a reviewed
worked example with source citations. It generated an MCQ, but the independent
reviewer correctly rejected it: both a surrogate key and a natural composite key
were defensible answers. The app offered an ungraded free-text prompt instead.
This proves safe rejection in that example, not reliable MCQ quality.

A real browser then logged into the isolated live synthetic demo, pasted material,
created a course, and started a lesson through the built frontend. HTTP returned
200 with no page errors, but content_status was unavailable: the independent review
rejected the proposed lesson. That browser journey is **not** a teaching-quality
pass. Useful reviewed outputs in other runs do not erase this failure.

## NotebookLM preparation

Installed `notebooklm-mcp-cli==0.15.8` in its own uv tool environment, separate from
backend dependency locks. `backend/scripts/start_notebooklm.ps1` binds HTTP only
to `127.0.0.1:8766/mcp`, selects `ovael-study`, bounds file access/downloads to a
dedicated runtime directory, disables provider rate-limit retries, hides all tool
groups, then exposes only nine reviewed study tools. Destructive, sharing, profile,
arbitrary automation and download tools were absent from actual tools/list.

The local MCP transport was tested through OVAEL's real client and then shut down.
The dedicated Google login attempted protected OS-keystore storage but timed out;
no existing regular browser profile was reused. To resume interactive authentication:

```powershell
nlm login --profile ovael-study --storage protected
nlm login --check --profile ovael-study
```

The proposed endpoint/tool policy is in ignored `backend/runtime/notebooklm-evaluation.env`.
It is deliberately not activated in the running shared synthetic demo: a personal
Google session must not be reachable using public demo credentials. Before enabling,
finish authentication and bind access to a private operator account or isolate the
NotebookLM test backend from other learners/tunnels. Multi-user account mapping is
not implemented. HTTP transport alone provides no caller authentication.

Package references: [MCP guide](https://github.com/jacob-bd/gemini-notebook-mcp-cli/blob/main/docs/MCP_GUIDE.md),
[authentication](https://github.com/jacob-bd/gemini-notebook-mcp-cli/blob/main/docs/AUTHENTICATION.md),
[Google compatibility endpoint](https://ai.google.dev/gemini-api/docs/openai).

## Running state and verification

The built frontend remains on port 5173. The backend uses the separate synthetic
`runtime/frontend-gemini-test.db`, primary/fallback text settings and conservative
internal daily reservations. The previous direct-test database was preserved.
`backend/scripts/start_gemini_evaluation.ps1` reproduces that local setup. The
credential is stored only in ignored runtime configuration, with its file ACL
restricted to the current Windows user. Rotate the credential that was posted in
chat before ongoing use; no secret appears in this report or tracked source.

56 selected SQLite/unit tests passed; 12 PostgreSQL variants were excluded because
the local database service was unavailable. Ruff passed for changed Python files.
An earlier attempt including PostgreSQL was interrupted after connection-related
failure/waiting and is not counted as a passing full suite. This is not a full fresh
backend regression, security audit, or production release. The evaluation script
marks unmet acceptance explicitly and exits nonzero for an incomplete journey.

Next acceptance work: reliable non-ambiguous source-supported MCQs and grading,
reviewer rejection diagnostics/false rejections, broader source/language cases,
session-memory adaptation/isolation with the real provider, timeout/rate-limit
fault tests, and authenticated NotebookLM workflows. No commit, push or merge was made.
