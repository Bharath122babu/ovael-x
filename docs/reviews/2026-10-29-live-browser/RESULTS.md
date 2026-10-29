# Fresh-account browser verification — 29 October 2026

This record is separate from the product guides. It describes one bounded local
browser exercise, not a production-readiness or educational-effectiveness claim.

## Environment and account

- Real Chromium browser against the built React frontend and local FastAPI server.
- New ordinary learner account registered through the UI, recovery key acknowledged.
- Separate database with no SDG users, episodes or built-in subject packs.
- The account had zero courses before creating its first course. It was not marked
  as a synthetic demo account. Its test notes were authored sample database material.
- Real Google-compatible text calls: primary `gemini-3.1-flash-lite`, fallback
  `gemini-3.5-flash-lite`. No response mocks, prerecorded lessons or seeded grades
  were used for the live teaching journey.
- Provider attempts were capped in the test runner. Credentials, browser state,
  raw model traces and screenshots remain in ignored, local runtime storage.

## Browser outcomes

| Action | Observed outcome |
|---|---|
| Register and open Courses | Empty workspace; no seeded courses |
| Paste notes, review chapters, create course | Private two-chapter text course created |
| Start first lesson | Real generated explanation, accepted by independent review, displayed with citations |
| Ask about uniqueness and nulls | Real generated explanation, accepted by review |
| Click Practice | Generated MCQ accepted by its validator; options displayed |
| Select LoanID and submit | Backend evidence recorded `graded`, correct=true, score=1.0 |
| Reload | Existing session and chapter preserved |
| Advance and teach chapter two | Real foreign-key explanation with chapter-two citations |
| Ask for football results | Unavailable because the current chapter lacks relevant evidence; zero model calls |

The graded answer was selected by the test operator in the browser. It is evidence
of the software path working, not of an actual student's learning gain.

## Failure investigation and correction

A controlled operator flag made the primary tutor request an unavailable model,
causing a real Google HTTP 404. The existing fallback entered the HTTP gateway
without another semantic/durable reservation. The budget ledger therefore blocked
it before a fallback HTTP request could run, and the UI showed a generic failure.
This was a real integration defect hidden by earlier direct gateway smoke tests.

Fallback attempts now reserve through the active child/root semantic budget,
keeping in-process accounting aligned with the durable ledger. Once a tutor model
works in a root, subsequent tutor requests in that root prefer it. This lets the
reviewer use the working fallback instead of retrying the unavailable primary.
The route cache is bounded, belongs to the gateway instance and is keyed by the
root, endpoint and configured model chain; it does not carry source or learner content.

The same browser fault case was repeated after the correction:

1. Primary request: real HTTP 404.
2. Fallback draft: real generated response.
3. Reviewer on that fallback: real accepted verdict.

The reviewed explanation was displayed. Both semantic and durable accounting showed
exactly three used calls and zero remaining. No fourth request was admitted.
The fault flag was removed after each case; the primary configuration was restored.

Host-controlled messages now distinguish missing chapter evidence, provider failure,
invalid proposals, inference-limit exhaustion and deadlines. The worker trace exposes
the bounded failure category, not raw exception objects or secrets. Unsupported
question behavior was verified again through the browser after the message change.

The chat renderer also removed the original AI-unavailable paragraph from labelled
source excerpts. It now preserves the host message rather than presenting the
excerpt as an ordinary generated answer. A rendered-component regression check
verifies that the unavailability label, excerpt distinction and source text remain
visible. Generated lesson behavior is unchanged.

The final built frontend was reopened in the browser after startup settled. The
reviewed foreign-key explanation was present in rendered history, the specific
source-evidence failure was visible, chapter 2 was retained, version v5.1 was
displayed and no page errors occurred. This final capture is separate from earlier
screenshots taken while response publication was still in progress.

## Documentation

Current product guides describe version 5.1.0, the fresh-account path, personal
courses, evidence boundaries, scoped memory, providers, MCP and deployment.
The product README is not an audit/fix chronology. The current architecture and
harness references replace obsolete v1 design descriptions. Dated historical
reports remain unchanged. Eight Mermaid diagrams across the current guides were
parsed and rendered; local links in the edited guides resolved.

## Checks and scope

69 selected backend checks passed; 12 PostgreSQL variants were excluded because
this local run used SQLite. The 49 frontend contract/server checks, lint and
production build passed. The narrower final backend rerun validates the final
teaching trace change separately (52 passed, 10 PostgreSQL variants excluded); its count is not additive. Changed Python passed
Ruff and compilation. Application package/lock/source versions agree on 5.1.0.

The fresh browser cases above do not establish reliability across subjects, long
sessions, all model quotas, OCR languages, accessibility, production load or actual
learning outcomes. NotebookLM/video generation and a multi-user external-account
integration were not part of this run. Nothing was committed, pushed or merged.
