# Learning logic repairs

2026-10-23. Implemented after approval. Branch: `codex/edu-harness-learning-logic` in `Bharath122babu/ovael-x`. This branch contains the preceding approved production/MCP work and these learning-logic repairs. It is based on upstream `main`; publishing this branch does not merge into `main`.

## What changed

| Audit issue | Implemented behavior |
|---|---|
| L01 — missing long-note tail | Full accepted text is split into bounded spans with original offsets. The learning-object compiler also splits oversized units rather than dropping their tails. |
| L02 — DOCX tables | Body paragraphs and tables are extracted in document order, including nested cell text. Embedded visuals/equations carry review warnings. |
| L03 — unfinished scans | OCR batches retain completed pages and enqueue real durable continuations. The document exposes pending and usable page counts. Local operation also requires a running worker for continuation. |
| L04 — discarded confidence | Page provenance retains engine, requested language, confidence, quality, warnings and extraction version. Low/unknown confidence from supported OCR adapters is excluded from teaching indexes until corrected. |
| L05 — page-prefix context | Explanations and assessments use query-relevant source spans with citation and character locations. |
| L06 — agent loses question | Both paths receive the typed teaching context: question, history, goal, sources, attachments, language, presentation and learner state. The specialist and reviewer use the same authorized source IDs. Displayed citations reflect the agent's actual returned evidence IDs. |
| L07 — repeated evidence | Proof-of-learning commits are atomic and keyed by source event ID. Replay returns the recorded result; conflicting reuse is rejected. |
| L08 — unsupported retention/transfer | Assisted attempts cannot count as independent retention or transfer. Delay, prior exposure and task-family novelty are checked. Transfer additionally requires explicit supported novelty from item validation; an arbitrary label is insufficient. |
| L09 — background ingestion skips projections | One ingestion finalizer publishes roles, learning objects and personal-source indexes for direct, queued, retry, correction and import paths, preserving explicit source roles. |
| L10 — document launch loses scope | Sessions attach document IDs and versions, optionally restricted to pages. Scope is checked before retrieval and delivery, including when durable personalization is off. |
| L11 — free-text defaults to Ask | The composer recognizes an assessment's item/submission contract, including free text, and defaults to Answer. Ordinary questions remain ungraded. |
| L12 — client establishes independence | Active assessment attempts track help, submissions and elapsed time on the server. Help interrupted by an explanation remains attached to the original assessment. Client counters cannot erase observed assistance. |
| L13 — missing chat context | Bounded exchanges reach the model; retained server conversations restore their history. Local-first clients send bounded current-session exchanges without creating a durable server transcript. Referenced steps and quick practice requests reuse the active goal for retrieval. |
| L14 — irrelevant fallback | Lexical fallback excludes nonmatching content, while preserving simple English plural matches. Authorized content must also be relevant; insufficient evidence yields a clear unavailable/clarification response. |
| L15 — structural/recognition gaps | Weak hidden text on scanned pages can trigger OCR. English/Hindi pack selection, bounded orientation detection and automatic page segmentation replace a single-block-only assumption. Slides include tables, grouped shapes and notes; EPUB uses its spine. Unsupported visual regions remain disclosed. |
| L16 — unrelated first-course fallback | Course/subject selections remain coupled. General chat can start without a course, and attached material resolves its own authorized course and detected focus. |
| L17 — private source linking | Enrolled learners can link their own personal-library documents under course policy without exposing them to other learners. Background finalization rebuilds those links. Chat uploads attach to the current conversation after processing. |
| L18 — graph proposal ignores selected books | Research is restricted to the requested document IDs before graph evidence is assembled. |

Material inspection now supports page navigation, visible quality/processing gaps, selected-page learning, and owner corrections. Corrections require the current version and text hash, create a new version, and rebuild derived content. Stale conversation attachments must be explicitly refreshed. Pending source access is rechecked before teaching delivery; source changes cannot silently substitute another version.

Two additional failures were found during end-to-end testing:

- A Linux parser could exhaust its address-space limit when NumPy/OpenBLAS created a host-sized thread pool through pytesseract. The parser now fixes native CPU thread counts to one before imports, retaining its resource limits. Real scanned-page continuation now succeeds under a 1 GiB, two-CPU, read-only, network-disabled container.
- Auto-created personal courses without a constitution could admit unrelated question-bank anchors. Course question banks now require explicit external-source permission, and an explicitly selected document scope never silently falls back to those anchors. The UI calls citations “Sources,” rather than claiming all uploaded material is verified.

## Verification artifacts

- [Full backend JUnit matrix](./REPAIR_TESTS.xml): SQLite plus isolated actual PostgreSQL schemas. The ten intentional skips are SQLite instances of PostgreSQL-only checks, not missing PostgreSQL execution.
- [Final focused checks](./FINAL_TARGETED_TESTS.xml): ingestion, assessment evidence and source capabilities.
- [Browser results](./browser/results.json): upload notes → teach selected source → contextual follow-up → reload retained conversation → free-text assessment/score → inspect/correct source version. Model outputs are controlled fixtures; there are no paid-provider calls.
- [Browser material screenshot](./browser/corrected-material.png).
- [Real Linux OCR results](./LINUX_OCR.json): clean and rotated printed English match normalized gold text; a real 31-page raster PDF progresses from 30 readable/one pending to 31 readable/ready through the actual worker subprocess.
- [Frontend build](./frontend-build.log), frontend contract tests, ESLint, backend Ruff and compilation passed. Existing large Mermaid/vendor bundle warnings remain.
- Image: `ovael-backend:learning-logic-candidate`; nonroot, read-only root, dropped capabilities and no network for the OCR verification run.

The source manifest in [FINAL_VERIFICATION.json](./FINAL_VERIFICATION.json) identifies the final checked code. The original [audit](./AUDIT_AND_PLAN.md), [pre-repair probes](./PROBE_RESULTS.json), and source snapshot remain historical evidence; their failure observations describe the original revision.

## Running and reviewing

Run both services for queued material and OCR continuation:

```text
cd backend
python -m uvicorn adaptive_backend.app:create_app --factory --host 127.0.0.1 --port 8000
python -m adaptive_backend.worker
```

Run the worker in a second terminal, or use the API/worker services in the existing Compose stack. Inspect Materials for pending/review pages. Correct noisy page text before relying on it. Choose “Learn from this page” for a page scope, or the material card's learning action for the document scope. After a correction, start a fresh source-scoped lesson or explicitly update an existing session's attachments.

Regression commands:

```text
cd backend
python -m pytest -q
python -m ruff check src scripts tests
docker build -t ovael-backend:learning-logic-candidate .
docker run --rm --network none --entrypoint python ovael-backend:learning-logic-candidate scripts/check_material_ocr.py --long-scan
```

The browser fixture is disposable: run `backend/tests/learning_browser_fixture.py`, Vite with `frontend/tests/learning-vite.config.mjs`, then `node frontend/tests/learning-logic.e2e.cjs`. It creates synthetic records only and substitutes controlled model replies. Runtime data, test credentials and source backups are ignored and excluded from the branch.

## Remaining release boundaries

These repairs do not establish universal OCR accuracy, factual correctness of every model answer, or measured learning improvement. The actual OCR smoke covers synthetic printed English. Hindi language data is installed; Hindi recognition quality, complex tables/equations, handwriting, diagram topology and speech/video still need their own reviewed corpora and adapters. Review warnings and abstention remain part of the product behavior.

No live text provider, NotebookLM provider or other paid educational provider was configured or exercised. The production template continues to disable live model spending until configuration and fixed-budget evaluation. Generic MCP remains on demand with reviewed provider/tool policies and exact-action approval; no always-on external service or automatic textbook disclosure was added.

The broader held-out extraction/teaching corpus, live grading calibration, learner pilot, deployment soak, host controls and external release gates in [implementation status](../../implementation/STATUS.md) still apply. The numerical adaptation defaults are product hypotheses, not certified psychometric probabilities. No production deployment or real learner-data migration occurred.
