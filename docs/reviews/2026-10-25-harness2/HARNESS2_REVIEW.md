# Harness² source review and educational adaptation

25 October 2026. Source: the user-supplied `harness2-main (1).zip`, SHA-256 `b721562723887a6bbb40e0cbcb282641e49d6f83712df049109d86fe8ae1df7f`. The archive has 153 entries, of which 114 are files. Its package metadata identifies Harness² 0.1.0, Apache-2.0, Python >=3.12,<3.14 and POSIX. Third-party components have separate provenance/license files.

`ARCHIVE_INVENTORY.json` records file hashes, sizes, line counts and parsed Python definition ranges. This is a static inventory and targeted semantic review, not a claim that every line of every benchmark adapter has been audited. No archive dependencies were installed, agents launched, tests run, or scripts executed. Archived prompts, AGENTS.md and guardrail files were treated as reference data. No source, prompts, private benchmark fixtures or execution configuration was copied into OVAEL.

## How improvement actually works

The mechanism changes the agent harness, while keeping model weights fixed. It has two distinct levels:

1. **Current task:** execute a baseline; propose invariant/procedural and domain edits; probe the resulting harnesses on the same task; compose a final harness from observed execution contrasts; choose a delivered candidate.
2. **Later tasks in the domain:** reflect on the adopted harness and its evidence, store the full adopted component tree with a transferable lesson, and make that domain library available to subsequent improvement sessions.

The editable surface includes system prompts, guardrails, memory, tool guidance, subagents, skills, scripts and plugins. An editor works on a file tree; surface validators restrict allowed paths, cap always-on text, verify referenced scripts/components and compile Python syntax. These are real structural checks, but syntax validation does not certify the behavior or security of edited code.

### Source trace

| Source | Mechanism inspected | Implication for education |
|---|---|---|
| `README.md`, `core/spec.py` | Two recursion levels; benchmark/substrate/prompt interfaces; domain guidance; `RunView` excludes scores | Separate runtime execution, candidate generation and independent measurement. Do not turn a model's confidence into a grade. |
| `core/recursion.py:134` | `_run_stage` builds an evidence directory, invokes the editor, harvests the modified tree, validates it and allows one invalid-proposal retry before falling back | Bound edit attempts and retain a known working baseline. Our live tutor has no code-writing/editor tool. |
| `core/recursion.py:344` | Parallel mode proposes `2k` invariant/domain candidates, probes them, then builds `k` compositions from shared evidence | Distinguish context/process changes from subject guidance; test a composed candidate separately. |
| `core/recursion.py` sequential driver | Each composed harness becomes the starting harness for the next round; prior decisions and executions accompany later edits | Retain lineage and measure cumulative drift. Longer recursion is additional work, not automatically better teaching. |
| `core/context.py` | Task/source files, trajectories, deliverables, earlier edit decisions and the domain library are assembled as inspectable evidence; answer-key/verdict-path tripwires run before model access | Keep evidence inspectable, preserve read coverage, and prevent hidden assessment keys from entering a tutor's context. |
| `core/selection.py:89` | The selection pool contains only final candidates, excluding raw baseline executions; some final trees may nevertheless be unchanged baseline trees | Selecting an adopted candidate does not prove improvement over the baseline. Our evaluation retains the baseline comparison explicitly. |
| `core/selection.py:300` | Candidates are anonymized; a model reads their artifacts and chooses one; at k=1 a single final is delivered without a selector | Blinding reduces label bias, but does not establish factual or educational correctness. |
| `core/selection.py:403–505` | `reflect_adoption` compares trees, trajectories, decisions and outputs; `_distil` extracts cue/lesson/evidence/confidence text | Useful experience structure, but reflection text and its confidence remain model judgments. |
| `core/library.py` | Per-run/per-mode/per-domain directories store full harness trees plus `EXPERIENCE.md`; `INDEX.md` is rebuilt from disk; empty experiences are not added | Use subject-scoped reviewed manifests and a readable Markdown index. Keep private chat memory outside the reusable subject library. |
| `core/schedule.py:478–565` | Execution, selection and reflection precede library addition; the selected tree and evidence-supported lesson are recorded for later tasks | Persist a revision with its evaluation and adoption decision; avoid invisible live self-modification. |
| `core/ledger.py` | Counts `R=4k` rollouts and `P=3k` improvement stages; retries are additional invocation counts; selection/reflection are outside that identity | These experimental accounting identities are not a deployment spending limit. Preserve our durable per-request/account/global reservations. |
| `core/judge.py` | Scoring is an independent step after selection; judge failure is missing measurement, not a zero | A failed evaluator must not be interpreted as a learner failure or a successful candidate evaluation. |
| `core/proposer.py:209` | CLI-backed agent sessions include a permission-skipping Claude mode; OpenCode has its own workspace policy; cache fingerprints include content and workspace identity | This benchmark execution model is not our tenant boundary. Keep closed read capabilities and server-owned permissions. |
| `core/tree.py:82,336` | Path/surface validation, size limits and component/script checks | Retain declarative, validated edits; do not let an educational profile change host guardrails or execute scripts. |

## Why it can improve, and what the source does not prove

It diagnoses failures from actual executions, tests alternatives rather than relying only on an editor's prediction, composes changes from contrasting outcomes, and reuses domain-specific experience. Those mechanisms can reduce repeated workflow errors and focus later edits.

The selection/reflection loop intentionally operates without ground-truth score feedback. Benchmark judging is separate. A chosen harness may still regress relative to the baseline, a reflected lesson may overgeneralize, and a structurally valid script/plugin may behave incorrectly. The archive README reports benchmark gains; those results were not independently reproduced here. No claim about our educational quality follows from those reported benchmark gains.

## The implemented OVAEL surface

OVAEL keeps three independent loops:

- **Chat loop:** `rlm.py` retrieves only this session's completed messages and keeps bounded answering preferences/outcomes. No other chat is selected by the model.
- **Learning loop:** server-graded, independent observations update BKT, the persisted IRT posterior and proof-of-learning dimensions. Prompts cannot modify their equations or authority.
- **Subject-harness loop:** `harness/subject_library.py` generates context-focused, subject-guidance and composed proposals from reviewed issue codes. `harness/recipes.py` evaluates independently supplied paired measurements, including held-out cases. Exact-report review precedes promotion into a subject manifest and Markdown index.

The current proposer uses a closed set of issue-driven templates, not Harness²'s unrestricted model editor. It does not automatically read a learner's private transcript or synthesize arbitrary new code. It creates unevaluated candidates, not fabricated success records. A provider-backed experimental editor or evaluation runner is a separate integration requiring trustworthy measurements and spending controls.

The editable fields are bounded excerpt size, recent context length, a subset of existing read capabilities and up to 2,000 characters of scoped pedagogical guidance. Guidance requires a subject ID. Grounding, instruction safety and educational-quality measurements are mandatory for subject-guidance admission; a candidate must preserve per-case quality/correctness/scope/privacy and resource limits. Stored reports identify the exact candidate and trials.

Runtime selects the current subject's reviewed manifest automatically and pins its hash to the task. A reviewer cannot expand the parent's grant. Mid-task profile changes abort further task work. A previous manifest is retained for rollback. Earlier global recipe manifests remain readable, and a subject-specific fallback file cannot leak its guidance into another subject.

## What remains an evaluation gate

No profile was promoted into a real deployment during this work. Tests create/promote temporary synthetic fixtures solely to prove the mechanism. Live educational gains need independently scored teacher/learner cases, a frozen candidate, untouched held-out admission evidence and a configured provider. BKT/IRT calibration and actual learner outcomes are separate from optimizing prompt/context settings.
