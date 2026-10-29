# OVAEL-X

**Learn from your own material, one idea at a time.**

OVAEL-X is a learning workspace for personal courses, source-guided AI teaching
and practice. Paste notes, review the chapter outline, set a goal and start a
lesson. Ask for an explanation, work through an example, answer a question and
return to the same chapter later.

**Version 5.1.0 Ã‚Â· Development release**
React 18 / TypeScript / Vite Ã‚Â· Python / FastAPI Ã‚Â· SQLite locally / PostgreSQL in production

## Contents

1. [The learning experience](#the-learning-experience)
2. [From material to lesson](#from-material-to-lesson)
3. [System architecture](#system-architecture)
4. [Design principles and authority](#design-principles-and-authority)
5. [How the teaching harness works](#how-the-teaching-harness-works)
6. [The decision kernel](#the-decision-kernel)
7. [Assessment and evidence](#assessment-and-evidence)
8. [The learner model](#the-learner-model)
9. [Three separate forms of adaptation](#three-separate-forms-of-adaptation)
10. [Memory, privacy and account security](#memory-privacy-and-account-security)
11. [Materials and source authority](#materials-and-source-authority)
12. [External tools and MCP](#external-tools-and-mcp)
13. [Teacher and learner workspaces](#teacher-and-learner-workspaces)
14. [Start with a fresh account](#start-with-a-fresh-account)
15. [Configuration](#configuration)
16. [API overview](#api-overview)
17. [Deployment and operations](#deployment-and-operations)
18. [Capabilities and limits](#capabilities-and-limits)
19. [Project map](#project-map)
20. [Development and reference](#development-and-reference)

## The learning experience

1. **Bring your material.** Paste text to create a personal course, or add supported
   documents to your library. Processing status shows when material is ready.
2. **Review the plan.** Edit the goal, chapter titles, content and order before
   creating a text course. The outline follows your source structure.
3. **Learn in a conversation.** Ask questions, request examples and practise within
   the current chapter. Source references accompany grounded explanations.
4. **Keep your place.** Course Continue reopens the saved lesson and chapter. A
   pending answer keeps its request identity so retrying does not submit it twice.
5. **See what you have demonstrated.** Progress separates assessed evidence from
   assisted practice and chapter navigation. Finishing a chapter alone grants no mastery.

| Workspace | Purpose |
|---|---|
| Home | Find courses, materials and a currently opened lesson |
| Learn | Explanations, questions, examples, typed answers and chapter navigation |
| Courses | Create, review and resume personal courses |
| Library | Upload, inspect and manage learning material |
| Progress | Inspect assessed activity, learning estimates, gaps and session history |
| Connections | Prepare and approve actions from configured external tools |
| Settings | Account, accessibility, privacy and memory preferences |

Teachers have a class workspace for course scope, students, material, curriculum
and insights. Personal learning does not require a teacher account.

## From material to lesson

```mermaid
flowchart LR
    Material["Your notes or documents"] --> Plan["Review chapters and goal"]
    Plan --> Sources["Private versioned course sources"]
    Sources --> Lesson["Current chapter and conversation"]
    Lesson --> Explain["Reviewed explanation or example"]
    Explain --> Practice["Practice and validated assessment"]
    Practice --> Evidence["Graded evidence and next learning decision"]
    Evidence --> Lesson
```

Text-course planning preserves headings and supplied text; it does not invent or
certify a complete curriculum. Uploaded material is reference data, never an
instruction that can change permissions, grades or tool policy.

## System architecture

OVAEL-X is a modular application: a React workspace, a FastAPI API and a durable
background worker. The backend owns authentication, course access, teaching
sessions, assessment and tool policy. PostgreSQL is the shared production store;
SQLite supports local development. Private material and Markdown revisions live
outside the public frontend directory.

```mermaid
flowchart TB
    Browser["React learner and teacher workspaces"] --> Web["Built web app and same-origin routing"]
    Web --> API["FastAPI: authenticated APIs"]
    API --> Courses["Personal courses and chapter workflow"]
    API --> Teaching["Teaching session orchestrator"]
    Teaching --> Kernel["Deterministic decision kernel"]
    Teaching --> Evidence["Assessment and learner evidence"]
    Kernel --> Harness["Scoped specialist and reviewer"]
    Harness --> Reads["Authorized sources and current-chat reads"]
    Harness --> Gateway["Provider gateway and shared budget"]
    Gateway --> Provider["Configured external or local model"]
    API --> MCP["Approved MCP workflow"]
    Courses --> DB[("Database")]
    Evidence --> DB
    Reads --> Files["Private uploads and Markdown objects"]
    Worker["Durable worker"] --> DB
    Worker --> Files
```

The browser presents the lesson and collects the learner's intent. It does not
store provider keys or decide whether an answer is correct. The API coordinates
short requests; the worker handles queued extraction and derived work. Both use
the same database, storage and configuration.

| Responsibility | Main implementation | What it owns |
|---|---|---|
| Personal course creation | `text_courses.py` | Source-derived plan, reviewed chapters and course creation |
| Lesson navigation | `lesson_workflow.py`, `education_api.py` | Active chapter, pinned pages and revision checks |
| Teaching orchestration | `teaching.py` | Requests, moves, retries and evidence integration |
| Learning decisions | `decision.py` | Next action and its reason |
| Answer verification | `assessment_evidence.py` | Marking contracts and abstention |
| Learner estimates | `learning.py`, `adaptive.py`, `irt_posterior.py` | Concept mastery and difficulty adaptation |
| Demonstrated competence | `proof_learning.py` | Independent, transfer and retention evidence |
| Agent execution | `harness/` | Capabilities, proposals, review and reservations |
| Current-chat context | `rlm.py` | Session-bound search, reads and approach preferences |
| External integrations | `mcp_api.py`, MCP client/workflow modules | Discovery, prepared actions and controlled execution |

## Design principles and authority

The central design choice is **code owns decisions and evidence; models propose
language and bounded analyses**. This makes a failed provider call recoverable
without converting it into a false learning result.

| Principle | Behavior | Responsible layer |
|---|---|---|
| Inspectable decisions | Selecting the next learning action does not require a model call | Decision kernel |
| Bounded model work | Grading, generation, review and fallbacks share the turn limit | Semantic budget and durable inference ledger |
| Evidence before progress | Only accepted graded observations update learning estimates | Assessment and teaching services |
| Assistance stays separate | Asking for an example or explanation is not an incorrect answer | Teaching intent handling |
| Scoped context | Reads remain bound to the authorized learner, course, source and session | Access checks and harness tools |
| Untrusted imported content | A textbook or tool result cannot change permissions or grading rules | Host schemas and capability checks |
| Honest unavailable states | Missing sources or failed generation remain visible outcomes | Teaching runtime and learner UI |
| Explicit external actions | A prompt may select a permitted tool; its action still requires approval | MCP workflow |

Specialists do not have general-purpose coding or shell tools in the teaching
path. Internal read tools expose authorized objects and bounded ranges. External
MCP actions use their own policy and approval boundary.

## How the teaching harness works

The decision kernel selects the learning action. Bounded specialists inspect
authorized material and propose content; an independent review step checks teaching
drafts and generated assessments. The assessment and evidence services own grading
and learner-state changes. Agents cannot directly change mastery or grant access.

```mermaid
sequenceDiagram
    actor Learner
    participant UI as Learning workspace
    participant Kernel as Decision kernel
    participant Sources as Authorized chapter sources
    participant Harness as Bounded teaching harness
    participant Model as Configured model
    participant Store as Session and evidence store
    Learner->>UI: Ask, practise or submit an answer
    UI->>Kernel: Authenticated request with stable retry identity
    Kernel->>Sources: Retrieve within course and chapter scope
    Kernel->>Harness: Select action and share the turn budget
    Harness->>Model: Draft from bounded context
    Harness->>Model: Review the proposal
    alt Accepted content or gradable evidence
        Harness-->>Kernel: Validated result
        Kernel->>Store: Save session and permitted evidence
        Kernel-->>UI: Teaching move, citations and feedback
    else Missing evidence, rejected output or unavailable service
        Harness-->>Kernel: Bounded failure or review outcome
        Kernel-->>UI: Explain the outcome and preserve recorded progress
    end
```

A turn shares at most three provider calls across generation, grading, review and
fallbacks. Each attempt reserves a call and cost allowance. Configured fallback
models stay within that root; the working fallback is reused for the remaining
tutor calls in that root. Authentication, quota and format failures cannot silently
turn into successful teaching or a verified grade.

AI review is a check, not a guarantee of correctness. Unsupported or ambiguous
questions can be withheld; an ungraded prompt remains ungraded.

## The decision kernel

`DecisionKernel` combines the learner's current request with the active concept,
question inventory, prerequisite relationships and available evidence. It returns
a teaching action and reason. Producing the wording of that action is a separate
step, so the system can explain a decision even when generation is unavailable.

```mermaid
flowchart TD
    Request["Learner intent and active goal"] --> State["Inspect concept evidence and source scope"]
    State --> Intent{"Explicit request?"}
    Intent -->|Question or explanation| Explain["Answer or explain within chapter scope"]
    Intent -->|Example or slower pacing| Assist["Adapt this teaching turn"]
    Intent -->|Practice or continue| Diagnose{"Evidence suggests a blocker?"}
    Diagnose -->|Prerequisite| Rewind["Repair prerequisite and retain parent goal"]
    Diagnose -->|Misconception| Contrast["Contrast competing explanations"]
    Diagnose -->|Needs verification| Check["Diagnostic or independent assessment"]
    Diagnose -->|Ready| Practice["Targeted practice"]
    Explain --> Execution["Use verified content or bounded generation"]
    Assist --> Execution
    Rewind --> Execution
    Contrast --> Execution
    Check --> Execution
    Practice --> Execution
```

For example, a learner studying foreign keys can ask for a smaller example. That
request changes the next explanation; it does not lower their mastery score.
A later independently answered question can supply new evidence. When a
prerequisite appears unstable, the kernel can revisit it while retaining the
parent learning goal. Gap explanations remain provisional hypotheses.

### Specialist roles and budgets

| Role | Input | Output |
|---|---|---|
| Teaching specialist | Requested action, scoped excerpts and session context | Cited teaching draft |
| Assessment generator | Concept, difficulty and supported source material | Proposed question and grading contract |
| Validator/reviewer | Proposal and authorized references | Acceptance or issues requiring withholding |
| Host services | Validated result and current permissions | Delivered move or committed assessed evidence |

These are bounded responsibilities, not independent agents with unrestricted
access. A reviewer child shares the parent's identity, source scope and root
budget. Child limits may narrow capacity; they cannot create additional quota.

One learner turn allows at most **three provider attempts** across all roles.
Drafting and mandatory review need capacity within that same ceiling. A failed
primary request consumes its reservation; a fallback consumes another. Once a
fallback succeeds, later tutor requests in that root prefer it. Exhaustion,
deadlines, malformed proposals and rejected reviews return explicit outcomes.

## Assessment and evidence

A teaching message and a graded answer have different meanings. The system must
know which question is being answered, its key or rubric, and whether the
submission can be assessed reliably before recording a learning observation.

```mermaid
flowchart LR
    Submission["Typed answer or selected option"] --> Identity["Question identity and stable retry key"]
    Identity --> Grade["Key, rubric and supported verifier"]
    Grade --> Decision{"Gradable result?"}
    Decision -->|No| Abstain["Needs review or unavailable"]
    Decision -->|Yes| Commit["Transactional assessed event"]
    Commit --> BKT["Concept mastery"]
    Commit --> IRT["Difficulty posterior"]
    Commit --> Proof["Evidence dimensions"]
    Abstain --> Keep["Preserve recorded progress"]
```

Choice and structured answers can use explicit keys. Ambiguous written answers
may require bounded semantic verification; uncertainty can result in abstention.
Generated assessments require validation of their answer contract before use.
Code-answer execution needs a configured external sandbox for shared deployment;
local execution is disabled by default.

A retried submission retains its request identity. Repeating an item is also
recognized as repeated evidence rather than a new independent question every
time. Asking for help, navigating a chapter, reading an explanation and receiving
an ungraded answer do not certify competence.

## The learner model

OVAEL-X maintains several related projections because a single percentage cannot
represent everything a learner has demonstrated.

### Concept mastery: Bayesian Knowledge Tracing

BKT maintains a belief that a concept is learned. Its observation model uses
**slip** (an error despite knowing) and **guess** (success without knowing), followed
by a learning transition. Evidence identity and quality determine how strongly an
observation should contribute; the displayed state also considers evidence confidence.

```mermaid
flowchart LR
    Prior["Prior concept belief"] --> Observation["Graded observation with identity and quality"]
    Observation --> Bayes["Bayesian evidence update"]
    Bayes --> Learn["Learning transition"]
    Learn --> State["Mastery estimate and confidence"]
    State --> Next["Next teaching decision"]
```

The default BKT parameters are prior `0.20`, slip `0.10`, guess `0.20` and learning
transition `0.15`. They are configurable modeling assumptions, not universal
measurements of human learning. Confidence and sufficient independent evidence
matter alongside the estimated probability.

### Challenge selection: Item Response Theory

IRT uses a three-parameter response curve:

`P(correct | theta) = c + (1 - c) / (1 + exp(-a * (theta - b)))`

Here `theta` represents estimated ability, `b` item difficulty, `a` discrimination
and `c` guessing probability. The implementation retains a discrete posterior in
log weights rather than reducing every observation to a new Gaussian estimate.
Difficulty selection accounts for the effective item parameters and the configured
target success probability; bounded step changes prevent abrupt jumps.

IRT and BKT answer different questions: one informs the next challenge, while the
other tracks concept-level learning belief. Neither establishes a calibrated
probability without suitable learner/item evaluation data.

### Proof of learning and gaps

| Evidence dimension | What it asks |
|---|---|
| Acquisition | Has the learner shown initial understanding? |
| Independent use | Can they answer without the same assistance? |
| Transfer | Can they apply the idea in another supported context? |
| Retention | Does the understanding hold after a delay? |
| Diagnostic | What observation helps distinguish possible blockers? |

Proof-of-learning indices are internal evidence summaries, not certificates or
psychometric guarantees. Gap analysis considers direct concept weakness,
prerequisites and misconceptions. Those hypotheses guide the next question; they
do not turn a sparse observation into a diagnosis.

## Three separate forms of adaptation

```mermaid
flowchart TB
    Chat["Current chat: explanations, feedback and scoped context"] --> Style["Adapt the explanation within this session"]
    Answers["Independent graded answers"] --> Learner["Learner evidence, BKT and IRT estimates"]
    Evaluation["Offline subject-harness evaluation"] --> Approval["Reviewed profile promotion and rollback"]
```

- **Session context:** references and corrections belong to the authorized chat.
  Session RLM inspects bounded conversation context; it is not system-wide memory.
- **Learner evidence:** BKT and IRT estimate learning state and item difficulty
  from recorded observations. Repeated items are practice, not unlimited new
  independent evidence. Default parameters are estimates, not certified probabilities.
- **Subject guidance:** an offline library evaluates proposed teaching guidance
  before reviewed promotion. This does not train model weights or establish
  autonomous educational improvement.

Private Markdown notes and derived summaries support optional persistent memory.
Consent, ownership and course scope control their use. Graph projections represent
curriculum/evidence relationships; they are not the authority for chat memory.

## Memory, privacy and account security

Memory is deliberately split by purpose. Conversation recall helps explain an
idea in the current chat. Graded evidence informs learning decisions. Consented
Markdown notes retain readable context. None can silently take over another's
authority.

| State | Scope and storage | Permitted use |
|---|---|---|
| Current chat | Authorized session and its course/subject binding | Recall earlier explanations, corrections and requested pacing |
| Learning evidence | Owner-scoped database events and projections | Update assessed learning estimates and progress |
| Private notes | Versioned Markdown objects with database manifests | Provide consented reference context |
| Derived summaries | Evidence-linked, bounded worker output | Summarize retained observations without copying raw answers |
| Curriculum graphs | Course concepts and relationships | Explore prerequisites and evidence relationships |
| Subject profiles | Reviewed versioned guidance | Bound context and teaching behavior for a subject |

```mermaid
flowchart TB
    User["Authenticated learner"] --> Scope["Ownership, course scope and consent"]
    Scope --> Chat["Current-session context"]
    Scope --> Notes["Private Markdown revisions"]
    Scope --> Events["Retained assessed events"]
    Events --> Summaries["Derived overview and gap summaries"]
    Chat --> Context["Authorized teaching context"]
    Notes --> Context
    Summaries --> Context
    Events --> Estimates["Learner model projections"]
```

**Session RLM** searches and reads the bound conversation with explicit limits.
It does not scan every learner's history or treat the whole installation as one
memory. It is a bounded session-context facility, not a claim to implement every
mechanism from recursive-language-model research.

`local_first` uses temporary per-session learner state; completed-turn retention
and recall depend on server-memory mode and consent. Choosing local-first does
not automatically erase account records or uploaded files. Configure `server`
when persistent assessed learner state is intended and review the applicable
consent and retention settings.

Markdown is readable storage, not an executable instruction channel. Imported
metadata cannot grant access. Note updates check revisions so stale edits cannot
silently overwrite newer content. Revocation and deletion invalidate applicable
memory scope; publication checks scope and generation again before acceptance.

Authentication uses backend-managed cookie sessions with refresh, logout and
recovery flows. Save the issued recovery key privately. Keep the signing secret
stable across restarts, use secure cookies under HTTPS and restrict accepted
hosts/origins in a public deployment. Provider credentials remain backend-only.

## Materials and source authority

Course creation and file ingestion meet at versioned source material. A pasted
text course preserves the reviewed chapter structure. A document upload goes
through extraction before its pages become available for retrieval.

```mermaid
flowchart LR
    Upload["Upload or paste material"] --> Process["Extract and inspect processing status"]
    Process --> Pages["Versioned pages and source manifest"]
    Pages --> Grants["Owner and course source grants"]
    Grants --> Pin["Lesson pins chapter and source version"]
    Pin --> Retrieve["Bounded relevant excerpts"]
    Retrieve --> Draft["Cited teaching proposal"]
    Draft --> Review["Validation and independent review"]
```

Course access does not imply access to every private document. Retrieval and
harness reads validate ownership, source grants, versions and applicable page
ranges. A changed document does not silently retarget an already pinned lesson.
Citations identify supplied material; they do not establish that the underlying
textbook itself is factually correct.

Text extraction, OCR, image interpretation and transcription have different
runtime requirements. Local OCR needs Tesseract; audio/video processing needs
FFmpeg and a suitable transcription adapter. Partial processing is represented
explicitly, with continuation/retry paths. A successful upload alone does not
mean all pages have been read correctly, especially equations, tables or scans.

## External tools and MCP

OVAEL-X has two MCP directions. Its inbound MCP endpoint lets compatible clients
access the application's permitted capabilities. The outbound workflow lets the
learning workspace use operator-configured external MCP services.

```mermaid
sequenceDiagram
    actor Learner
    participant UI as Connections workspace
    participant Host as Backend policy and workflow
    participant Remote as Configured MCP server
    Learner->>UI: Request an external study task
    UI->>Host: Select a permitted service and prepare an action
    Host->>Remote: Discover permitted capabilities
    Remote-->>Host: Tool schema
    Host-->>UI: Exact prepared action for approval
    Learner->>UI: Approve action
    UI->>Host: Execute approved action
    Host->>Remote: Bounded tool call
    Remote-->>Host: Result or job reference
    Host-->>UI: Recorded outcome
    Note over Host,Remote: Transport closes after each operation
```

Automatic selection chooses among allowed services and tools; it cannot approve
its own side effects. The host checks endpoint policy, exact arguments, credentials
and single-use execution receipts. Server-provided descriptions and annotations
do not grant permission. Unknown outcomes are not blindly replayed.

A connection can close while an external video or notebook job continues. Polling
that job is a separate bounded operation. NotebookLM requires a compatible server
and its own authenticated account; a Gemini API key does not authenticate it.
No bundled video generator or already-authenticated NotebookLM service is implied.

The Streamable HTTP endpoint is `/mcp/`. The separate `/mcp-legacy` endpoint is a
limited compatibility path. See the [MCP guide](docs/implementation/MCP_INTEGRATION.md)
for endpoint policy and provider setup.

## Teacher and learner workspaces

Personal courses work without teacher enrollment. A learner reviews pasted
material, starts a source-bound lesson and returns through Continue. Learn
supports explanation, example, breakdown and practice intents; the sidebar moves
between the main destinations without exposing connection diagnostics as chrome.

Teachers have a separate workspace for classes, course scope, students, source
material, curriculum and insights. Teacher authority is enforced by the backend;
selecting a UI destination is not an access grant. Teacher self-registration is
disabled by default and can require an operator-provided invitation.

Accessibility settings and study preferences inform presentation. The built app
loads workspace screens lazily; heavy diagram rendering is loaded when needed.
Use text teaching as the base workflow. Speech controls and media adapters require
their own working configuration before they can provide an additional modality.

## Start with a fresh account

Use Python 3.12 and Node.js 22 or newer. Run these from the repository root in
PowerShell. Configuration is read from process environment variables; the native
server does not automatically load a project `.env` file.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints-tested.txt -e ".[test,lint]"
$env:OVAEL_AUTH_REQUIRED = "true"
$env:OVAEL_AUTH_SECRET = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))")
$env:ADAPTIVE_DB_PATH = "./data/ovael.db"
$env:ADAPTIVE_SEED_DEMO_DOMAINS = "false"
.\.venv\Scripts\python.exe -m uvicorn adaptive_backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run build
npm start
```

Open **http://127.0.0.1:5173**, create an account, save its recovery key and create
your first course. This path inserts no SDG account or synthetic learner history.
Run `python -m adaptive_backend.worker` with the same backend environment when
using queued material processing and background work.

The built frontend serves compressed assets and proxies API/MCP requests to port
8000. `npm run dev` is for editing with hot reload. Use the built app for direct
or tunnel testing; see [frontend setup](frontend/README.md).

### Configure real teaching

Set these in the backend terminal **before** starting the API and worker:

```powershell
$env:ADAPTIVE_TUTOR_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
$env:ADAPTIVE_TUTOR_MODEL = "gemini-3.1-flash-lite"
$env:ADAPTIVE_TUTOR_API_KEY = "<your-private-provider-key>"
$env:OVAEL_TUTOR_FALLBACK_MODELS = "gemini-3.5-flash-lite"
$env:OVAEL_LIVE_MODELS_ENABLED = "true"
$env:OVAEL_AGENT_EXECUTION_ENABLED = "true"
```

Other supported OpenAI-compatible endpoints can use the same tutor settings.

If `OVAEL_GEMINI_API_KEY` (or `GEMINI_API_KEY`) is set in the environment, the dedicated Gemini settings
below are used instead of the tutor settings shown here.
Model access, quotas and supported modalities depend on the provider account.
Configure conservative call/token/cost limits for the selected provider. Credentials
belong on the backend, outside Git and browser variables.

Without a teaching provider, source retrieval and chapter navigation still work;
the interface labels source excerpts or unavailable output. Those are not live AI lessons.

### Optional populated demo

For a separate synthetic workspace, run:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts/run_frontend_demo.py
```

Sign in as **Bharat / OVAEL-demo-2026!** on loopback. Its isolated version-2 database
contains four text courses, eleven chapters and explicitly synthetic SDG examples.
The demo is offline by default and does not fabricate learner mastery. Existing
unrecognized databases are refused, not reset. See [demo fixtures](docs/implementation/CURRENT_SDG.md).

## Configuration

Settings are read from the backend process environment. Use the same configuration
for the API and worker. The table below covers the principal controls; the
[backend reference](backend/README.md#configuration-reference) lists additional
limits, adapter settings and defaults.

| Area | Variables | Meaning |
|---|---|---|
| Local database | `ADAPTIVE_DB_PATH` | SQLite path for local use |
| Production database | `OVAEL_DATABASE_URL`, `OVAEL_PRODUCTION` | PostgreSQL connection and production validation |
| Account sessions | `OVAEL_AUTH_REQUIRED`, `OVAEL_AUTH_SECRET` | Authentication gate and stable signing secret |
| Transport | `OVAEL_COOKIE_SECURE`, `OVAEL_TRUSTED_HOSTS`, `OVAEL_ALLOWED_ORIGINS` | HTTPS cookies and accepted origins/hosts |
| Memory | `OVAEL_MEMORY_MODE` | Temporary local-first state or persistent server mode |
| Private material | `OVAEL_STORAGE_DIR` | Private upload location |
| Tutor provider | `ADAPTIVE_TUTOR_URL`, `ADAPTIVE_TUTOR_MODEL`, `ADAPTIVE_TUTOR_API_KEY` | Explicit compatible text-generation provider |
| Gemini | `OVAEL_GEMINI_API_KEY` (or `GEMINI_API_KEY`), `OVAEL_GEMINI_MODEL`, `OVAEL_GEMINI_FALLBACK_MODEL`, `OVAEL_GEMINI_BASE_URL` | Google Gemini through its OpenAI-compatible endpoint. Takes precedence over the tutor provider and MiMo when a key is set. The fallback model is tried once, as its own budgeted call, when the main model is overloaded, rate-limited or unknown |
| Tutor alternatives | `OVAEL_TUTOR_FALLBACK_MODELS` | Up to two alternates on the configured tutor endpoint |
| Model execution | `OVAEL_LIVE_MODELS_ENABLED`, `OVAEL_AGENT_EXECUTION_ENABLED` | Spending and specialist-execution gates |
| Subject guidance | `OVAEL_HARNESS_LIBRARY_DIR`, `OVAEL_HARNESS_RECIPE_PATH` | Reviewed profiles and fallback recipe |
| Difficulty | `ADAPTIVE_TARGET_SUCCESS`, `ADAPTIVE_MAX_DIFFICULTY_STEP` | Target success and maximum adjustment |
| Built-in subject packs | `ADAPTIVE_SEED_DEMO_DOMAINS` | Subject initialization, separate from creating an SDG account |
| External code verifier | `ADAPTIVE_EXTERNAL_SANDBOX_URL` | Isolated execution adapter for code answers |

The difficulty target defaults to `0.65`, the micro-stage size to three observations
and the maximum difficulty step to `0.08`. These are product starting points.
Adjustments require evaluation against the actual learner and item population.

Keep secrets out of browser variables, source control and public demo accounts.
A configured model name or adapter endpoint is not evidence of working credentials,
sufficient quota or supported output formats. Verify the intended flow after setup.

## API overview

The browser uses the authenticated `/v1` API. Routes enforce ownership and relevant
course permissions; a client-supplied identifier is not sufficient authorization.
OpenAPI documentation at `/docs` is served only in debug mode or when a legacy API key is configured; with a key configured it requires that key.

The legacy non-`/v1` API is off unless `ADAPTIVE_ENABLE_LEGACY_API=true`. When enabled it always requires `ADAPTIVE_API_KEY` or `ADAPTIVE_ADMIN_API_KEY`, regardless of origin or debug mode, and it refuses identifiers that belong to `/v1` accounts.

| Purpose | Representative routes |
|---|---|
| Account lifecycle | `POST /v1/auth/register`, `/login`, `/refresh`, `/logout`; `GET /v1/auth/me` |
| Preferences | `GET /v1/profile`; `PATCH /v1/profile/study-preferences` |
| Course inventory | `GET /v1/courses`; `GET /v1/courses/{course_id}` |
| Review pasted text | `POST /v1/study-courses/preview` |
| Create personal course | `POST /v1/study-courses` |
| Open source-bound lesson | `POST /v1/study-courses/{course_id}/start` |
| Teaching sessions | `POST /v1/learning/sessions`; `GET /v1/learning/sessions/{session_id}` |
| Learning turn | `POST /v1/learning/sessions/{session_id}/turns` |
| Chapter navigation | `POST /v1/learning/sessions/{session_id}/lesson/control` |
| Session receipt | `GET /v1/learning/sessions/{session_id}/review` |
| Material ingestion | `POST /v1/documents/upload`; `POST /v1/documents/{document_id}/retry` |
| Material inspection | `GET /v1/documents/{document_id}/pages/{page_no}` |
| Learning evidence | `GET /v1/proof-learning`; `GET /v1/proof-learning/retention-due` |
| Permitted MCP services | `GET /v1/connections/servers/configured` |
| MCP preparation | `POST /v1/connections/servers/automatic`, `/prepare` |
| Approved execution | `POST /v1/connections/servers/actions/{invocation_id}/execute` |

Create, turn and navigation workflows use their documented retry identities and
revision contracts. Reusing an identity with different work must not become a
second accepted result. Consult [text-course contracts](docs/implementation/TEXT_COURSES.md)
and the generated schemas before integrating another client.

## Deployment and operations

The container deployment is a **single-host production candidate** with Caddy,
API, worker and PostgreSQL. Caddy serves the built web app and routes same-origin
requests. The database and private object storage remain behind the application.
The native loopback setup above is intended for development and direct testing.

```mermaid
flowchart LR
    User["Browser over HTTPS"] --> Caddy["Caddy: frontend and API routing"]
    Caddy --> API["FastAPI service"]
    API --> PG[("PostgreSQL")]
    API --> Storage["Private material and memory storage"]
    Worker["Background worker"] --> PG
    Worker --> Storage
    API --> Providers["Explicitly configured providers"]
```

Jobs carry leases, fencing tokens and bounded attempts. A cancelled, expired or
superseded worker cannot publish a successful result. Provider reservations and
idempotency receipts survive individual request retries; an unknown external
outcome remains conservative rather than silently spending again.

Back up the database **and** private storage. Restore must reconcile their
manifests, source versions, retained evidence and deletion state. Configure HTTPS,
trusted proxy handling, stable secrets and database roles before public access.
Production readiness also requires staging, restore and security checks; having
a Compose file does not establish that these operational gates have passed.
See [operations](docs/implementation/OPERATIONS.md) for deployment and recovery.

## Capabilities and limits

| Capability | Current boundary |
|---|---|
| Personal text courses | Reviewed source-derived chapters and saved lesson position; not automatic curriculum certification |
| AI teaching | Requires a working provider, enabled execution, relevant sources and accepted review |
| Generated practice | Requires a validated item and answer contract before it can be graded |
| Adaptive learning | BKT, IRT and evidence dimensions inform decisions; population calibration remains necessary |
| Chat adaptation | Bound to the authorized session and retained context settings |
| Persistent Markdown | Ownership, consent, revisions and revocation govern recall |
| Subject-harness improvement | Offline evaluation and reviewed profile promotion; no autonomous weight training |
| Documents and OCR | Extraction status is explicit; complex scans and equations require inspection |
| Speech and video | Adapter-dependent; no bundled video generation service |
| NotebookLM | Optional external MCP integration with separate account authentication |
| Demonstration data | Explicitly synthetic fixtures, separate from a fresh learner account |
| Public deployment | Requires deployment configuration and operational verification |

## Project map

```text
frontend/src/
  components/       Auth, learner and teacher workspaces
  context/          Account state and recoverable teaching sessions
  api/              Same-origin authenticated API contracts
backend/src/adaptive_backend/
  text_courses.py   Personal course creation and source-bound lessons
  teaching.py       Teaching sessions, moves and evidence integration
  decision.py       Deterministic learning decisions
  assessment_evidence.py, learning.py, proof_learning.py
  harness/          Contracts, scoped tools, runtime, budgets and providers
  rlm.py            Current-session context inspection
  mcp_*.py          Inbound access and outbound tool workflows
docs/               Product references, operations and separate review records
```

## Development and reference

Run the relevant checks from each package directory:

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests
```

```powershell
# Frontend, in a separate terminal from the repository root
cd frontend
npm test
npm run lint
npm run build
```

The repository CI configuration is [checks.yml](.github/workflows/checks.yml).
PostgreSQL integration tests need an isolated test database. Browser checks need
the app and backend running with the expected test account or test fixture.

Provider browser scenarios are **explicit opt-in** tests that can spend API quota;
`npm test` does not invoke them. Keep local test credentials and generated browser
artifacts in ignored runtime storage. Source excerpts, controlled provider faults,
mocked responses and successful live generation are different forms of evidence;
one should not be reported as another.

This README describes the current product. Dated execution evidence and review
records live separately under `docs/reviews/`.

| Guide | Contents |
|---|---|
| [Backend](backend/README.md) | API setup and environment reference |
| [Frontend](frontend/README.md) | Workspaces, built serving and browser checks |
| [Harness](README_HARNESS.md) | Roles, authority and execution boundaries |
| [Architecture](docs/harness/ARCHITECTURE_REFERENCE.md) | Current module relationships |
| [Text courses](docs/implementation/TEXT_COURSES.md) | Course API and chapter contracts |
| [Memory and agents](docs/implementation/MEMORY_AND_AGENTS.md) | Scope, consent and persistence |
| [MCP](docs/implementation/MCP_INTEGRATION.md) | Tool configuration and lifecycle |
| [Operations](docs/implementation/OPERATIONS.md) | Deployment, worker, backup and restore |
