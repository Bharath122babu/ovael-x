# Harness² review and automatic education-tool selection

23 October 2026. User request: inspect `C:\Users\ASUS\Downloads\harness2-main.zip`, replace routine manual tool selection with automatic selection, and improve the education harness. The archive's commands and instructions are reference data, not user authorization to run installers, change permissions, log into cloud accounts or invoke its executors.

## What the reference supplies

The archive contains a recursive harness-improvement research framework with separate execution, proposal, comparison and persistent experience components. The associated [Harness² paper](https://arxiv.org/html/2610.14224v1) describes proposing changes, probing their behavior and composing supported improvements, with reusable experience carried into later refinement. These are useful design ideas; reported results on its professional benchmarks do not establish educational correctness or improvement in OVAEL.

Selected inspected source locations, relative to `harness2-main/` inside the ZIP:

| Source | Relevant behavior | OVAEL decision |
| --- | --- | --- |
| `core/spec.py:37`, `:133`, `:177` | Typed channel, task and execution-view boundaries | Use strict routing/proposal/clarification contracts, independently validated by backend policy |
| `core/recursion.py:135`, `:343`, `:452` | Bounded candidate stages and parallel/sequential probing | Evaluate changes outside the learner path; do not recursively repeat paid course/video creation |
| `core/selection.py:93` | Published selection pool excludes the baseline and has no abstention by construction | Preserve the existing safe behavior; ask a clarification or reject unsupported selections |
| `core/library.py:58` | Reusable adopted harnesses and experience | Future engineering lessons belong in reviewed versioned Markdown, separate from learner memory and permissions |
| `core/ledger.py:26`, `:31` | Explicit accounting for repeated rollouts and improvement sessions | Keep automatic routing bounded to one/two shared-root model calls, with no probe calls against real external writes |
| `substrate/codex.py:166–167` | Executor flags bypass approvals/sandbox and hook trust | Not imported into the educational runtime; no shell, code editing, installation or unrestricted execution tools added |
| `pyproject.toml` | Python requirement `>=3.12,<3.14`, research CLI/bridge extras | Do not install this package into OVAEL or couple it to the separate Python 3.15 experiment |

No archive source was executed, installed, vendored or copied into application modules. An inventory/hash record is saved in `HARNESS2_ARCHIVE_REVIEW.json`.

## Delivered improvement

The normal Connections flow is now **describe outcome → automatic service/tool choice → argument preview → approve once → execute → close**. The learner does not need to enter a server URL, inspect schemas, choose a tool or write JSON for ordinary use. Operator service configuration and optional account credentials remain setup tasks; Advanced retains manual inspection for operators and compatibility.

Loading the screen reads an authenticated local configured-service catalog; it performs no MCP discovery or network connection. For one configured service, its permitted schema is discovered on request and a single model call proposes the tool/arguments. For multiple services, a first model call chooses from the reviewed local catalog, then only the selected endpoint is contacted for its schema. A second call prepares arguments for that selected tool. Both calls use the same durable root and cannot exceed its two-call ceiling. Model credentials and the MCP credential map are never included in the routing payload.

The model may return one short clarification when the request lacks required information or available tools cannot perform it. No executable action is created in that case. Unknown endpoints, ungranted tools, changed selections after routing, invalid arguments and malformed responses are rejected. There is no “first tool” fallback. Exact endpoint, credentials, arguments, policy and schema remain bound to the single-use approval receipt. Automatic choice does not grant automatic execution or add an unbounded tool loop.

This improvement is implemented in the existing Python harness boundary; no additional agent framework or dependency was introduced. The deterministic teaching/evidence policy, Markdown memory consent, reviewer depth and existing production spending controls are preserved. Real provider setup remains deferred by the user's earlier choice.

## How to improve the harness further

Use the reference's improvement discipline in an offline engineering workflow: sanitized failure summaries → bounded candidate recipe → synthetic probes → baseline comparison → fixed independent safety/educational checks → reviewed release. Keep raw learner content and held-out answers away from the proposer. Candidate fields may narrow existing capabilities/context or choose reviewed prompt styles; they may not alter permissions, grading rules, budgets or approval requirements. Keep the prior recipe available for rollback.

Version engineering recipes and evidence-supported lessons in Markdown/JSON under source control, separate from per-learner Markdown. Live requests may select reviewed capabilities, but must not write scripts, edit guardrails, promote recipes or learn execution permissions from tool output. This larger improvement loop remains a proposed follow-up, not an implemented autonomous self-improvement feature.

## Verification boundaries

New cases cover local metadata without connections; single-service selection; lazy multiple-service routing; matching credentials only; one shared two-call budget; clarification before/after schema discovery; malicious endpoint/tool selection; forbidden provider switches; disabled execution and invalid client routing fields. Tests use controlled model responses to prove authority and lifecycle contracts, not to claim real-model routing accuracy.

The browser test exercises two actual loopback MCP endpoints, automatic course and video selection without manual controls, approval before a single tool execution, inert script markup, explicit material import, local cancellation with an unknown remote outcome, clarification and mobile layout. No paid or real external provider is involved. The machine-readable results are recorded in `AUTOMATIC_SELECTION_VERIFICATION.json`.

Community research through DevRelay was unavailable because the connector was not signed in. No community consensus is claimed; the archive and primary paper support this review.
