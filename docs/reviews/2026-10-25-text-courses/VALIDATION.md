# Text course backend validation — 2026-10-25

The personal-course flow connects source-derived planning, durable ingestion and sequential lesson sessions. The [API guide](../../implementation/TEXT_COURSES.md) describes the contract and limits. Frontend files and speech behavior were not changed.

## Proof

- Full backend regression run: **415 passed, 10 skipped**, 425 collected; zero failures/errors. SQLite and isolated schemas in real local PostgreSQL were used. See `BACKEND_TESTS.xml`.
- Final course-focused run: **17 passed, zero skipped**. This includes the additional interrupted-upload/account-erasure and v11 migration cases added after full-suite collection, plus final source-tag/version/status refinements. Counts overlap with the full run; they are not additive. See `FINAL_FOCUSED.xml`.
- Ruff passed for backend source, scripts and tests. Python compilation passed.
- All **12 README Mermaid diagrams** parsed and rendered locally.

The focused tests cover complete import/navigation journeys, current-chapter source isolation, resumability, HTTP teaching turns, source-topic alignment, duplicate request keys, source deletion and changed versions, private access, interrupted upload recovery, account erasure, source-text preservation, code-fence heading handling, empty/ambiguous input, chapter limits, compact model context, completion without mastery credit and schema migration. Both agent-enabled and non-agent no-provider modes are exercised.

## Boundaries

Planning uses source structure, with a title-based goal suggestion if the learner omits a goal. It makes no LLM calls and is not semantic curriculum verification. The plan can be reviewed and edited before creation. Sources remain unverified reference material, with explicit version and page grants.

The course stores up to 64 chapters / 200,000 text characters. Teaching receives current-step context and bounded excerpts, not the whole course on each turn. A chapter opening uses its pinned page even when a generic continuation request has no lexical overlap. Navigation and completion grant no mastery.

Schema 12 adds a durable course-plan table with course/account deletion cascades. SQLite upgrades preserve an independent pre-v12 backup; PostgreSQL upgrades use the existing migration transaction/lock. The upgrade tests operate only on isolated fixtures. No live user database was migrated during this work.

No external model credentials were used. Agent execution therefore reports unavailable in these tests; the existing non-agent path provides labelled source excerpts. These results verify orchestration and safety boundaries, not real teaching quality, factual accuracy, learner improvement, production load or end-to-end frontend usability.
