# Session, learner-math and subject-harness implementation

25 October 2026. Backend and documentation changes only; frontend application files remain unchanged. The earlier [math audit](../2026-10-24-model-math/MATH_AUDIT.md) records the pre-change defects and isolated probe values.

## Learner-model corrections

- Shared server-derived question/content identity is used for live and replayed observations. Reissuing identical generated content under a fresh ID does not make it fresh proficiency evidence. Persisted identity survives retirement of the generated-item cache; incoming metadata cannot select that identity.
- Repeated identified items remain in the evidence ledger but do not add another BKT/IRT observation. Hints, attempts and evaluator confidence share one quality-weight function. Explicit zero confidence contributes zero weight.
- IRT uses finite, validated parameters and supports the format's actual guessing rate, including `c=.5`. Target inversion uses the same discrimination/guessing curve and explicitly rejects targets at/below chance.
- The adaptive engine persists normalized log weights on a finite grid rather than reprojecting each posterior into a Gaussian. The same static-ability evidence produces the same posterior independent of observation order. Zero/negligible-weight calls do not truncate/recenter an explicit boundary prior.
- The private posterior is excluded from public state serialization. It commits atomically with evidence/learner state and cascades when its parent state is erased. Scalar legacy states bootstrap from retained evidence, rather than inventing a posterior from compressed summary values.
- Schema 11 adds the posterior table. SQLite upgrades retain a pre-v11 backup; PostgreSQL migration is transactional. An explicit operator tool inventories/replays one consented user's retained evidence to regenerate earlier derived states. No real user database was rebuilt during this work.

The finite grid is still a numerical approximation, and the static-ability model does not claim to capture every learning/forgetting dynamic. Default BKT/IRT parameters, thresholds and uncertainty require held-out calibration. These are educational estimates, not high-stakes certification.

## Session RLM

The [session design](../2026-10-24-model-math/SESSION_RLM_DESIGN.md) describes grants, consent, Markdown export and the restricted context-inspection loop. The former source engine is separated into `source_research.py`; chat RLM is scoped to one teaching session. The official upstream implementation was inspected at a recorded commit; no upstream REPL or package was installed.

## Source-research corrections

The retained non-chat research path validates subquery lists, recognizes supervisor-only planning, reserves downstream drafting/review calls and alternates ranked branches instead of blindly taking original hits first. Returned coverage distinguishes missing/new branch evidence from unchanged base retrieval. A depth-two live budget cannot consume slots explicitly reserved by the caller for delivery. These changes do not establish multilingual recall or live answer quality.

## Subject harness library

The [Harness² review](HARNESS2_REVIEW.md) explains which mechanisms informed the implementation and which remain different. Closed issue-driven proposals vary context settings and subject guidance. Independent paired measurements and exact-report review precede promotion. Runtime resolves subject profiles automatically, pins their hashes and rejects scope/configuration changes during tasks. Previous manifests support rollback; `INDEX.md` provides an operator-readable library view.

This is controlled improvement infrastructure. It has not autonomously learned a new teaching policy from real learners, trained model weights or demonstrated a measured educational gain. No live subject profile was promoted.

## Verification

The regression suite exercises SQLite and real isolated PostgreSQL schemas, including replay equality, repeat/content identity, fractional/boolean response behavior, posterior ordering/storage, source budget/coverage, task fences, session isolation, profile evaluation/promotion and transactional failure recovery. Final counts are recorded in the JUnit artifacts.

Full backend run: **402 passed, 10 skipped**, with no failures or errors. The skipped SQLite variants require PostgreSQL; their PostgreSQL variants passed. Focused results overlap the full suite and are not additional unique cases.

After the final long-turn reader extension, **35 focused checks passed** with no skips. They include finding/reading a detail beyond 60,000 characters on SQLite and PostgreSQL, as well as proving that the active subject guidance reaches both draft and reviewer payloads. The full-suite artifact precedes that last bounded-reader extension; the focused artifact verifies its final behavior.

Ruff and Python compilation passed. The locked Python 3.12 Linux backend image built and initialized schema 11 with the posterior table. All 11 README Mermaid diagrams parsed and rendered in a headless browser. Frontend diffs are empty. Live provider/NotebookLM/video output and educational calibration were not tested because corresponding credentials/configuration/data were not supplied.

See [hackathon readiness](HACKATHON_READINESS.md) for the remaining demo and event-specific acceptance work. README describes the normal architecture and workflows; this report keeps the implementation history separately.
