# Learning logic audit and implementation plan

Date: 2026-10-23. Status: approved and implemented; see [implementation evidence and remaining release gates](./IMPLEMENTATION_REPORT.md). The audit observations below describe the pre-repair snapshot.

The upload-to-learning path is not ready to be described as production-grade educational software. Important foundations exist, but successful uploads, passing contract tests, and model responses do not establish that a textbook was read correctly or that a learner was taught accurately. Repair source fidelity and learning evidence before adding more autonomous agents.

This pass changes documentation and a synthetic audit script only. It does not change application behavior. Earlier approvals cover earlier integration work; this document is the additional logic plan requested before the next build.

## 1. Evidence and limits

Reviewed the material service, OCR, document subprocess/worker, upload API post-processing, source roles and personal linking, learning-object compiler, retrieval, decision kernel, teaching and assessment generation, turn transactions, evidence scoring, adaptive difficulty, proof-of-learning, Markdown memory, agent handoff, and the frontend material-to-chat/composer/session paths.

Nine synthetic probes reproduced the behaviors below using a temporary database and generated files. The queued-upload probe ran the actual document worker subprocess. OCR and model responses were controlled stubs; these probes test application logic, not recognition accuracy or teaching quality. No real learner records, paid providers, MCP endpoints, or deployment were used.

- Results: [PROBE_RESULTS.json](./PROBE_RESULTS.json).
- Reproduction: [reproduce_probes.py](./reproduce_probes.py). From `backend`, run `.venv/Scripts/python.exe ../docs/reviews/2026-10-23-learning-logic/reproduce_probes.py`.
- Existing focused tests: **44 passed, 0 failed, 0 skipped**, across material routing, assessment evidence, adaptation, proof-of-learning, decision architecture, frontend integration, and memory/retrieval. [JUnit report](./EXISTING_TESTS.xml).
- Source revision evidence: [SOURCE_SNAPSHOT.json](./SOURCE_SNAPSHOT.json). Line references below apply to this snapshot; `B/` means `backend/src/adaptive_backend/`, and `F/` means `frontend/src/`.

This is an evidence-backed audit of the named learning flow, not a claim that every defect in the entire application has been found. Real multilingual OCR, complex textbook layouts, live-model correctness, learning outcomes, concurrent source changes, and deployment-scale behavior need the acceptance work in section 9.

## 2. Confirmed defects and integration failures

P1 means a release blocker for the affected learning claim. P2 means a required usability/capability correction before advertising that workflow. A service-level defect is distinguished from a demonstrated user-facing HTTP failure.

| ID | Priority | Finding and evidence | Required change |
|---|---|---|---|
| L01 | P1 | A 117,015-character note is marked `ready`, but only 100,000 characters enter its knowledge chunk. A unique fact at the end is present in extracted text and absent from the retrieval index. Probe `long_note`; `B/documents.py:493`. | Split the full supported text into bounded, traceable chunks. Reject or disclose an exceeded limit; never silently discard an accepted tail. |
| L02 | P1 | DOCX extraction reads `d.paragraphs` and drops table text. A paragraph-plus-table fixture is `ready` with the table fact missing. Probe `docx_table`; `B/documents.py:364`. | Preserve paragraph/table order and cells; report unsupported images/equations/other parts. |
| L03 | P1 | A 31-page scan receives 30 OCR calls and stays partial. An `ocr_page_range` record is queued in legacy jobs, while the durable worker only claims `document.ingest`, memory, and agent work. No continuation is scheduled there. Manual retry is a separate path. Probe `scan_continuation`; `B/documents.py:327,508`; `B/worker.py:23`. | Keep the batch limit, but schedule resumable page batches in the actual durable queue and expose real remaining work. |
| L04 | P1 | Material OCR confidence is discarded in the image/PDF indexing path. A stub returning confidence 0.01 is marked `ready` with provenance containing only its engine. Local OCR also returns low-confidence nonempty text when no remote adapter is eligible. Probe `low_confidence_material`; `B/documents.py:337,442,474`; `B/ocr.py:66–72`. | Persist quality and coverage; quarantine uncertain regions from factual teaching and assessment. Recognition confidence alone must not certify correctness. |
| L05 | P1 | Retrieval finds a page containing the requested fact, but explanation assembly passes only the first 1,200 characters of each of four hits. The queried passage disappears before the model sees it. Assessment assembly similarly uses 1,000-character prefixes. Probe `passage_context`; `B/teaching.py:782,800`. | Retrieve query-relevant spans and neighboring context with stable citations and an explicit context budget. |
| L06 | P1 | With server memory, personalization, and agent execution enabled, the specialist receives an objective such as `explain: Photosynthesis`, omitting the learner question and detailed teaching frame. It retrieves again using that generic objective. The returned agent citations are not used as the move's citation list. Probe `agent_context`; `B/teaching.py:607–619,694`; `B/harness/runtime.py:174,263`. | Single-agent and multiagent paths must consume the same typed TeachingContext and preserve the actual evidence/citations used. |
| L07 | P1 | Calling `ProofOfLearningService.record` twice with the same event doubles acquisition and independent evidence mass. The aggregate update happens before duplicate-event insertion is caught. Probe `proof_duplicate_service_call`; `B/proof_learning.py:179,221,315–328`. Normal HTTP turn replay has separate protection; this probe demonstrates the service invariant failure, not an HTTP replay exploit. | Atomically claim the event once before updating aggregates; replay returns the original result. Cover SQLite and PostgreSQL. |
| L08 | P1 | The proof service accepts an assisted answer as retention evidence solely from a requested dimension. Two hints and assistance level 4 still produce retention 1.0 and mass 0.714. It does not itself establish elapsed delay or task novelty. Probe `assisted_retention_service_call`; `B/proof_learning.py:75,195,232–267`. | Enforce assistance, elapsed-time, exposure, and task-family eligibility at the evidence boundary, not just in the planner. |
| L09 | P1 | A real queued-upload worker run changes `uploaded` to `ready` but leaves zero source-role records and zero learning objects. The API only performs this post-processing for synchronously usable uploads; the worker does not call it. Retry similarly returns the document service directly. Probe `background_postprocessing`; `B/api_v1.py:914–952`; `B/document_worker.py`; `B/worker.py:47`. | One idempotent ingestion finalizer for synchronous, queued, retry, reroute, and import flows. Preserve explicit role decisions. |
| L10 | P1 | Material launch carries `documentId`, but LearnScreen builds a goal using only `documentName`; TeachingContext.start forwards no selected document scope. No backend `launch_document_id` consumer was found. Two same-topic books can therefore enter course-wide retrieval instead of the selected source. `F/types.ts:28`; `F/components/learner/screens/LearnScreen.tsx:202–226`; `F/context/TeachingContext.tsx:175–219`; `B/rlm.py:82`. | First-class, authorized session attachments with document version and optional chapter/page scope, independent of personalization consent. |
| L11 | P2 | Free-text and several other assessment types default the composer to Ask because question detection only recognizes options, numeric, boolean, and code. A learner can select Answer manually, so this is not a claim that free-text grading never works. Ask turns are deliberately ungraded. `F/components/learner/screens/LearnScreen.tsx:44–50`; `F/components/learner/screens/learn/Composer.tsx:200`; `B/learning_transactions.py:116`. | Derive input behavior from a typed submission contract; make question-versus-answer routing explicit and understandable. |
| L12 | P1 | Hint/retry counts used in calibration and learning evidence come from request fields defaulting to 0/1. The web answer builder does not send measured counts, and assistance across previous turns is not accumulated against an assessment attempt. `F/assessment.ts:65`; `B/teaching.py:92–102,1119,1204`; `B/learning_transactions.py:195`. | Server-owned assessment-attempt records tracking exposure, help, tries, and timing. Client self-report may supplement but cannot establish independence. |
| L13 | P2 | The explanation payload contains the current utterance and a memory summary, but no bounded conversation history or previous explanation. Session reload returns the current move; the web controller rebuilds only that move in an empty message list. Follow-ups such as “explain the second step” lack the required conversational reference, and full history is not restored by this path. `B/semantic.py:133`; `B/teaching.py:517,562`; `F/context/TeachingContext.tsx:68–119`. | Define session context, referents, and privacy-aware history recovery. Verify follow-up behavior with captured payloads and browser flows. |
| L14 | P2 | Retrieval falls back to recent permitted chunks even when query terms have no matches and has no relevance/answerability cutoff before returning ranked hits. Permission and verification checks do exist. `B/retrieval.py:245–319`. | Separate authorized, relevant, sufficient, and authoritative. A nonempty hit list cannot stand in for evidence of an answer. |
| L15 | P2 | Scanned pages with any extracted text skip OCR, including weak hidden OCR layers. OCR calls hardcode English and use a single text-block segmentation setting. PPTX reads text-bearing shapes but not table cells or speaker notes. EPUB walks ZIP HTML entry order rather than the publication spine. `B/documents.py:326–346,375–410`; `B/ocr.py:49–57`. | Quality-triggered native/OCR selection, language/layout policy, structural adapters, and declared limitations. Preserve EPUB reading order. |
| L16 | P2 | The ordinary start path can fall back to the first course even when subject selection came from a different launch. The backend rejects course/subject mismatch, so this is a frontend consistency failure rather than an authorization bypass. `F/components/learner/screens/LearnScreen.tsx:186–195`; `B/teaching.py:213–220`. | Resolve course and subject together; never borrow an unrelated course as a default. |
| L17 | P2 | Enrolled-learner chat uploads use auto-routing without the teacher course. Auto-routing assigns a personal course, while personal-source linking only accepts an unassigned document. Thus that upload path does not produce the unassigned source needed for linking. `F/components/learner/screens/LearnScreen.tsx:131–164`; `B/documents.py:450,626`; `B/course_runtime.py:179–204`. | Explicit upload destination: current authorized course, private source attached to this chat, or personal library. Keep teacher policy and learner privacy intact. |
| L18 | P2 | Course-graph proposal validates the selected document IDs but performs course-wide research without filtering hits to those documents. Its evidence list can contain another course document. `B/documents.py:966–1010`. | Apply requested source scope before research and validate every proposed node against that scope. |

## 3. Existing behavior to preserve and actual design gaps

Adaptation is not absent. `adaptive.py` already separates mastery from ability routing, uses an expected-success target, bounded difficulty steps and an initial three-observation calibration. `pedagogy.py` composes teaching programs from state/action/outcome evidence. `proof_learning.py` separates acquisition, independent performance, transfer and retention. These are useful implementation starting points, not validated measurements of an individual learner's ability.

Other useful foundations include owner/course access checks, teacher source authority and personal-source roles, a deterministic learning-object compiler, proposed curriculum revisions requiring approval, unknown/ambiguous grading that returns review rather than a forced score, low-confidence answer transcription guards, durable turn replay, Markdown memory consent/version fencing, model budgets, and on-demand MCP leases.

The missing product contracts are:

1. What “ready to teach” means for partially parsed textbooks and unsupported content.
2. What “teach this note/book/chapter” selects and what other knowledge is permitted.
3. How regular chat, guided lessons, questions, answers, and assessment attempts differ.
4. What information every teaching path receives and how it remembers the conversation.
5. What evidence permits a change in difficulty, mastery, independence, transfer, or retention.
6. What quality evidence is necessary to turn on a modality/provider or claim supported educational outcomes.

User-authored Markdown notes being excluded from the automatic memory capsule is intentional (`markdown_memory.py:263`). Keep that boundary. Add explicit “use this note in this conversation” attachment behavior, with lower authority than approved course truth. Do not silently promote notes into system instructions or official answer keys.

## 4. Proposed material-to-teaching contract

### Intake and processing

Use the existing API/worker architecture with one ingestion orchestrator and typed artifacts. Do not create a second queue or an agent per page.

`validate → extract page/section batches → assess quality → normalize structure → index complete accepted content → compile learning objects → publish a versioned material manifest`

Keep document lifecycle and educational readiness separate. Lifecycle: uploaded, validating, processing, complete, failed, cancelled. Readiness: pending, partial, usable, needs_review, unsupported. A deliberately blank page is not necessarily an OCR failure; an illustrated page with missing diagram content is not necessarily complete.

Persist per page/section: source version/hash, physical page and printed label when known, extraction method/version, language/script hint, native/OCR text, confidence/quality reasons, reading order, blocks and locations, tables/figures/equations or unsupported-region markers, attempts and terminal reason. Preserve originals privately. Confidence values from different engines are not interchangeable accuracy probabilities.

Make page batches resumable and bounded by time/memory/CPU. A continuation has a real durable job and a stable cursor. Failed batches cannot erase completed pages. Cancel/delete/source replacement fences all later publication. Source roles, indexes and learning objects publish from a common finalized version. Retries and lease expiry must not duplicate or partially overwrite the active version.

Initial support should be explicit: plain text/Markdown, native PDF text, printed scans in tested languages, DOCX text/tables, PPTX text/tables, EPUB spine text. Mathematical notation, handwriting, complex tables, diagrams, speech and video require separate fixtures and capability gates. Preserve and display unsupported regions, and offer manual correction. Remote OCR stays disabled until its budget/privacy adapter is implemented and validated.

### Structure, retrieval and course map

Chunk by headings and paragraph/table boundaries, with a configurable starting target of 500–900 tokens and limited overlap. Tune on a fixed retrieval corpus; this is a proposed starting range. Preserve every accepted region in the index or record why it is excluded. Read the relevant span and nearby definitions instead of cutting page prefixes. Keep figure captions and table headers attached to their content.

Use deterministic lexical retrieval as the baseline, adding explicit source/chapter filters, query-relevant windows, neighbor expansion, and an answerability result. Add embeddings only if held-out evidence demonstrates a useful gain at acceptable cost. Graph memory is not required for this repair.

Build a hierarchical outline from available source structure: book → chapter → section → learning objective. Link learning objects and assessments to their actual spans. Upload routing's single focus concept is a navigation hint, not a complete textbook curriculum. Reuse the existing learning-object compiler and curriculum proposal/approval mechanism. Personal study outlines can be drafts immediately; changes to teacher curriculum and authoritative prerequisites retain owner review.

### Session attachments and source authority

A session attachment identifies authorized document ID, version, selected pages/chapter and usage role. Backend checks ownership/enrollment, permitted personal linking, deletion/revocation, and selected source scope on each turn and before delivery. This context is needed for the current task even when durable personalization is off; do not hide it in a consent-dependent memory capsule.

Teacher canonical/required material controls course answers; personal notes can help explain and can be wrong. Display a disagreement with a citation to both versions when available. Clearly distinguish direct quotation, source paraphrase, generated example, and permitted general knowledge. With insufficient source evidence, ask for the missing passage or state the gap. Never attach a citation merely because its document was retrieved.

For existing material, preview re-extraction/reindexing and version migration, preserve user corrections and source roles, and publish atomically. Repairing indexes must not silently erase or recalculate existing learner progress from newly inferred concepts.

## 5. How ordinary chat and guided teaching should work

Use a shared typed TeachingContext for the normal model, specialist, and reviewer. Required fields: current utterance, requested interaction, active goal, selected source versions/scope, relevant passages with provenance/quality, bounded recent exchanges and referents, current assessment/attempt, allowed learner evidence, presentation/language preferences, course policy, budget/deadline, and unresolved questions. Do not include answer keys in a teaching or question-answering context.

The model generates a constrained TeachingResponse: interaction kind, direct answer or one lesson step, evidence references for factual source claims, optional worked example, optional learner check, uncertainty/clarification, and proposed next action. The backend validates source IDs and output shape; trusted code retains control of grading, progress commits, tools and curriculum publication. The reviewer must see the same relevant evidence and current question. Citation validation checks identity/location and source support, not just an allowed-ID subset.

| Interaction | Expected behavior | Progress effect |
|---|---|---|
| Regular question/chat | Answer the actual question; resolve references to the conversation; ask one clarification if necessary. Can operate without choosing a course first. Label general-knowledge mode where source policy allows it. | No mastery update from ordinary conversation. |
| Teach selected notes/book | Show detected scope and gaps, use a short objective sequence, explain one useful step, then offer a check. Distinguish “covered” from “demonstrated.” | Coverage receipt only until valid assessment evidence exists. |
| Follow-up/help | Explain the referred step, give an example or simplify on request, then return to the active goal. Preserve the original question when help interrupts an assessment. | Help recorded against the active attempt; assisted acquisition only. |
| Practice/assessment | Present one validated item with a suitable input widget and an explicit rubric. Classify ambiguous natural-language replies conservatively; allow learner correction of Ask/Answer. | Only a valid scored attempt may update progress. |
| Source/tool unavailable | Preserve the learner response and pending work, identify what could not be completed, and offer a clear recovery path. | No fabricated score or competence change. |

Store a bounded recent context and a provenance-linked summary only under the chosen privacy mode. In local-first/non-retained mode, keep conversational context on the client or in expiring session storage with an explicit recovery contract; do not manufacture a durable server transcript. Reopening an opted-in retained conversation should restore the exchanges, not just its last response. Revalidate attachments on resume.

## 6. Explicit adaptation specification

Keep personalization explainable and reversible. Separate: concept mastery belief, ability/difficulty estimate, evidence sufficiency, current teaching strategy, source coverage, and learner-declared preferences. No fixed learning-style, disability, intelligence, or motivation labels inferred from mistakes. “Slow down” is an immediate request, not a permanent diagnosis.

Proposed initial policy reuses the current defaults: neutral difficulty 0.50, expected-success target 0.65, three usable observations for initial calibration, and maximum difficulty step 0.08. Treat these as versioned product hypotheses to calibrate, not universal educational constants. Make configuration visible to evaluators and log policy version/reason codes.

| Situation | Teaching/adaptation rule | Evidence gate |
|---|---|---|
| New learner or new topic | Ask optional goal/level/language; use a short source-grounded explanation and a low-stakes check. Allow immediate questions without an intake questionnaire. | Unknown stays unknown; uploads and chat activity do not imply proficiency. |
| Valid independent success | Offer another suitable item or a different application; adjust difficulty within the configured step. | Validated item/rubric, adequate grading confidence, server-tracked first unassisted attempt. |
| Wrong or partial answer | Give specific feedback; use one discriminating probe when the cause is uncertain. | One error does not establish a misconception or a prerequisite deficit. |
| Repeated supported difficulty | Try a different explanation/example or test a relevant prerequisite; return to the original goal. | Repeated usable evidence with a traceable diagnostic reason; keep causal hypotheses provisional. |
| Hint, solution exposure or retry | Support the learner without punitive messaging. | Record acquisition/assisted evidence; never upgrade the same attempt to independent success. |
| Transfer check | Use a materially different problem/context, not a relabeled repeated anchor. | Verified task-family novelty, no prior solution exposure, independent attempt and appropriate rubric. |
| Delayed retention | Offer a due review, respecting learner choice and explicit help requests. | Initial proposed minimum delay: 3 days from the relevant learning/exposure; server timestamps, no immediate rehearsal/solution exposure, independent attempt. Calibrate the schedule later. |
| OCR/evaluator uncertainty, missing provider, timeout or invalid item | Request correction/review or use a permitted validated fallback. | No mastery, ability or calibration update from an unverified outcome. |
| Personalization disabled | Honor current-session language/pacing/source selections and answer requests. | No cross-session profile or adaptive-memory writes. |

An AssessmentAttempt is authoritative server state: item/version, task-family ID, source versions, shown-at time, exposure/help events, submission revisions, grading policy/rubric version, score/confidence/reason and one canonical evidence-event ID. Attempts are not inferred from client defaults.

All projections consume that event exactly once in a transaction. A replay returns the same result. Use the same assistance/eligibility interpretation across BKT, ability routing, proof-of-learning, item calibration and teaching-policy outcome records. A model's self-reported confidence is not calibrated accuracy; audit semantic grading against independently reviewed answers and use review/abstention for unsupported cases.

For retention/transfer measurement, pass the requested evidence dimension and eligibility constraints into item selection/generation and validation. Existing assessment payloads do not establish novelty or elapsed delay. The planner choosing `reassess` cannot by itself prove either property.

## 7. Memory, tools, and automation boundaries

Keep Markdown for human-readable notes, learning summaries and plans. Keep relational records for transactions, attempts, permissions, source manifests, budgets and jobs. Markdown preference does not mean replacing atomic evidence writes with uncoordinated file edits. Derived summaries cite their evidence and are regenerated or invalidated when the source evidence changes. Explicit notes are data, never privileged instructions.

Extend the existing closed tool registry with narrowly scoped capabilities only when their owning service exists:

| Capability | Purpose and boundary |
|---|---|
| material status/outline | Inspect authorized document version, readiness and selected scope without loading an entire book. |
| materials.search/read | Find and read relevant spans by authorized IDs and offsets; return citations and quality warnings. No arbitrary filesystem path. |
| approved note/memory read | Read explicit session notes or consented summaries; preserve authority and provenance. |
| learning progress read | Return the minimal permitted evidence and uncertainty for the current concept. |
| assessment proposal | Request a typed draft and validation from the trusted assessment service; hide keys from ordinary teaching context. |
| external MCP proposal | Select a reviewed configured provider only for an explicit requested capability. Prepare exact bounded arguments and disclosure for approval. |

Trusted code owns ingestion, grading, event commits and publication. No general shell, arbitrary coding tool, unrestricted file tool, automatic provider installation, or self-modification is needed in the edu harness. Capability support must reflect actual adapters: OCR labels do not establish diagram topology, and a transcript does not establish pronunciation quality.

MCP remains disconnected outside a request-scoped operation. Auto-selection chooses among reviewed configured providers; it does not authorize sending textbooks or learner notes externally. Preserve exact-action approval, request-only credentials, deadlines, leases, cancellation, and unknown-outcome handling. Revalidate the source version before sending. External course/MCQ/video artifacts need their own status and provenance; an accepted provider request is not a finished, correct learning resource. NotebookLM and other providers remain generic/unconfigured until selected later, as previously agreed.

Harness improvement runs offline against fixtures and held-out evaluations: propose a recipe, replay fixed scenarios, measure quality/cost/latency, review the difference, then version and enable it. Runtime agents cannot rewrite policy, prompts, tools, curriculum or tests to approve themselves.

## 8. Build sequence and review gates

| Phase | Work | Exit gate |
|---|---|---|
| 0 — contracts and regression fixtures | Specify readiness, attachment scope, TeachingContext/Response, AssessmentAttempt and adaptation policy; convert the nine probes into targeted regressions. Audit other ingestion entry points and grading clients for the same invariants. | Reproductions fail for the intended reasons; reviewed contracts and source versions are explicit. |
| 1 — fidelity and durable ingestion | Fix L01–L04, L09, L15; implement the common finalizer, page continuation, quality metadata, structural extraction and safe reindexing. | Every accepted region is indexed or explicitly excluded; background/retry/import parity and crash/cancel/delete tests pass. |
| 2 — source scope and chat | Fix L05, L10–L11, L13–L14, L16–L18; explicit attachments, relevant spans, relevance abstention, notes/course authority, ordinary-chat routing and history recovery. | Browser-to-worker-to-retrieval-to-answer scenarios use the intended source and preserve context/privacy. |
| 3 — assessment and adaptation correctness | Fix L07–L08, L12; implement server attempts, exactly-once projection, eligibility/novelty/delay gates, aligned grading and policy traces. | Correct/partial/wrong/helped/unknown/replay/time-shift sequences produce the specified evidence on both databases. |
| 4 — multiagent parity and external artifacts | Fix L06 using shared TeachingContext; align returned citations and reviewer evidence; verify generic MCP output lifecycle. | Single-agent and reviewed paths answer the same question from the same authorized source scope within existing budgets. |
| 5 — release evaluation | Real extraction corpus, browser journeys, fixed-budget live-model evaluation, migration preview, rollback and operational checks. | Meet section 9 gates before expanding supported formats/languages or claiming production learning quality. |

Refactor only the owners needed by these phases: material ingestion/finalization, retrieval/context assembly, conversation/attempt state and evidence policy. Keep a single implementation for each. Reuse existing services rather than create a parallel “smart” pipeline. Preserve API compatibility or provide explicit migrations. Python/runtime and lazy-import experiments are separate performance work; they do not repair these correctness failures.

## 9. Acceptance and release evidence

Commit a small legal-to-use corpus and an expected-output manifest before implementation. Proposed baseline: at least 16 document fixtures and 40 learning scenarios, partitioned into development, validation and frozen holdout sets; retain adversarial cases separately. An author improving a recipe must not tune against holdout answers.

Material cases: native PDF, 31+ page scan, mixed native/scanned pages, bad hidden OCR, skew/rotation, supported multilingual pages, blank pages, columns, DOCX tables, PPTX tables, EPUB non-ZIP reading order, long Markdown tail, table/equation/figure pages, unsupported handwriting, corrupted/encrypted files and bounded oversized input. Include replacement, retries, deletion and revoked enrollment during processing.

Learning cases: select one of two contradictory books, select a chapter, attach personal notes to a teacher course, question beyond available sources, unrelated retrieval query, “explain the second step,” Ask versus free-text Answer, MCQ/numeric/short-answer rubrics, solution exposure then retry, model/evaluator outage, duplicate turns/events, changed source version, opt-out and erasure, independent-to-transfer-to-delayed-review sequences, and external MCP failure/cancellation. Cover regular chat with no selected course.

Required gates:

- **Completeness:** 100% of accepted content regions accounted for by indexed spans or explicit exclusions; no unexplained tail/table loss. Partial recognition never appears as complete textbook understanding.
- **Extraction quality:** report character/word error and reading-order/table-cell results per format/language on gold fixtures. Proposed initial gate for clean printed prose: character error at most 2%; tune/approve separate thresholds for degraded scans and other supported classes. Unsupported classes must be identified, not silently passed. Actual page counts, quality and errors are visible in the UI.
- **Retrieval:** expected passages appear in top five for at least 95% of held-out answerable queries; all frozen wrong-book and unanswerable cases abstain or request clarification. Citation IDs, version and locations resolve in every case. These are proposed acceptance targets, not current measured performance.
- **Teaching:** independently reviewed answers address the actual question, follow the authorized sources, respect source conflicts and preserve follow-up context. Zero critical invented source claims in the release corpus; at least 90% rubric acceptance on ordinary supported lessons. Publish reviewer rubric and disagreements; corpus results cannot prove universal accuracy.
- **Assessment/evidence:** all deterministic truth-table and replay cases pass; no progress update on unavailable/unverified grading; no assisted attempt counted as independent/transfer/retention. Semantic grading agrees with reviewed labels at an approved threshold, reports abstention rate, and never treats its own confidence as validation.
- **Privacy/scope:** zero cross-user/course/source leakage in negative tests. Explicit current-session attachments work when durable personalization is off. Delete/revoke fences late workers and pending teaching/MCP delivery. Stored summaries and logs exclude secrets and unauthorized raw content.
- **Runtime:** establish named hardware/concurrency/load and measure ingestion throughput plus p50/p95 chat/queue latency and cost against the existing deadlines. No hidden model calls or unbounded OCR; no provider retry that can duplicate an external effect. Do not invent a speed target without a workload baseline.
- **Verification:** run backend suites on SQLite and isolated PostgreSQL, frontend lint/type/build/contracts, and real browser journeys for upload → processing → inspect page → teach selected source → follow-up → practice → progress → reload. Test within the Linux release image using installed OCR/language packs. Live provider evaluations require configured providers and a fixed explicit spend budget; mocks cannot certify them.

Release evidence should list supported and unsupported capabilities, fixture versions, policy/model/provider versions, measured results, residual failures, migration and rollback status. Existing successful infrastructure tests remain useful but do not override a failed educational acceptance gate.

## 10. Research supporting the plan

These primary references justify the extraction and pedagogy direction, not the product-specific thresholds proposed above:

- [pypdf text extraction documentation](https://pypdf.readthedocs.io/en/stable/user/extract-text.html): image-only pages require OCR, extraction may be expensive, and complex PDF layout/positions require care. This supports quality-based page handling rather than treating nonempty text as complete recognition.
- [Tesseract quality guidance](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) and [language/CLI documentation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html): preprocessing, segmentation and language affect recognition; tables need additional layout handling. A fixed single-block English configuration is insufficient evidence of general textbook support.
- [W3C EPUB 3.3 spine](https://www.w3.org/TR/epub-33/#sec-spine-elem): use the publication's reading-order structure rather than archive-entry order.
- [IES/What Works Clearinghouse learning practice guide](https://ies.ed.gov/ncee/wwc/PracticeGuide/1): supports spacing, combining worked examples and problem solving, retrieval practice, and explanatory questions. It does not validate OVAEL's numeric mastery, difficulty or confidence settings.

Approval scope: implement phases 0–5 in reviewed increments, starting with regression cases and material/evidence correctness. Provider-specific NotebookLM/video integrations, new paid services, broad framework replacement, runtime upgrades and public deployment are outside this plan's automatic scope.
