# Focused research findings

23 October 2026. Follows the [initial audit](AUDIT_AND_PLAN.md). The outcome is a [build plan for approval](BUILD_PLAN_FOR_APPROVAL.md), not an implemented refactor. Application source and the current project/production environment are unchanged. Isolated research interpreters, environments and temporary source copies are experiments, not deployment candidates.

## Recommendation

Build on OVAEL's current Python/FastAPI architecture. First close the confirmed illustration-spending bypass; then unify task authorization, read capabilities, provider/budget handling and orchestration. Keep the ordinary learning workflow deterministic around bounded model calls. Implement a manual offline recipe-improvement prototype with independent evaluation and reviewed promotion. Keep production Python on its current line until a target-platform experiment establishes a worthwhile benefit.

## Research decisions

| Question | Finding | OVAEL decision |
| --- | --- | --- |
| Must every backend function become a tool? | Tools should match tasks and give compact useful context; exposing API methods indiscriminately adds overlap | Four initial read capabilities; domain state changes remain trusted code. See [workflow coverage](WORKFLOW_COVERAGE.md). |
| Should the model plan every turn? | Existing grading + draft + review can consume the three-call ceiling | No extra mandatory planner round. Select a reviewed recipe deterministically and prepare context in code. |
| Can an agent improve a harness without coding tools? | A constrained configuration space can be searched without editing executable handlers | Candidate recipes can change permitted context parameters, style references and tool subsets. New executable capabilities still require engineering. |
| Should improvement happen while teaching a real learner? | Validation and held-out behavior matter; a plausible proposal is not evidence of improvement | Keep proposal/evaluation separate from live learning and require promotion of an exact version. |
| Should we adopt a large optimization framework? | Research systems use more complex search machinery and different tasks | Start with at most three candidates, fixed validators and a small reviewed corpus; no bandit optimizer, new framework or external queue/database is needed. |
| Will Python 3.15 alone make OVAEL faster? | The unchanged-source local comparison is mixed and startup is slower in this sample | Do not promise a speedup or change production defaults. Test selective deferral separately. |
| Are native dependencies an obvious 3.15 blocker? | All applicable pinned runtime packages have compatible, lock-hashed wheels in the inspected targets | A runtime trial is feasible; wheel metadata does not prove ABI/runtime/Linux behavior. |

## Primary-source basis and limits

**Tool design.** Anthropic recommends selecting a few tools around consequential workflows, returning relevant bounded context and evaluating choices. We apply that to authorized material search/read, permitted memory and compact progress; the exact catalog is our project-specific inference. We retain source provenance even where a generic tool example prioritizes human-friendly labels, because OVAEL needs verifiable citations. [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents).

**Self-improvement.** Self-Harness describes identifying recurring failure mechanisms, proposing minimal edits and validating with held-in and hidden regression tasks. Some failures are not fixable by a harness edit. We retain those principles but restrict proposals to reviewed configuration surfaces and require operator promotion. Its benchmark results do not establish educational quality or privacy for OVAEL. [Self-Harness, sections 3.2–3.4 and evaluation protocol](https://arxiv.org/html/2606.09498v3).

**Modularity and testing.** MESH-Harness uses role-specific interfaces, bounded search and checked candidates, and freezes the final selected harness for repeated held-out testing. We retain explicit contracts, bounded history and the frozen-final-evaluation principle. We do not adopt its code-generation/search infrastructure or transfer its reported gains to this application. [MESH-Harness, section B.4 and C.5](https://arxiv.org/html/2610.05300v1).

**Authority boundaries.** OWASP recommends least privilege, separation between a model's proposed action and its authorization/execution, memory isolation and adversarial validation across agent chains. This supports reading persisted task authority server-side, distinct internal/external audiences and independent budget/consent checks. Illustrative snippets are not a substitute for our actual domain checks or a security certification. [OWASP AI Agent Security](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html).

**Lazy imports.** PEP 810 specifies opt-in deferred import execution and notes moved error/side-effect timing and the possibility of first access in another thread. It does not remove work that is immediately required during application construction. Our essential route, authorization, schema and policy initialization remains eager. Existing function-local imports can still defer optional work while supporting pre-3.15 interpreters. [PEP 810](https://peps.python.org/pep-0810/).

The community connector remained unavailable from the prior attempted lookup, so no community opinion or DEV/event match is claimed. This research uses inspected code, isolated experiments and the linked primary material.

## Python 3.15 compatibility evidence

[PYTHON315_WHEELS.json](PYTHON315_WHEELS.json) inspects exact pinned runtime/OCR releases through the [PyPI release JSON API](https://docs.pypi.org/api/json/). It evaluates environment markers, Requires-Python, compatible wheel tags and each wheel's SHA256 membership in the current lock. Results:

| Target, standard GIL CPython 3.15 | Applicable packages with compatible lock-hashed wheels | Not applicable |
| --- | --- | --- |
| Windows x64 | 58 | 1 |
| Linux x64, assumed glibc 2.36-compatible platform | 57 | 2 |

No relevant metadata fetch failed. Optional torch/transformers extras, ARM and free-threaded builds are outside this check. Linux is metadata-only; no Python 3.15 Linux container was built or validated. The fixed wheels and actual environments must still be scanned/tested before release.

Two fresh research environments were created under ignored `backend/runtime/`: Python 3.12.10 using the installed Windows interpreter and stable Python 3.15.1 using an Astral standalone release asset, both with the identical existing hash-locked development dependencies. Neither replaced the current `.venv`, system PATH or production image. Package runtime imports are pointed at the unchanged source.

The installed uv release initially selected an old 3.15 beta from its catalog. That interpreter was not used for comparison. The stable 3.15.1 release asset was selected explicitly and independently checked against the release's SHA256 before execution. Version/provenance: [PYTHON315_INTERPRETER.json](PYTHON315_INTERPRETER.json), [Astral release 20261021](https://github.com/astral-sh/python-build-standalone/releases/tag/20261021). Distribution/build differences between the two interpreters are a confound; timings cannot be attributed solely to the language version.

### Unchanged-source comparison

Five fresh processes per interpreter ran in alternating order, with identical dependencies and synthetic temporary SQLite data. The fixture performs startup/readiness, registration/explicit memory consent, 20 authenticated memory reads, one deterministic first lesson and one text-material upload. Providers are absent. Reported setup values are medians; read p95 uses 100 reads per interpreter. No OS cache flush, actual HTTP network, production PostgreSQL load, paid-model call or browser frontend was measured.

| Metric | Python 3.12.10 | Python 3.15.1 |
| --- | --- | --- |
| App import | 1.125 s | 1.027 s |
| Factory construction | 0.779 s | 0.714 s |
| Code start to ready | 1.962 s | 1.805 s |
| First deterministic lesson | 0.200 s | 0.203 s |
| Text material upload | 0.138 s | 0.153 s |
| Authenticated memory-read p95 | 0.0193 s | 0.0209 s |

Data and limitations: [PYTHON_RUNTIME_COMPARISON.json](PYTHON_RUNTIME_COMPARISON.json). These small samples do not justify claiming steady-state performance improved or regressed generally. The controlled comparison shows a smaller startup median for this 3.15 build, while first lesson, text upload and read p95 do not improve. The initial uncontrolled-bytecode-cache run is retained in PYTHON_RUNTIME_COMPARISON_INITIAL.json; the table uses equalized precompilation and alternating fresh processes. The first benchmark setup correctly failed memory reads before synthetic consent was enabled; that setup failure is excluded from the reported successful runs.

### Selective lazy-import experiment

A follow-up experiment compares eager and explicit lazy Pillow imports under the same Python 3.15 interpreter, changing only an ignored private copy of `ocr.py`. It preserves the application tree and uses the same text-only fixture. It can show whether Pillow loading is deferred and how this affects this fixture; it cannot establish first-OCR latency or full correctness of a production lazy-import migration. [The completed experiment](PYTHON315_LAZY_EXPERIMENT.json) deferred PIL.Image at import and readiness, but median readiness was 1.744 s versus 1.715 s eager; no speed benefit was demonstrated in this small text-only sample. First OCR use was not measured. No application lazy-import change was adopted.

### Backend compatibility suites

Both interpreters run the existing 288-case suite, including isolated schemas on the existing private PostgreSQL test container. The first runs each reported two parser-subprocess failures: the fresh environments had source imports available in pytest's parent process, but the child process had no installed OVAEL package or inherited source path. Repeating with an explicit child-inherited PYTHONPATH tests the unchanged code consistently. The current development environment normally has the package installed, and production containers install it as well.

Retain both the initial setup-failure reports and final reports for transparency. Final unchanged-source results: both Python 3.12.10 and 3.15.1 passed 278 tests with 10 skips (288 collected), including actual isolated PostgreSQL schemas. Reports: python312-tests-final.xml and python315-tests-final.xml. No failed first attempt is relabeled as a passing full run. These reports precede the subsequent approved integration and do not certify its 3.15 compatibility.

## What the next build must preserve

The [workflow matrix](WORKFLOW_COVERAGE.md) maps representative learning, source ingestion, memory/privacy, curriculum, external MCP and improvement tasks to the proposed capabilities and current regression cases. It is design coverage, not execution of tool names that do not yet exist. Four read tools are sufficient for the initial reviewed workflows because grading, uploads, approvals, note edits and erasure remain application actions. Ordinary lessons do not need a general agent-controlled loop.

Ethical responsibility is expressed in concrete behavior: explicit memory consent; separate decisions about external disclosure and engineering-data use; minimized logs; synthetic improvement data by default; preserved source attribution; clear uncertainty and abstention; no fabricated mastery or diagnosis; and reviewed curriculum/publication. Neither a tidy folder tree nor an AI reviewer establishes fairness, accessibility or educational validity.

The subsequent request to complete integration authorized the current generic MCP work, and the user chose provider configuration later. Implemented scope and verification are recorded in [the integration guide](../../implementation/MCP_INTEGRATION.md); the original staged [build plan](BUILD_PLAN_FOR_APPROVAL.md) remains the wider roadmap. Selective interpreter/lazy-loading adoption remains a measured follow-up; the initial source refactor does not need a new runtime or framework.
