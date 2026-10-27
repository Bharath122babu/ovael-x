# AI Synergy 2026 / Case 01 — Round 1 handoff

**Selected case:** AI for All — The Last-Mile AI Gap.

**Primary stakeholder:** Student seeking to understand and use AI appropriately; secondary stakeholder faculty responsible for assessment and acceptable-use policy. Participation in progress sharing is optional and must be consent based.

## Narrow problem statement

AI-assisted work can look polished while students' independent understanding remains uncertain. Students need constructive targeted practice; faculty need transparent, limited evidence of what was independently demonstrated, without observing unrelated personal chats or equating AI use with ability.

## Alternative framings considered

1. **AI access and multilingual confidence:** Very relevant but requires tested distribution, low-bandwidth delivery, multilingual user research and stronger field evidence.
2. **Faculty AI policy consistency:** Actionable and lower-cost but alone does not provide direct independent learning evidence.
3. **Evidence-to-targeted-learning verification (selected):** Closest to existing implementation: recorded assistance conditions, tests, graph evidence, uncertain gaps, specific repair and re-check.

This is a design decision, not proof that access or policy are less important to affected students.

## Judge demo (do not imply real student outcomes)

- Open a learner's persistent subject workspace; show curriculum and evidence graph are distinct.
- In a prepared **synthetic** demo session, show a recorded incorrect answer and IRIS gap hypothesis marked provisional, not a verified psychological cause.
- Show one diagnostic-practice recommendation and dynamic CARL worker trace on semantic content generation.
- Show an independently evaluated follow-up via the existing assessment engine; neither teacher nor graph worker can write mastery directly.
- Export `Gaps.md`, set Hinglish teaching preference, and explain the limit: bilingual correctness parity is not yet empirically established.
- Show token counters: deterministic interactions use no model calls; a specialist draws from a shared ceiling.
- Turn off a model provider; show deterministic content path/fallback rather than pretending generated content succeeded.

## Suggested measurable outcomes (to be measured, not claimed)

- Independent correct performance on a held-out concept check versus a basic tutor-and-quiz baseline.
- Fraction of inaccurate high-confidence gap hypotheses and false-mastery decisions.
- Completion rates and error rates in English and Hindi/Hinglish; consent/opt-out parity.
- Total model calls, token spend, p50/p95 latency, retry/failure rate per learning workflow.

## Round 1 required package (still needs genuine material)

- [ ] Case investigation/problem-solution brief aligned to platform page limits.
- [ ] Presentation with evidence vs assumption labels.
- [ ] Genuine AI conversation links and consequential decision index; do not backfill fake logs.
- [ ] Basic SRS including actors, inputs/outputs, failure modes, acceptance tests.
- [x] Technical prototype code, deterministic demonstration and automated tests.
- [ ] Reused-assets declaration, independent research references and team contributions.
- [ ] Small human-reviewed multilingual task/assessment set, if claiming multilingual effectiveness.

## Evidence boundaries

This version is an engineering prototype; it has **not won** the hackathon and no judge score is known. Technical plausibility is not equivalent to a proven improvement in learning or accessibility.
