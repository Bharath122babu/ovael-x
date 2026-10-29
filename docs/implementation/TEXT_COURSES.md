# Text-first personal courses

Personal text courses accept pasted learning material and a learning goal without a teacher account. In Courses, choose Paste material, review the chapters, create the course and start or resume it. Learn shows chapter position, explanations, questions, practice and explicit advancement. The API reuses private ownership, document ingestion, source citations, reviewed teaching specialists and session memory. Teaching is text-first; a live provider is needed for generated lessons.

```mermaid
flowchart LR
    Paste["Paste material and goal"] --> Preview["Review and edit chapters"]
    Preview --> Create["Create private course with retry identity"]
    Create --> Source["Process versioned chapter source"]
    Source --> Session["Start or resume saved lesson"]
    Session --> Chapter["Teach and practise current chapter"]
    Chapter --> Advance["Explicit revision-checked advance"]
    Advance --> Chapter
```

## Plan and create

Authenticate with the existing bearer token or session cookie. `POST /v1/study-courses/preview` accepts:

```json
{
  "title": "DBMS",
  "goal": "Understand relational databases and design a small schema",
  "text": "## Tables\nA table contains rows and columns...\n## Keys\nA primary key identifies a row..."
}
```

Preview makes **zero model calls**. It preserves Markdown chapters, ignores headings inside fenced code, retains introductory material and uses sections of at most 6,000 characters when no headings exist. It does not perform semantic curriculum design. An omitted goal becomes a clearly labelled suggestion based on the title. Review the scope and prerequisites yourself; an outline alone is not a complete textbook.

To edit the plan, send `chapters: [{"title": "Tables", "text": "..."}, ...]` instead of `text`, with the chosen goal. Retain only chapters you want to study. Order defines navigation prerequisites, not a validated pedagogical dependency graph. Both forms allow at most 200,000 text characters and 64 chapters; whitespace-only content and reserved form feeds are rejected. More than 64 detected headings fails explicitly instead of discarding chapters.

`POST /v1/study-courses` accepts the same payload and requires an `Idempotency-Key` header (1–128 characters). Retrying the same payload/key returns the same course; reusing a key with different content returns 409. Creation stores the outline durably and sends a single chapter-separated text source through normal document ingestion. No lesson text is generated in advance. Pending source text is removed from the plan after upload storage succeeds.

## Ingest and start

Poll `GET /v1/study-courses/{course_id}` until `ready_to_start` is true. Run the normal durable worker. Queued or failed documents are never taught as if extraction succeeded. Use existing document retry/correction endpoints when needed. Source corrections change the version and deliberately require replanning/reattachment; this flow never silently accepts changed material as the original plan.

`POST /v1/study-courses/{course_id}/start` creates a teaching session with the complete lesson installed **before** generating its first move. Reopening resumes an existing active course session and its chapter position. The response includes `teaching_session_id`, `move` and `lesson`; the normal session GET endpoint supplies current state thereafter. Creation and start are coordinated across PostgreSQL workers. SQLite is for local single-process use.

Each chapter points to one exact page of the versioned source. Retrieval and specialist read grants use that chapter scope. A new chapter can be opened with a generic “continue” request without lexical overlap; subsequent questions still use normal relevance checks. Material is untrusted evidence and cannot rewrite harness instructions, permissions, budgets or grading rules.

## Teach and advance

Use existing `POST /v1/learning/sessions/{session_id}/turns` with a fresh `Idempotency-Key`. For an explanation:

```json
{"response": "Explain this with a small example", "learner_intent": "need_explanation"}
```

Use existing feedback fields for simpler/shorter explanations or a worked example, and `learner_intent: "practice"` for practice. Assessment validation and independent-evidence rules remain in force. A generated answer or copied reference text does not establish mastery.

Advance explicitly through `POST /v1/learning/sessions/{session_id}/lesson/control`:

```json
{"action": "next_step", "expected_revision": 1}
```

Always read the current revision first. An active question must be answered or explicitly dismissed with `dismiss_active_question: true`; dismissal grants no credit. Advancement clears the previous move. Request the next explanation through `/turns`. Final advancement marks the lesson complete, and further new teaching turns fail without generating content; completed idempotent turn replays remain available. Course completion describes navigation, not proven proficiency.

## Token and validation boundaries

The saved outline contains titles, goal, concept IDs and page references, never generated chapter bodies. Model context receives only the current step, chapter count, bounded chapter excerpts and session context. Existing call/token/cost/deadline limits still apply; this is bounded spending, not a promise of zero teaching cost. Current chapter material may be longer than one model context, so retrieval selects excerpts rather than proving every passage was taught.

With specialist execution enabled and no usable provider, teaching reports unavailable. With the existing non-agent source fallback, it returns a labelled source excerpt. Neither path invents model results. Live lesson quality, curriculum completeness and real learner outcomes require a configured provider and evaluation. Backend tests exercise both no-provider modes with real SQLite and isolated PostgreSQL schemas.
