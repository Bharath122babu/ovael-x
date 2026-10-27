# Hackathon readiness before the event brief

25 October 2026. The event's rules, sponsor requirements, judging criteria, deadline and required demo format have not been supplied. This review assesses the engineering prototype; it does not claim event-specific eligibility or a verified live AI demonstration.

**Assessment:** the repository supports an engineering demonstration and has a coherent backend architecture. A dependable live AI demo still requires a configured provider, a rehearsed end-to-end flow and evidence of output quality. Production readiness is not established by unit/integration tests.

| Aspect | Evidence available | Remaining acceptance work |
|---|---|---|
| Architecture | Deterministic authority, bounded specialist/reviewer tasks, separate session RLM, learner inference and offline subject profiles | Map the event's judging story to one clear user journey rather than showcasing every component |
| BKT/IRT arithmetic | Numeric oracle, repeat independence, replay, guessing, target, exact posterior, persistence and rollback checks | Fit/validate parameters and uncertainty on held-out learner/item data; defaults are not measured educational probabilities |
| Session memory | Same-user cross-chat isolation, older-turn lookup, bounded reads, opt-out and hash/revocation tests | Live-model tests of reference resolution, correction retention and explanation adaptation |
| Harness improvement | Scoped issue-driven proposals, paired evaluation gates, exact-report promotion, subject lookup, pinning and rollback | Independent evaluation runner/data and measured quality gains; current controlled templates are not an unrestricted autonomous editor |
| Assessment | Existing deterministic/key-based grading plus explicit ambiguous-answer review paths | Verify generated question/key quality and semantic grading with a configured provider |
| Materials/OCR | Backend ingestion, scope, version, correction, continuation and extraction-quality regression coverage | Rehearse representative real textbook pages/scans, equations/tables and relevant languages; disclose extraction limits |
| MCP | Generic on-demand selection, approvals, leases, single-use execution and shutdown contracts | Configure/test the actual external server and authentication; NotebookLM/video creation cannot be demonstrated from generic contracts alone |
| Privacy/consent | Authentication, ownership, course grants, revocation, redaction and dependent-state erasure checks | Review actual hosting/provider retention terms and use synthetic or consented demo material |
| Frontend | Application code is unchanged; backend contracts remain additive and existing integration tests exercise them | Rehearse the visible workflow against this backend. New lesson/status/export/profile capabilities do not imply new frontend controls |
| Deployment | Python 3.12 Linux image starts, schema 11 initializes, durable worker/operations instructions exist | Real environment configuration, external health/TLS, monitoring and restore rehearsal |
| Performance/cost | Durable root/account/global reservations and bounded contexts/tasks | Measure actual provider latency/cost, load and failure recovery under the demo workload |
| Documentation | Architecture-oriented README with session, learner and subject-harness loops; 11 Mermaid diagrams rendered | Record a short reproducible demo script and event-required submission artifacts |
| Provenance | Supplied archive inventoried; upstream mechanisms reviewed; no archive agents/dependencies executed or source copied | Cite inspirations accurately and check the event's reuse/disclosure rules |

## A focused demo to rehearse

1. Register a synthetic learner and create a course with a known, readable source.
2. Ask a source-grounded question; show the citation and extraction status.
3. Ask for a simpler explanation or a worked example, then refer back to an older detail in the same chat.
4. Open a separate chat and show that private prior-chat details are not recalled.
5. Answer distinct graded questions; explain the separate mastery, ability and independent-learning estimates. Repeating the same item is recorded practice, not new proficiency evidence.
6. Show an offline subject-harness candidate, its independent evaluation report and reviewed adoption/rollback. Label synthetic test measurements as synthetic; do not present them as educational gains.
7. Demonstrate a real MCP action only after its server is configured and tested. Keep provider-specific course/video promises out of the demo until that flow is verified.

A no-provider demo can show deterministic grading, scoped retrieval and honest unavailable outcomes. A demonstration claiming live AI teaching, self-improved educational quality or external video generation needs those real flows to run successfully. No API call was fabricated during this implementation.

## Release evidence

See `BACKEND_TESTS.xml` and `FINAL_FOCUSED.xml` for executed checks. Provider responses in workflow regressions are deterministic doubles; PostgreSQL checks use isolated real schemas. The image startup smoke and README rendering validate packaging/documentation, not teaching effectiveness. GitHub CI status belongs to the pushed commit and must be checked separately.

The event brief is the next input for a precise readiness decision and a prioritized submission plan.
