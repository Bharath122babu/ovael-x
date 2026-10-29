# OVAEL-X

**Learn from your own material, one idea at a time.**

OVAEL-X is a learning workspace for personal courses, source-guided AI teaching
and practice. Paste notes, review the chapter outline, set a goal and start a
lesson. Ask for an explanation, work through an example, answer a question and
return to the same chapter later.

**Version 5.1.0 · Development release**
React 18 / TypeScript / Vite · Python / FastAPI · SQLite locally / PostgreSQL in production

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

## Materials, tools and deployment

- **Materials:** versioned text extraction and source scoping underpin retrieval.
  OCR requires its runtime; scanned equations, tables and languages need their own
  extraction checks. A ready document is not a factual endorsement of its content.
- **External tools:** the backend selects from operator-configured MCP services,
  prepares exact arguments and requires approval for actions. Connections close
  after calls; a remote job can continue separately. NotebookLM needs a configured
  server and separate account authentication. No video generator is bundled.
- **Privacy:** authenticated ownership, course access, source grants and consent
  apply across retrieval, tools and memory. Notes do not alter grades or permissions.
- **Production:** Compose uses PostgreSQL, API, worker and Caddy with same-origin
  routing. Native loopback setup is development, not a production deployment.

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

Run backend `pytest` and frontend `npm test`, `npm run lint`, `npm run build`.
Provider browser tests are explicit opt-in tests that can spend API quota; the
ordinary frontend suite does not invoke them. PostgreSQL integration tests need
an isolated test database.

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
