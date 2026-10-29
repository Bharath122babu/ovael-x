# OVAEL-X architecture

Version 5.1.0. OVAEL-X is a modular Python backend with a React frontend. Persistent
services share PostgreSQL in production; SQLite supports local single-process use.
The API and worker use the same storage and configuration.

## Runtime structure

```mermaid
flowchart TB
    Browser["React learner and teacher workspaces"] --> Web["Same-origin web server"]
    Web --> API["FastAPI: authentication and scoped APIs"]
    API --> Courses["Text courses and lesson state"]
    API --> Teaching["Teaching and decision kernel"]
    Teaching --> Sources["Authorized course retrieval"]
    Teaching --> Harness["Specialists, read tools and review"]
    Harness --> Gateway["Budgeted provider gateway"]
    Teaching --> Evidence["Assessment and evidence transactions"]
    API --> MCP["Approved outbound MCP actions"]
    Courses --> Store["Database and private versioned files"]
    Evidence --> Store
    Sources --> Store
    Worker["Durable background worker"] --> Store
```

The browser never owns provider credentials or grading authority. Web routing serves
the built frontend and streams API/MCP requests. Public deployment uses Caddy and
HTTPS; the native built-app server is bound to loopback for local testing.

## Main contracts

| Boundary | Implementation | Contract |
|---|---|---|
| Account and course access | Auth, API principals and access services | Authenticate before scoped reads/writes |
| Personal courses | `text_courses.py` | Review source-derived chapters; create idempotently |
| Chapter state | `lesson_workflow.py`, `education_api.py` | Revision-checked navigation with pinned source pages |
| Learning action | `decision.py`, `teaching.py` | Deterministic action selection; model execution stays bounded |
| Source access | Retrieval, document services, harness source access | Owner/course/version/page checks and bounded reads |
| Teaching proposal | Harness actions/runtime | Strict JSON, cited sources and independent review |
| Assessment | Semantic generation, validation and assessment evidence | Unambiguous key/rubric before grading |
| Learner state | Learning, memory curator and proof-learning services | Idempotent assessed evidence; repeated items retain identity |
| Chat memory | `rlm.py` | Search/read within the bound authorized session |
| Persistent notes | Markdown memory services | Private revisions, consent, scope and revocation |
| External tools | MCP API/workflow/client | Reviewed endpoints, exact-action approval and single-use execution |
| Work and spending | Durable jobs and budget ledger | Leases, fencing, attempts, deadlines and shared reservations |

## Course and conversation state

A text course stores a reviewed plan and one versioned chapter-separated source.
Each lesson step names a concept and exact source page. Starting a course installs
the lesson before generating the first move. Reopening resumes its active session.
Changing the source version does not silently retarget an existing pinned lesson.

An explanation is a teaching move, not an answer submission. Practice can produce
a validated generated item. Typed answers, selected options and reviewed media
transcriptions follow explicit assessment contracts. Only accepted graded evidence
can update learner estimates. Navigation and explanations do not certify learning.

## Inference and review

The root budget spans all model work for one turn, including semantic grading,
generation, fallbacks and independent review. Child budgets can narrow capacity.
The semantic reservation and durable provider reservation must agree before HTTP
execution. A successful tutor fallback is preferred for subsequent tutor requests
in the same root, without changing the three-call ceiling or access scope.

Internal read requests and final drafts use closed schemas. Final acceptance checks
source grants, revisions, cancellation and applicable consent. Reviewer rejection,
provider failure, malformed output, missing source evidence and exhausted limits
remain unsuccessful outcomes with understandable messages.

## Memory and adaptation

```mermaid
flowchart LR
    Session["Bound session messages and feedback"] --> Context["RLM: bounded current-chat context"]
    Context --> Teaching["Teaching proposal"]
    Grades["Graded independent observations"] --> Model["BKT, IRT and evidence projections"]
    Model --> Decision["Next learning decision"]
    Notes["Consented private Markdown notes"] --> Teaching
    Lab["Offline paired subject evaluations"] --> Approval["Reviewed recipe promotion"]
    Approval --> Teaching
```

Chat recall, learner inference and subject-harness guidance have separate authority.
Notes and summaries cannot authorize tools or establish correctness. Graph views
are projections, not a replacement for session ownership or the evidence ledger.

## Storage and operations

Accounts, course grants, session state, evidence, source manifests, idempotency
receipts, jobs and inference reservations live in the database. Private uploads
and versioned Markdown objects remain outside the public frontend directory.
Workers process queued material and derived work through leases and fencing tokens.
Backups include the database and private storage; restore and deletion handling
follow the [operations guide](../implementation/OPERATIONS.md).

Configuration and deployment details belong in [backend setup](../../backend/README.md).
The [harness guide](../../README_HARNESS.md) covers execution roles; the
[MCP guide](../implementation/MCP_INTEGRATION.md) covers external action lifecycle.
