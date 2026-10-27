# OVAEL-X

**Adaptive education with chat-scoped memory, evidence-based progression, and bounded specialist agents.**

OVAEL-X connects a learner's conversation, course materials and assessed work. A deterministic control plane owns access, evidence, progression and spending. Language models explain, inspect authorized context and propose teaching content inside those boundaries.

The runtime has three distinct feedback loops: the current chat adapts its explanation style; the learner model updates from independent graded evidence; an offline harness lab evaluates subject-specific guidance before reviewed promotion. Their memory, authority and budgets stay separate.

**Version 5.0.0** · Python 3.11+ / FastAPI backend · React 18 + TypeScript + Vite frontend · Research and development release

Use [the operations guide](docs/implementation/OPERATIONS.md) for deployment and restore, and [the MCP guide](docs/implementation/MCP_INTEGRATION.md) for provider integration. Run the API and durable worker together for material processing. PostgreSQL is the production database; SQLite supports local development and isolated demonstrations.

## Populated OVAEL frontend demo

The warm-white learner workspace adapts the supplied OVAEL v0.01 frontend to this repository's cookie-authenticated backend. Five destinations cover Chat, Courses, Materials, Progress, and Settings. Chat uses a conversation and composer; Materials combines documents, notes, images, audio, and video. Progress contains practice suggestions, the topic map, and skills. Mermaid diagrams render causal maps and fenced teaching content. Provider setup and integrations live in Settings.

Start an isolated synthetic account in two terminals:

```powershell
cd backend
.venv/Scripts/python.exe scripts/run_frontend_demo.py
```

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open http://127.0.0.1:5173/ and sign in as **Bharat** with **OVAEL-demo-2026!**. These are public demo credentials for the loopback synthetic database. The seed creates five personal courses, eight curated AI judgment questions, two generated source notes, completed practice history, and retained diagnostic evidence. Rerunning preserves demo edits and refuses to reset an unrecognized database. The default database is `backend/runtime/frontend-integration-demo.db`.

The demo disables external model and speech services by default. Verified questions, retrieval, evidence, and causal analysis remain usable. Add `--live-models` only when valid provider configuration is available. OCR and speech transcription require configured adapters. Engagement points come from saved activity and do not represent mastery or redeemable rewards.

---

## Contents

1. [Overview](#overview)
2. [Design principles](#design-principles)
3. [A learning turn, end to end](#a-learning-turn-end-to-end)
4. [System architecture](#system-architecture)
5. [The decision kernel](#the-decision-kernel)
6. [Assessment and evidence](#assessment-and-evidence)
7. [The learner model](#the-learner-model)
8. [Knowledge and course materials](#knowledge-and-course-materials)
9. [Privacy and security](#privacy-and-security)
10. [Integrations and classroom features](#integrations-and-classroom-features)
11. [The web workbench](#the-web-workbench)
12. [Getting started](#getting-started)
13. [Configuration](#configuration)
14. [API overview](#api-overview)
15. [Testing and continuous integration](#testing-and-continuous-integration)
16. [Project layout](#project-layout)
17. [Capabilities and limits](#capabilities-and-limits)
18. [Further reading](#further-reading)

---

## Overview

OVAEL-X is a tutoring system. A learner chooses a course and a topic. The system then teaches, asks questions, marks the answers, keeps a running picture of what the learner has demonstrated, and decides what to do next: explain again, give a hint, show an example, step back to an earlier idea, or test again.

Its defining choice is **where AI is allowed to act**. Every decision about what happens next is made by ordinary, inspectable code. A language model is consulted only for work that code cannot do itself, such as writing a fresh explanation or judging an ambiguous written answer, and each learner-turn request may make at most three such calls. When the system cannot verify an answer, it says so instead of guessing, and an unverified answer never changes the learner's recorded progress.

**An illustration.** The system works like a small tutoring centre with four roles, each of which is a real component:

| Role | Component | Responsibility |
| --- | --- | --- |
| Head tutor | `DecisionKernel` | Decides the next step from a fixed rulebook. Never consults the AI. |
| Examiner | `AssessmentEvidenceEngine` | Marks answers. Abstains when correctness cannot be established. |
| Record keeper | `MemoryCurator` | The only component allowed to change what the system believes the learner knows. |
| Outside consultant | `SemanticCoprocessor` with `SemanticBudget` | Writes or judges language when needed, within a hard call limit. |

---

## Design principles

Each principle below is enforced in code, not merely documented.

| Principle | What it means in practice | Enforced in |
| --- | --- | --- |
| Code decides, AI assists | Planning the next move makes zero model calls. | `decision.py` (`DecisionKernel.plan`) |
| Hard call ceiling | Each learner-turn request shares a budget of three model calls across grading and the next move. Every call must reserve a slot first; an exhausted budget falls back to non-AI behaviour. | `inference.py` (`SemanticBudget`), `teaching.py` |
| Abstain rather than guess | Answers that cannot be verified are returned as "needs review", not marked right or wrong. | `assessment_evidence.py` |
| Only graded evidence counts | An answer with no score is never written to the mastery, difficulty, or proof-of-learning state. | `teaching.py` (`_evaluate_current`) |
| Help is not failure | Asking for an explanation or an example is not recorded as an incorrect attempt. | `teaching.py` (`turn`) |
| No invented lessons | Without a configured model, the learner sees a labelled source excerpt or an explicit "instruction unavailable" message. | `teaching.py` (`_generate_explanation`) |
| Privacy by default | The default `local_first` mode keeps per-session learner state in a temporary copy that is scrubbed afterwards. | `teaching.py`, `config.py` |
| External AI is advisory | Connected AI applications can suggest a teaching strategy but cannot change learner state. | `mcp_server.py` |

---

## A learning turn, end to end

When a learner submits an answer, one request flows through the system:

1. The web app packages the answer into a typed submission (text, choice, number, code, transcript, or a mix) and sends it with an idempotency key, so a retried request is never counted twice.
2. The examiner grades it against the question's answer key, or abstains.
3. If, and only if, the answer received a score, the record keeper updates mastery, difficulty, and proof-of-learning state.
4. The gap analysis refreshes its view of where the learner is struggling and why.
5. The decision kernel plans the next move using code alone.
6. If that move needs new language (an explanation or a new question), the semantic coprocessor produces it within the remaining budget.
7. The response returns the next move, the evidence recorded, and a privacy-safe trace of the decision.

```mermaid
sequenceDiagram
    autonumber
    actor L as Learner
    participant W as Web app
    participant T as TeachingService
    participant A as AssessmentEvidenceEngine
    participant M as MemoryCurator
    participant G as CausalGapEngine
    participant K as DecisionKernel
    participant S as SemanticCoprocessor

    L->>W: Answer (typed, choice, number, code, transcript)
    W->>T: POST /v1/learning/sessions/{id}/turns + Idempotency-Key
    T->>T: Replay stored result if the key was already used
    T->>A: Evaluate submission against the current item
    A-->>T: Score with confidence, or "needs review"
    alt Answer was graded
        T->>M: Record evidence event
        M-->>T: Updated mastery, diagnosis, difficulty
    end
    T->>G: Refresh gap analysis (derived, no raw text)
    T->>K: Plan next move (zero model calls)
    K-->>T: DecisionFrame with action, difficulty, call budget
    opt Move needs new language
        T->>S: Explain or generate a question within the budget
        S-->>T: Content, or nothing if budget or provider is unavailable
    end
    T-->>W: Next move, evidence, decision trace
    W-->>L: Feedback and next step
```

---

## System architecture

The backend is a FastAPI modular monolith with a separate durable worker. PostgreSQL coordinates production work, learner evidence and spending; SQLite supports local use. Private uploads and versioned Markdown live in managed file storage. The React workbench uses the authenticated API. Models, media adapters and external MCP services are configured capabilities.

```mermaid
flowchart LR
    subgraph Client
        B["Browser<br/>React workbench"]
        X["AI applications<br/>via MCP"]
    end

    subgraph Backend["OVAEL backend (FastAPI)"]
        API["/v1 REST API<br/>and /mcp endpoint"]
        CORE["Learning core<br/>decision, assessment,<br/>learner model"]
        KN["Knowledge layer<br/>documents, retrieval"]
        CHAT["Session RLM<br/>current-chat context"]
        AGENT["Specialist + reviewer<br/>closed read tools"]
        WORK["Durable worker<br/>ingestion and approved jobs"]
        LEDGER["Shared root ledger<br/>calls, deadlines, cost reservations"]
    end

    subgraph Storage
        DB[("PostgreSQL in production<br/>SQLite locally")]
        FS[("Private file storage<br/>uploads and Markdown")]
    end

    subgraph Optional["Optional external services"]
        LLM["Language models<br/>OpenAI-compatible"]
        MEDIA["OCR, speech-to-text,<br/>text-to-speech"]
        SBX["Code sandbox"]
    end

    B -- "same-origin HTTP<br/>(Vite proxy in development)" --> API
    X -- "scoped bearer token" --> API
    API --> CORE
    API --> KN
    API --> CHAT
    CHAT --> AGENT
    CORE --> AGENT
    AGENT --> LEDGER
    LEDGER --> DB
    CHAT --> DB
    WORK --> DB
    WORK --> FS
    WORK --> KN
    CORE --> DB
    KN --> DB
    KN --> FS
    CORE -. "bounded calls" .-> LLM
    AGENT -. "draft and independent review" .-> LLM
    KN -. "extraction" .-> MEDIA
    CORE -. "test execution" .-> SBX
```

### Backend module map

The module map shows the main ownership boundaries. Session context, factual retrieval, learner inference and the harness improvement library serve different purposes.

```mermaid
flowchart TB
    subgraph L1["Interface"]
        api["api_v1.py<br/>REST routes"]
        app["app.py<br/>wiring, middleware"]
        mcp["mcp_server.py<br/>mcp_protocol.py"]
    end
    subgraph L2["Orchestration"]
        teach["teaching.py<br/>sessions and turns"]
        chat["rlm.py<br/>chat memory and adaptation"]
        voice["speech.py<br/>voice calls"]
    end
    subgraph L3["Decision and semantics"]
        kernel["decision.py<br/>DecisionKernel"]
        sem["semantic.py<br/>SemanticCoprocessor"]
        budget["harness/budget.py<br/>durable root ledger"]
        agents["harness/runtime.py<br/>specialist and reviewer"]
        tools["harness/tools.py<br/>closed capabilities"]
        assess["assessment_evidence.py"]
    end
    subgraph L4["Learner model"]
        curator["state_control.py<br/>MemoryCurator"]
        learn["learning.py<br/>mastery, diagnosis"]
        adapt["adaptive.py + irt_posterior.py<br/>ability and posterior"]
        proof["proof_learning.py"]
        gap["causal_gap.py"]
        ped["pedagogy.py"]
    end
    subgraph L5["Knowledge"]
        docs["documents.py"]
        course["course_runtime.py<br/>learning_ir.py"]
        ret["retrieval.py<br/>source_research.py"]
        library["harness/subject_library.py<br/>reviewed subject guidance"]
    end
    subgraph L6["Persistence and adapters"]
        db["database.py + postgres_database.py<br/>memory.py"]
        models["harness/providers.py<br/>ModelGateway"]
        io["ocr.py, storage.py,<br/>jobs.py, io_runtime.py"]
    end
    L1 --> L2 --> L3 --> L4 --> L6
    L3 --> L5 --> L6
```

| Module | Responsibility |
| --- | --- |
| `app.py` | Builds the service graph, middleware (trusted hosts, CORS, security headers), and a legacy compatibility API. |
| `api_v1.py` | The `/v1` REST API, including authentication and CSRF checks at each route. |
| `teaching.py` | Runs learning sessions and turns: idempotency, the goal stack, move generation, and local-first state. |
| `decision.py` | `DecisionKernel`: produces one `DecisionFrame` per transaction without calling a model. |
| `semantic.py` | `SemanticCoprocessor`: explanation, question generation and validation, and ambiguous grading, all budgeted. |
| `inference.py` | `SemanticBudget`: per-turn call ceilings with parent and child budgets. |
| `assessment_evidence.py` | Modality-aware grading with explicit abstention. |
| `state_control.py` | `MemoryCurator`: the single writer of learner evidence and derived state. |
| `learning.py` | Bayesian Knowledge Tracing and gap diagnosis with information-gain question selection. |
| `adaptive.py` | Ability estimation and difficulty targeting. |
| `evidence_math.py`, `irt_posterior.py` | Shared evidence identity/weighting, validated response curves and a persisted posterior grid. |
| `rlm.py` | Current-chat context search, bounded turn reads, feedback and answer-style adaptation. |
| `harness/runtime.py`, `harness/tools.py`, `harness/actions.py` | Persisted task grants, a bounded read loop, specialist drafts and independent review. |
| `harness/recipes.py`, `harness/subject_library.py` | Candidate recipes, paired evaluation gates and reviewed subject instruction manifests. |
| `proof_learning.py` | Acquisition, independence, transfer, and retention evidence, plus the minimum-assistance policy. |
| `causal_gap.py` | Heuristic causes of learning gaps, with abstention and learner challenge. |
| `pedagogy.py` | Chooses a teaching approach from current state and past outcomes; includes the learner-twin view. |
| `documents.py` | Upload validation, text extraction, subject routing, and course concept graphs. |
| `course_runtime.py`, `learning_ir.py` | Course source policy, source roles, and typed learning objects compiled from material. |
| `retrieval.py`, `source_research.py` | Factual source retrieval and bounded expansion for non-chat research workflows. |
| `memory.py`, `database.py`, `postgres_database.py` | Evidence persistence, transactions, coordination and privacy controls. |
| `harness/providers.py` | OpenAI-compatible provider access, bounded HTTP I/O and a circuit breaker. |
| `mcp_server.py`, `mcp_protocol.py` | MCP tools, scopes, connection tokens, and the official SDK transport. |
| `ocr.py`, `speech.py` | OCR, speech-to-text, text-to-speech, and turn-based voice calls. |
| `subjects/` | Built-in subject seeds, the DSA code-evidence service, and the subject-pack registry. |

---

### Session RLM

Conversation memory belongs to one chat. The host retrieves relevant prior exchanges and gives the specialist two closed capabilities: search this chat and read a bounded range from a completed turn. A persisted grant binds each task and reviewer to that session. The model cannot select another chat or use broader private learner memory through these tools.

Explicit feedback such as “simpler,” “show an example” or “more detail” updates the session's answering preferences. Evaluated outcomes can suggest a worked example or an independent check. These preferences guide explanation; they cannot change grades, source authority or permissions. With saved-memory consent, the context survives restarts. Local-first and opted-out sessions use current client-supplied context.

```mermaid
flowchart LR
    U["Current learner request"] --> C["Current-chat context"]
    H[("Completed turns<br/>same session and owner")] --> C
    C --> D["Specialist draft"]
    D -- "bounded search or read" --> H
    D --> R["Independent reviewer"]
    R --> A["Delivered answer"]
    A --> F["Feedback and evaluated outcome"]
    F --> M[("Session capsule<br/>answering preferences")]
    M --> C
```

`GET /v1/learning/sessions/{id}/memory` exposes the scoped view; `?output=markdown` downloads its Markdown capsule. The transcript ledger is authoritative, while Markdown is a reconstructible view. This restricted context-inspection harness does not execute model-written Python or train model weights.

### Subject harness improvement

The offline harness lab separates a stable execution contract from editable pedagogical guidance. Reviewed issue codes produce context-focused, subject-guidance and composed candidates. Paired baseline/candidate measurements cover correctness, grounding, instruction safety, privacy, educational quality, latency and cost, including held-out cases. A candidate remains a proposal until it passes those gates and its exact report is reviewed for promotion.

```mermaid
flowchart TB
    I["Reviewed subject issues"] --> P["Propose bounded candidates"]
    B["Frozen baseline"] --> E["Paired development and held-out evaluation"]
    P --> E
    E --> G{"Quality, safety and resource gates"}
    G -- "fail" --> B
    G -- "pass" --> V["Review exact report hash"]
    V --> L[("Versioned subject manifests<br/>Markdown library index")]
    L --> S["Resolve current subject automatically"]
    S --> T["Pin profile hash to task"]
    T --> D["Draft and review under host rules"]
    L -. "previous manifest" .-> RB["Rollback"]
```

Profiles can change bounded context settings, a subset of existing read tools and subject-specific explanation guidance. Host permissions, grading rules, curriculum authority and spending caps remain outside that editable surface. Chat transcripts are not automatically copied into the subject library. Subject profiles are applied automatically to matching tasks, and a profile change invalidates an in-flight task's pinned configuration.

The operator entry point is `backend/scripts/harness_recipes.py`: `subject-propose`, `evaluate`, `subject-promote`, and `rollback`. Set `OVAEL_HARNESS_LIBRARY_DIR` for the reviewed library. Candidate generation itself does not establish better teaching; that conclusion comes from independently measured outcomes.

Subject profiles are consumed by the specialist path when `OVAEL_AGENT_EXECUTION_ENABLED=true`. Enabling a library does not itself enable model spending.

## The decision kernel

The decision kernel is the system's "head tutor". It reads the learner's current state and produces one committed plan, the `DecisionFrame`, before any model is allowed to run. The frame records what to do next, at what difficulty, why, and how many model calls the next step may use. It is read-only with respect to learner state.

```mermaid
flowchart TD
    A["Learner state<br/>mastery and diagnosis"] --> B["Adaptive engine<br/>target concept and difficulty"]
    B --> C["Causal gap projection<br/>read-only"]
    C --> D{"Learner asked for<br/>help or practice?"}
    D -- "yes" --> E["Action follows the request"]
    D -- "no" --> F["Action from evidence<br/>teach, diagnose, practice, reassess,<br/>contrast, prerequisite rewind"]
    E --> G["Minimum-assistance policy<br/>proof-of-learning state"]
    F --> G
    G --> H["Retrieval probe<br/>authorized sources only"]
    H --> I["Teaching program choice"]
    I --> J{"Verified question<br/>available?"}
    J -- "yes" --> K["Tier T0<br/>0 model calls"]
    J -- "no, assessment move" --> L["Tier T2 generation<br/>up to 2 calls"]
    I --> M{"Explanation move"}
    M -- "sources sufficient" --> N["Tier T2 explanation<br/>bounded semantic work"]
    M -- "sources sparse or<br/>cross-source request" --> O["Tier T3 source candidate<br/>reserve delivery budget"]
    K --> P(["DecisionFrame"])
    L --> P
    N --> P
    O --> P
    P --> Q{"Teaching session?"}
    Q -- "yes" --> R["Scope context to this chat"]
    Q -- "no" --> S["Run declared work<br/>with separate source research if needed"]
```

On the first turn of a study session, when there is little evidence, the kernel teaches before it tests.

### Semantic tiers

| Tier | Used for | Model calls |
| --- | --- | --- |
| T0 | Structured checks using an existing verified question, routing, state, and all scoring arithmetic | 0 |
| T1 | Reserved for cheap local classifiers; the current kernel does not route to it | 0 |
| T2 | A source-grounded explanation, or generating and validating a new question | Draft plus review for enabled specialists; up to 2 for a new question |
| T3 | Context inspection or a separate source-research workflow | Shared root ceiling; reserve downstream drafting/review first |

### Budgets

- Each learner-turn request opens a root budget of **3 calls**, shared by grading the answer and preparing the next move.
- The decision frame's own ceiling is applied as a child budget, so it can only narrow the root budget, never extend it.
- Ambiguous free-text grading draws at most **1 call** from the turn budget.
- The image-transcription endpoint has its own **1-call** budget.
- Each provider invocation sends one HTTP request without hidden retries. Resumed turns reuse the durable root and its remaining reservations. Request, account and global caps constrain reserved token/cost estimates; failed or unknown requests retain reservations.
- A reviewed explanation needs a draft and a review slot. A model-directed read round needs an additional slot. Optional research cannot consume slots reserved for downstream delivery.

---

## Assessment and evidence

The examiner accepts answers in many forms and checks them in order of reliability. Exact checks come first, then explicit rubrics, and the AI judge last. It returns a score only when the answer and a validated answer key can establish correctness. Otherwise it returns "needs review" with a reason, and the learner's recorded progress does not change.

```mermaid
flowchart TD
    S["Submission"] --> E{"Any answer<br/>evidence?"}
    E -- "no" --> X1["Insufficient input"]
    E -- "yes" --> R{"Required parts<br/>all present?"}
    R -- "no" --> X1
    R -- "yes" --> V{"Diagram, flowchart,<br/>or labelled image?"}
    V -- "yes" --> X2["Needs review<br/>topology not verifiable"]
    V -- "no" --> O{"Extraction confidence<br/>below 0.65?"}
    O -- "yes" --> X2
    O -- "no" --> T{"Answer type"}
    T -- "choice, true/false,<br/>numeric" --> D["Exact comparison<br/>numeric tolerance"]
    T -- "code" --> C["Hidden tests in a sandbox"]
    T -- "text" --> K{"Exact or listed<br/>answer match?"}
    K -- "yes" --> OK["Graded"]
    K -- "no" --> N{"Keyword rubric allowed<br/>and no negation cue?"}
    N -- "yes" --> OK
    N -- "no" --> J["AI judge, 1 call"]
    J -- "confidence 0.75 or more" --> OK
    J -- "lower, or unavailable" --> X2
    D --> OK
    C -- "tests ran" --> OK
    C -- "execution unavailable" --> X2
```

| Answer form | How it is graded | When it abstains |
| --- | --- | --- |
| Multiple choice | Selected option index compared with the key | Key or selection missing |
| True / false | Exact boolean comparison | Response is not exactly true or false |
| Numeric | Comparison with relative and absolute tolerance | Key is not a finite number |
| Code | Hidden test cases run in an external sandbox, or in a restricted local process if explicitly enabled | Execution is not configured |
| Short or long text | Exact match, accepted-answer list, opt-in keyword rubric, then at most one AI judgement | Negation or contradiction cues under a keyword rubric; low AI confidence; no model configured |
| Handwriting photo | Text is extracted by OCR, then reviewed and confirmed by the learner before submission | Extraction confidence below 0.65; tasks that need handwriting form rather than content |
| Drawing or diagram | Words in the drawing can be transcribed | Always, for the diagram's structure: arrows and relations are not verified |
| Speech | Transcribed (in the browser, or by the backend during voice calls) and graded as text | Tasks that depend on pronunciation |
| Mixed | Each required part is graded against its own rubric | Any required part is missing or cannot be verified |

Asking for an explanation, an example, or a slower pace is not an assessment attempt and produces no evidence event.

---

## The learner model

The learner model is OVAEL's record of what a learner has shown they can do. It keeps several separate views, because one score cannot distinguish "answered correctly with three hints" from "answered correctly alone, a week later, in a new context". Only the `MemoryCurator` writes to it, and only graded answers move it. Every threshold below is a product starting point set in code, not a validated psychometric standard.

### Mastery

Concept mastery is tracked with Bayesian Knowledge Tracing (`learning.py`). The default parameters are a prior of 0.20, slip 0.10, guess 0.20, and learn rate 0.15, and each concept can override them. Hints, retries and evaluator confidence affect evidence weight. Repeating an identified item remains recorded practice but does not add fresh proficiency evidence. Live updates and replay share the same identity rules. Response time and self-reported confidence never change mastery.

```mermaid
flowchart TD
    A["After a graded answer"] --> B{"Confidence below 0.25?"}
    B -- "yes" --> U["unknown"]
    B -- "no" --> C{"Was an active blocker and<br/>mastery 0.75 or more?"}
    C -- "yes" --> RC["recovered"]
    C -- "no" --> D{"Confidence 0.60 or more and<br/>mastery 0.85 or more?"}
    D -- "yes" --> VF["verified"]
    D -- "no" --> E{"Confidence 0.60 or more and<br/>mastery 0.35 or less?"}
    E -- "yes" --> AB["active_blocker"]
    E -- "no" --> F{"Mastery below 0.55?"}
    F -- "yes" --> NR["needs_review"]
    F -- "no" --> DV["developing"]
```

When a concept is read back, it is shown as `stale` if it was verified, recovered, or developing but has not been observed for longer than its review horizon. The horizon is 7 days plus up to 45 more, scaled by confidence. This is computed when the state is read; the stored record is not changed.

### Difficulty

The adaptive engine (`adaptive.py`) retains a finite-grid Bayesian posterior per learner and concept. Each independent observation updates that distribution under a three-parameter logistic response curve, preserving its shape across turns and restarts. Partial scores use a fractional-Bernoulli likelihood. Item discrimination and guessing are used consistently for prediction and target inversion, including true/false guessing rates.

The default success target is 65%, configurable between 0.50 and 0.85. Difficulty moves by a bounded amount per observation and stays near the middle during initial calibration. A target below an item's guessing floor is unreachable. These estimates guide practice; model parameters and educational uncertainty require calibration on held-out data.

### Proof of learning

`proof_learning.py` separates four kinds of evidence:

| Dimension | Question it answers |
| --- | --- |
| Acquisition | Can the learner do it, with or without help? |
| Independent | Can they do it without hints, on the first attempt, with little assistance? |
| Transfer | Can they apply it to a new kind of problem? |
| Retention | Can they still do it after a delay? |

It also reports the **assistance gap**: the difference between assisted and independent performance. Its first delayed check is scheduled 3 days after a successful independent answer. The interval doubles after each successful recall, up to 30 days, and resets to 3 days after a miss.

```mermaid
flowchart LR
    A["insufficient_evidence"] --> B["needs_independent_practice"]
    B --> C["independent_verified"]
    C --> D["transfer_verified"]
    D --> E["retained"]
```

**Minimum sufficient assistance.** When a learner asks for help, support escalates in steps: a small cue, then a conceptual hint, then a guided scaffold, then a worked partial example. Each step is taken only after repeated difficulty. When a retention or transfer check is due, the system protects the measurement with an unassisted question, unless the learner explicitly asks for an explanation.

### Gaps and their likely causes

The causal gap engine (`causal_gap.py`) considers concepts that already have evidence and assigns each struggling one a likely cause: prerequisite, misconception, retention, transfer, fragile mastery, or direct foundation. When evidence is thin or low quality, it **abstains**. Each case lists the evidence for and against it, includes a check that would disprove it, and labels its scores as heuristic (`heuristic_v1`) rather than calibrated probabilities. A learner can challenge any case. The case is then treated as uncertain until fresh independent evidence arrives.

### Teaching approach

The dynamic teaching policy (`pedagogy.py`) builds up to eight candidate teaching programs for the current move. Examples include example-first, comparison of rival ideas, a prerequisite bridge, a compact factual path for revision, and a narrative explanation. It ranks them by how similar approaches worked for this learner in similar situations, with older outcomes weighted less (90-day half-life). It deliberately stores no fixed "learning style" label.

### Goals and repair

Each session keeps a goal stack. When the kernel steps back to a prerequisite, a repair goal is pushed with its own budget of 6 attempts. The session returns to the parent goal once the repair succeeds or its budget runs out. Repairs nest at most 3 deep, and an exhausted repair is not re-entered in the same session.

---

## Knowledge and course materials

Learners and teachers can attach their own material to a course. OVAEL extracts the text, decides which subject it belongs to, indexes it for search, and compiles it into typed learning objects such as definitions, examples, procedures, and assessment items. Teaching then draws on that material, with clear rules about which sources are authoritative.

```mermaid
flowchart LR
    U["Upload<br/>up to 100 MiB"] --> S["File signature check"]
    S --> X{"Extraction"}
    X --> X1["PDF, DOCX, PPTX,<br/>EPUB, TXT, MD"]
    X --> X2["Images<br/>OCR"]
    X --> X3["Audio and video<br/>speech-to-text, frame OCR"]
    X1 --> R["Subject routing<br/>catalog match first,<br/>model only if ambiguous"]
    X2 --> R
    X3 --> R
    R --> P["Pages and chunks<br/>full-text index"]
    P --> I["Learning IR<br/>typed learning objects"]
    P --> Q["Retrieval<br/>scoped to owner and course"]
    I --> Q
```

- **Extraction.** Native extraction covers PDF, DOCX, PPTX, EPUB, TXT, and Markdown. Images go through OCR: Tesseract locally, or a configured vision model. Audio and video are transcribed in segments, and video frames are sampled for on-screen text. Archives are checked for unsafe paths and expansion limits.
- **Subject routing.** Material is matched to an existing subject by name, concept, and description overlap. A model is consulted only when that match is weak or ambiguous. Unmatched material gets its own private subject and course.
- **Retrieval.** PostgreSQL full-text search in production and SQLite FTS5 locally, with a lexical fallback. Results are scoped to globally verified material, the requester's own material, and accessible course material.
- **Source research.** Non-chat workflows can propose bounded subqueries, retrieve branch evidence and report coverage while reserving downstream work. Teaching sessions use scoped source retrieval plus their current-chat context loop.

### Text-first personal courses

A learner can paste material, preview its chapter structure and goal, and create a private course without a teacher account. Planning uses source headings (or bounded text sections), costs no model calls, and can be replaced with reviewed chapter titles/text before creation. It does not infer a complete curriculum or certify copied AI text as correct. See the [text course API guide](docs/implementation/TEXT_COURSES.md).

```mermaid
flowchart LR
    Paste[Paste text and learning goal] --> Preview[Review source-derived chapters]
    Preview --> Course[Private course and durable plan]
    Course --> Ingest[Queued source ingestion]
    Ingest --> Session[Resumable lesson session]
    Session --> Chapter[Current chapter source page]
    Chapter --> Harness[Bounded teaching harness]
    Harness --> Learner[Text explanation and practice]
    Learner --> Control[Explicit next chapter control]
    Control --> Session
```

The complete syllabus stays in storage. Model context carries the current step, bounded source excerpts and session memory. Opening another chapter changes its concept and pinned source page; navigation never grants mastery. Courses currently accept up to 64 chapters and 200,000 characters. Speech and frontend controls are separate capabilities.

### Source authority in a course

Each course has a source policy, its "constitution". Class courses default to teacher material being the authority, with outside knowledge excluded unless the teacher allows it.

| Role | Purpose | Retrieval weight |
| --- | --- | --- |
| `canonical` | The authoritative source for facts and terminology | 1.00 |
| `required` | Required material, such as exams and rubrics | 0.95 |
| `preferred_explanation` | A learner's own linked notes, used for explanation, private to that learner | 0.82 |
| `supplementary` | Additional explanation that may not override canonical claims | 0.68 |
| `reference` | Background reference | 0.60 |

### Course concept graphs

A course owner can ask OVAEL to propose a concept graph from uploaded material. A model may draft the concepts and prerequisite links; without one, a placeholder graph is produced for review. Nothing affects learners until the owner edits and **approves** it. On approval the graph is checked to be acyclic, installed in the course's own private subject namespace, and linked back to the source chunks it came from.

---

## Privacy and security

### Authentication

- **Passwords.** Hashed with Argon2id (time cost 3, 64 MiB memory, parallelism 4). Passwords must be 10 to 256 characters, with no composition rules. Registration issues a 192-bit recovery key, stored only as a hash.
- **Sessions.** Signed access tokens whose IDs are stored server-side, so sign-out and revocation take effect immediately. Opaque refresh tokens rotate on every use.
- **Browsers.** Use HttpOnly session cookies plus a double-submit CSRF token for any request that changes data. Command-line and API clients may use bearer tokens instead.
- **Rate limits.** Sign-in: 8 attempts per 15 minutes. Account recovery: 6 attempts per 30 minutes.
- **Teacher accounts.** Require an administrator-issued invite code unless self-registration is explicitly enabled.
- **Other protections.** Trusted-host checking, optional CORS allow-listing, and security headers on every response. The legacy non-`/v1` API is disabled by default (`ADAPTIVE_ENABLE_LEGACY_API`); when enabled it always requires an API key, regardless of where the request comes from or whether debug mode is on, and it refuses identifiers that belong to `/v1` accounts.

### Memory modes

| Mode | Behaviour |
| --- | --- |
| `local_first` (default) | Each teaching session uses a temporary learner identity. Answer logs are redacted; evidence events omit response text. Current session metadata, such as its goal and source selections, remains server-side. The client supplies conversation context for continued recall. |
| `server` with consent | Saved learning evidence and completed chat turns support durable recall. Session RLM reads only the active conversation; learner-state history and private Markdown notes have separate scopes. |

```mermaid
stateDiagram-v2
    [*] --> Active: Start session<br/>temporary learner identity created
    Active --> Active: Turn<br/>derived evidence only, state summary returned
    Active --> Completed: Learner completes session
    Active --> Expired: Idle for 24 hours<br/>startup and background cleanup
    Completed --> [*]: Temporary state deleted<br/>pointer and summary kept
    Expired --> [*]: Temporary state deleted
```

### Persistence and recovery

- Evidence, calibration, proof and policy updates commit together with a pending turn. Next-move delivery and the session pointer commit together afterwards; failed delivery resumes without grading again. A key reused with a different answer is rejected. Browser reloads recover committed pending turns through the authenticated `/v1/learning/sessions/{id}/resume` endpoint; raw answers are not needed for recovery.
- Provider invocations send one HTTP request per reserved slot, without hidden retries. Budgets remain per request, including resumed requests; they are not a distributed spend cap.
- Personalization changes are checked at write boundaries. Paused answers still receive feedback, while learning/proof/policy/calibration updates stop and stored request payloads are redacted.
- Private runtime subjects have explicit owners. Closed-source courses cannot fall back to the shared question bank; unavailable permitted content is labelled.
- Temporary local-first shadows expire after 24 hours of inactivity. Startup and a 60-second background sweep handle absent owners; completion cleans immediately.

Database schema v12 upgrades run in one SQLite transaction. Existing older teaching databases receive a `*.pre-v12-<id>.bak` snapshot using SQLite's backup API before upgrade; keep these backups private. PostgreSQL upgrades run under its migration advisory lock and transaction. To roll back, stop all application workers, preserve the current database and private files, restore a compatible snapshot, and run the prior backend. Restore tests cover the v7 upgrade snapshot and failed-upgrade rollback; production disaster recovery remains untested.

### Learner controls

- Personalisation can be paused. While paused, historical learner memory is neither read nor written.
- Learning history can be deleted by subject, by date range, or entirely. Affected state is rebuilt from the evidence that remains.
- Account deletion removes the account's learning, course, document, connection, and audit records, then cleans up stored files.
- Security-relevant actions are written to an audit log.

---

## Integrations and classroom features

### AI applications through MCP

OVAEL exposes its tutoring loop to external AI applications through the Model Context Protocol. The official MCP Python SDK Streamable HTTP transport is mounted at `/mcp/`; `/mcp` redirects there. The separate `/mcp-legacy` endpoint is a limited compatibility RPC endpoint. A learner creates a connection token with chosen scopes, valid for 1 to 90 days (default 30). Tokens are stored as hashes and can be revoked. External applications can request teaching turns and submit suggestions, but every learner-state change still goes through OVAEL's own grading and record keeping.

Settings → Integrations also connects OVAEL to another Streamable HTTP MCP server. Add its exact hostname to `ADAPTIVE_MCP_ALLOWED_HOSTS` on the backend, enter the server URL and optional bearer credential, discover its tools, and explicitly run a tool declared read-only. Remote servers require HTTPS. This first client flow supports bearer credentials, text results, and optional import of those results as material; OAuth, browser redirects, stdio servers, and autonomous tool execution are not implemented. Credentials remain in the current component's memory and are sent only with explicit requests. The read-only annotation is a server declaration, not a guarantee of its behavior.

| Tool | Required scope | Purpose |
| --- | --- | --- |
| `get_learning_context` | `learning.context.read` | Read a short-lived context capsule (default lifetime 900 s) |
| `search_learning_material` | `learning.materials.search` | Search material the learner is authorised to see |
| `get_learning_map` | `learning.map.read` | Read a compact learning-map projection |
| `begin_teaching_session` | `learning.session.create` | Start an adaptive teaching session |
| `next_teaching_turn` | `learning.session.interact` | Submit a response and receive the next move |
| `submit_teaching_suggestion` | `learning.suggestions.submit` | Offer an advisory strategy for the next move |
| `handoff_to_ovael` | `learning.session.interact` | Create a 10-minute link to continue in the web app |
| `complete_external_session` | `learning.external_events.submit` | Finish a session and queue its evidence for the learner to accept or reject |

### Voice

The learner chat accepts recorded audio answers and lets the learner review the transcript before sending. Audio and video course material use the same Materials upload flow as documents and images. Speech-to-text requires a local whisper.cpp binary or a configured OpenAI-compatible endpoint; media processing requires FFmpeg on the backend's PATH. The backend also retains turn-based voice-call and synthesis APIs, but this interface does not offer live voice calling.

### Teachers and classes

Teachers can:
- create class courses and enrol learners,
- set the course source policy and source roles,
- approve concept graphs.

Learners choose whether to share a privacy-minimised progress snapshot. Teachers see only derived progress from learners who opted in: concept status, gap labels, and proof-of-learning indices, never conversations or raw answers. A teacher view suggests per-learner and small-group interventions from that shared evidence:
- verify without scaffolding,
- schedule a delayed retrieval check,
- practise transfer,
- diagnose or repair a gap.

These are decision support only; the teacher decides.

---

## The web workbench

The React application in `frontend/` is the learner's interface.

**Screens**
- Sign-in and registration.
- Chat: a conversation, course/topic selection, attachments, and assessed answers.
- Courses and Materials: course/topic creation and unified uploads, with retry for failed extraction.
- Progress: activity, practice suggestions, topic map, and skills.
- Settings: account controls, integrations, and service setup.

**Answer modes**
- Free text, multiple choice, true or false, numeric, and code.
- A photo of handwriting, which is transcribed and must be reviewed and confirmed before it is sent.
- A drawing pad, whose text is transcribed but whose structure is not graded.
- Recorded audio, transcribed through the backend and reviewed before submission.

**Contract and behaviour**
- `frontend/src/assessment.ts` turns each answer into the backend's typed submission and refuses incomplete submissions locally. For example, a numeric answer must be a finite number, and a task's required answer parts must all be present.
- `frontend/src/api.ts` sends the CSRF token and an idempotency key with every change. A request retried after a lost response reuses the same key.
- Only the teaching-session ID is kept in browser session storage. Tokens and answers are not stored.
- Decision frames remain available through backend contracts; the learner chat does not expose execution traces, agents, budgets, or internal IDs.

---

## Getting started

### Prerequisites

- Python 3.11 or newer
- Node.js with npm (continuous integration uses Node 22)
- Optional: Tesseract for local OCR, and `ffmpeg`/`ffprobe` for audio and video material

### Backend

```bash
cd backend
python -m venv .venv
# macOS/Linux:        source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -c constraints-tested.txt -e '.[test]'
uvicorn adaptive_backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal with the same environment and database configuration, run:

```bash
cd backend
python -m adaptive_backend.worker
```

Local OCR additionally needs Tesseract installed on the system and `python -m pip install -e '.[ocr]'`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The development server forwards `/v1` and `/health` to the backend on port 8000, so cookies and CSRF protection work as they would in production.

**First steps:** register, create a course and a topic, optionally upload material, then start a study or practice session.

**Without a model configured:**
- verified questions, deterministic grading, and all learner-state logic still work;
- explanations fall back to labelled source excerpts, or the system states that instruction is unavailable.

### Optional demo

`backend/scripts/run_backend_demo.py` generates a synthetic demo database locally and starts the backend on the loopback interface with a known synthetic account. It is separate from normal registration and is meant for testing only.

---

## Configuration

Configuration is read from environment variables in `backend/src/adaptive_backend/config.py`. The most commonly used variables are listed below. [`backend/README.md`](backend/README.md) lists every variable with its default.

| Area | Variable | Default | Purpose |
| --- | --- | --- | --- |
| Storage | `ADAPTIVE_DB_PATH` | `./data/adaptive_learning.db` | SQLite database file |
| Storage | `OVAEL_STORAGE_DIR` | `./data/uploads` | Uploaded material |
| Privacy | `OVAEL_MEMORY_MODE` | `local_first` | `local_first` or `server` |
| Security | `OVAEL_AUTH_REQUIRED` | `false` | When `true`, requires `OVAEL_AUTH_SECRET` of 32+ characters |
| Security | `OVAEL_AUTH_SECRET` | random per process | Token signing secret |
| Security | `OVAEL_COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| Security | `OVAEL_TRUSTED_HOSTS`, `OVAEL_ALLOWED_ORIGINS` | `localhost,127.0.0.1,::1,testserver`; none | Host checking and CORS allow-list |
| Models | `OVAEL_GEMINI_API_KEY` (or `GEMINI_API_KEY`), `OVAEL_GEMINI_MODEL`, `OVAEL_GEMINI_FALLBACK_MODEL`, `OVAEL_GEMINI_BASE_URL` | unset, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, Gemini OpenAI-compatible URL | Google Gemini. Preferred over MiMo when a key is set. The fallback model is tried once, as its own budgeted call, when the main model is overloaded, rate-limited or unknown. |
| Models | `OVAEL_MIMO_BASE_URL`, `OVAEL_MIMO_MODEL`, `OVAEL_MIMO_API_KEY` | provider URL, `mimo-v2.5`, unset | Default OpenAI-compatible provider. Inactive until a key is set. |
| Models | `ADAPTIVE_TUTOR_URL`, `ADAPTIVE_TUTOR_MODEL` | unset | Alternative OpenAI-compatible endpoint |
| Models | `ADAPTIVE_LOCAL_MODEL_URL` | unset | Local model, preferred when configured |
| Models | `ADAPTIVE_SUPERVISOR_URL`, `ADAPTIVE_SUPERVISOR_MODEL` | unset | Separate model for validation and planning |
| Code | `ADAPTIVE_EXTERNAL_SANDBOX_URL` | unset | External sandbox for running code answers |
| Code | `ADAPTIVE_ALLOW_LOCAL_CODE_EXECUTION` | `false` | Development-only restricted local execution |
| Adaptivity | `ADAPTIVE_TARGET_SUCCESS` | `0.65` | Target probability of a correct answer |
| Adaptivity | `ADAPTIVE_MAX_DIFFICULTY_STEP` | `0.08` | Largest difficulty change per update |
| Session context | `OVAEL_RLM_ENABLED` | `true` | Enable extended current-chat search and range reads |
| Source research | `OVAEL_RLM_MAX_DEPTH` | `1` | Compatibility setting for non-chat source expansion |
| Harness library | `OVAEL_HARNESS_LIBRARY_DIR` | unset | Reviewed subject instruction manifests and Markdown index |
| Harness recipe | `OVAEL_HARNESS_RECIPE_PATH` | unset | Reviewed fallback context/tool recipe |
| Classes | `OVAEL_TEACHER_INVITE_CODE` | unset | Invite code required for teacher accounts |

---

## API overview

The `/v1` API is the application interface. FastAPI serves interactive documentation at `/docs` only in debug mode or when a legacy API key is configured; with a key configured the documentation requires that key.

| Area | Endpoints |
| --- | --- |
| Health and system | `GET /v1/health`, `GET /v1/system/decision`, `GET /v1/judge/latest` |
| Authentication | `POST /v1/auth/register`, `login`, `refresh`, `logout`, `logout-all`, `change-password`, `recover`, `recovery-key`; `GET /v1/auth/me`, `GET`/`DELETE /v1/auth/sessions`, `DELETE /v1/auth/account`; `GET /v1/profile` |
| Courses and topics | `GET`/`POST /v1/courses`, `GET`/`PATCH`/`DELETE /v1/courses/{id}`, `GET`/`POST /v1/courses/{id}/concepts`, `GET /v1/subjects` |
| Text-first courses | `POST /v1/study-courses/preview`, `POST /v1/study-courses` (requires `Idempotency-Key`), `GET /v1/study-courses/{id}`, `POST /v1/study-courses/{id}/start` |
| Course sources | `GET`/`PATCH /v1/courses/{id}/source-constitution`, `GET /v1/courses/{id}/sources`, `PATCH /v1/courses/{id}/sources/{document_id}`, `POST`/`DELETE /v1/courses/{id}/personal-sources`, `GET /v1/courses/{id}/learning-ir`, `POST /v1/courses/{id}/package` |
| Course graphs | `POST`/`GET /v1/courses/{id}/graph/proposals`, `PUT .../{revision_id}`, `POST .../{revision_id}/approve`, `GET /v1/courses/{id}/graph`, `GET /v1/courses/{id}/runtime-spec` |
| Documents and jobs | `POST /v1/documents/upload`, `GET /v1/documents`, `GET`/`DELETE /v1/documents/{id}`, `GET /v1/documents/{id}/pages/{page_no}`, `POST /v1/documents/{id}/route`, `GET /v1/jobs`, `GET /v1/jobs/{id}`, `POST /v1/jobs/{id}/cancel` |
| Learning sessions | `GET`/`POST /v1/learning/sessions`, `GET /v1/learning/sessions/{id}`, `POST /v1/learning/sessions/{id}/turns` (requires `Idempotency-Key`), `POST /v1/learning/sessions/{id}/complete`, `POST /v1/learning/extract-image` |
| Session context and lessons | `GET .../{id}/memory`, `PUT .../{id}/lesson`, `POST .../{id}/lesson/control`, `POST .../{id}/notes/{note_id}/attach` |
| Teaching runs | `GET`/`DELETE .../{id}/runs/{key}`, `GET .../{id}/runs/{key}/events` for bounded status events |
| Evidence and gaps | `GET /v1/proof-learning`, `GET /v1/proof-learning/retention-due`, `GET /v1/learner-twin`, `POST /v1/gaps/causal/analyze`, `GET /v1/gaps/causal`, `GET /v1/gaps/causal/{case_id}`, `POST .../challenge`, `GET .../plot.png` |
| Memory and privacy | `GET /v1/memory/settings`, `POST /v1/memory/personalization`, `DELETE /v1/memory`, `GET /v1/memory/map` |
| Retrieval | `POST /v1/retrieval/search` |
| Classes | `POST`/`DELETE /v1/courses/{id}/enroll`, `GET /v1/courses/{id}/learners`, `POST /v1/courses/{id}/progress-snapshot`, `GET /v1/teacher/courses/{id}/gaps`, `GET /v1/teacher/courses/{id}/interventions` |
| MCP connections | `GET`/`POST /v1/connections/mcp`, `DELETE /v1/connections/mcp/{id}`, `POST /v1/connections/servers/query`, `POST /v1/mcp/context-relay`, `GET /v1/mcp/external-inbox`, `POST /v1/mcp/external-inbox/{id}`, `POST /v1/mcp/handoff/{token}`, and the `/mcp/` transport |
| Voice | `POST /v1/voice/calls`, `PATCH /v1/voice/calls/{id}/speed`, `POST /v1/voice/calls/{id}/turn`, `POST /v1/voice/calls/{id}/end` |

A legacy compatibility API (for example `/sessions`, `/events`, `/tutor`, `/subjects/packs`, `/ocr`) remains in `app.py`. It is off unless `ADAPTIVE_ENABLE_LEGACY_API=true`, requires `ADAPTIVE_API_KEY` or `ADAPTIVE_ADMIN_API_KEY`, and curriculum mutation requires the admin key. Its tutoring route enters the same decision kernel.

---

## Testing and continuous integration

```bash
# Backend
cd backend
pytest -q
python -m compileall -q src scripts

# Frontend
cd frontend
npm install
npm run test:contracts   # submission-contract tests on the transpiled TypeScript
npm run build            # TypeScript type check and Vite production build
```

The backend suite covers:
- authentication, course isolation, and uploads;
- the decision kernel and budget invariants;
- adversarial grading and abstention cases;
- proof of learning, causal gaps, and MCP behaviour.

The workflow in `.github/workflows/checks.yml` runs on every push and pull request:
- **backend jobs:** use locked dependencies and Python 3.12, lint the sources, run SQLite/PostgreSQL contracts, and compile the backend;
- **frontend job:** runs `npm ci`, the contract tests, and the production build on Node 22.

---

## Project layout

```text
ovael-x/
├── README.md
├── RELEASE_AUDIT.md               Verified release checks and known blockers
├── .github/workflows/checks.yml   Continuous integration
├── backend/
│   ├── pyproject.toml             Package metadata and optional extras (ocr, local-model, test)
│   ├── constraints-tested.txt     Tested FastAPI/Starlette/MCP versions
│   ├── ARCHITECTURE_DECISION_AI.md
│   ├── scripts/                   Demo launcher and synthetic demo generator
│   ├── src/adaptive_backend/
│   │   ├── app.py, api_v1.py      Service wiring and REST API
│   │   ├── teaching.py            Sessions and turns
│   │   ├── decision.py            DecisionKernel
│   │   ├── semantic.py            SemanticCoprocessor
│   │   ├── inference.py           SemanticBudget
│   │   ├── assessment_evidence.py Grading and abstention
│   │   ├── state_control.py       MemoryCurator
│   │   ├── learning.py            Mastery and diagnosis
│   │   ├── adaptive.py            Ability and difficulty
│   │   ├── evidence_math.py       Shared independence and response curves
│   │   ├── irt_posterior.py       Durable posterior distribution
│   │   ├── rlm.py                 Current-chat memory and answer adaptation
│   │   ├── harness/               Agents, tools, budgets and subject profiles
│   │   ├── proof_learning.py      Evidence dimensions
│   │   ├── causal_gap.py          Gap causes
│   │   ├── pedagogy.py            Teaching approach
│   │   ├── documents.py           Material ingestion and course graphs
│   │   ├── retrieval.py           Factual source search
│   │   ├── source_research.py     Separate bounded source expansion
│   │   ├── memory.py, database.py Persistence and privacy
│   │   ├── mcp_server.py          MCP tools and tokens
│   │   └── subjects/              Built-in subjects and code evidence
│   └── tests/                     Backend test suite
└── frontend/
    ├── src/App.tsx                Learner workbench
    ├── src/assessment.ts          Typed submission contract
    ├── src/api.ts                 CSRF- and idempotency-aware client
    └── tests/                     Contract tests
```

The built-in subjects are seeded at start-up, unless disabled with `ADAPTIVE_SEED_DEMO_DOMAINS=false`:
- **With question items and diagnostic models:** Data Structures & Algorithms, and Biology.
- **Concept structure only, with assessment generated dynamically:** Programming, Game Development, Medical Sciences, Mathematics, Physics, Chemistry, and Computer Systems & Cybersecurity.

---

## Capabilities and limits

| Capability | Status |
| --- | --- |
| Backend API, authentication, courses, sessions | Authenticated ownership, course scope, idempotency and revocation boundaries |
| Decision kernel, mastery and proof-of-learning state | Deterministic control and separately calibrated educational estimates |
| Multiple choice, true/false, numeric grading | Deterministic when a valid answer key exists |
| Code grading | Requires a test specification and a configured sandbox |
| Free-text grading | Exact answers and explicit rubrics are deterministic; ambiguous answers need a configured model; otherwise the system abstains |
| Mixed submissions | Each required part is graded separately when per-part rubrics exist |
| Handwritten photos | Text extraction only, reviewed by the learner; handwriting form is not assessed |
| Diagrams, charts, flowcharts | No validated structure grader; the system abstains |
| Spoken answers | Recorded audio with reviewed backend transcription; pronunciation is not assessed |
| Lessons for new courses | Depend on uploaded material or a configured model; no generic lesson is invented |
| Deployment | PostgreSQL, durable workers, shared spend reservations and private file storage; deployment acceptance also depends on configured providers, restore/load checks and institutional requirements |

**OVAEL-X is not intended for grading high-stakes examinations.**
- The negation check used with keyword rubrics is deliberately conservative and is not a complete contradiction detector.
- A model's grade is not independently validated just because the model reports high confidence.
- Teachers or reviewers must be able to override or independently verify any important assessment.
- In `server` mode, and with third-party OCR, speech, or model providers, learner content may be handled differently. Review the configuration before working with sensitive material.

---

## Further reading

- [Recursive Language Models](https://arxiv.org/abs/2512.24601): context inspection and bounded recursive inference
- [Harness²: Recursive Agent Harnessing for an Open World](https://arxiv.org/abs/2610.14224): propose–probe–compose and domain experience libraries

- [`backend/ARCHITECTURE_DECISION_AI.md`](backend/ARCHITECTURE_DECISION_AI.md): the decision-first architecture and its escalation rules
- [`docs/implementation/OPERATIONS.md`](docs/implementation/OPERATIONS.md): service operation, data migration and restore
- [`docs/implementation/MCP_INTEGRATION.md`](docs/implementation/MCP_INTEGRATION.md): request-scoped integrations and provider configuration
- [`backend/README.md`](backend/README.md): backend installation and the complete configuration reference
