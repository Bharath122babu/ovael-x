# BKT, IRT and RLM audit

Follow-up: [25 October backend implementation and verification](../2026-10-25-harness2/IMPLEMENTATION_REPORT.md). The findings and probes below describe the earlier revision.

24 October 2026. Audited backend commit `09bb4d280713f88d9228d10f75b01dc5151eca97`. No application code changed. No `VKT` component was found; this review treats that name as BKT. RLM here is the hybrid source-research module, not a learner-ability estimator.

## Evidence and scope

`audit_math.py` reproduces the historical numeric findings using temporary SQLite, synthetic events and fake research providers. It writes `MATH_PROBES.json`. No account database, paid API, uploaded textbook or real learner record is used. To reproduce those earlier values, use a separate clean checkout at `09bb4d2` and copy this audit folder into its `docs/reviews/` directory before running the script there. It refuses a different or modified backend, so current repaired code cannot overwrite the historical probe accidentally. Current behavior is verified by `backend/tests/test_model_math_repairs.py`.

Existing adaptive, learner and decision-architecture tests: **17 passed**, recorded in `EXISTING_TESTS.xml`. Their passing does not disprove the uncovered cases; notably, the existing adaptive test explicitly expects repeated success on the same question to raise ability/difficulty. This audit is not a statistical validation on real learners, a PostgreSQL-specific audit or a live RLM quality benchmark.

## What is mathematically sound

For prior mastery `p`, slip `s`, guess `g`, and learning transition `T`, `learning.py:179–191` implements standard four-parameter BKT:

```
P(L | correct)   = p(1-s) / [p(1-s) + (1-p)g]
P(L | incorrect) = ps / [ps + (1-p)(1-g)]
P(L_next)        = posterior + (1-posterior)T
```

With `p=.2, s=.1, g=.2, T=.15`, a correct observation gives posterior `.5294118`, then mastery `.6`. The implementation reproduces this. Its weighted-observation interpolation and scaled learning transition are product heuristics, rather than a fitted weighted hidden Markov model.

`adaptive.py:321–360,440–479` uses a 3PL response curve with scaling constant `D=1.702`:

```
u = sigmoid(D*a*(theta-b))
P(correct | theta) = c + (1-c)u
I(theta) = (D*a)^2 * (1-P)/P * u^2
```

The Fisher-information expression is correct for that curve: the probe gives `.364725280431` versus `.364725280417` using an independent numerical derivative. Log-domain normalization in the grid update also avoids direct likelihood underflow.

Reference context: [original knowledge-tracing research](https://escholarship.org/uc/item/5bs755pr), [Penn State logistic IRT tutorial](https://quantdev.ssri.psu.edu/sites/qdev/files/IRT_tutorial_FA17_2.html), and the [RLM authors' paper](https://arxiv.org/html/2512.24601v1). The RLM paper describes recursive inspection of externally held context; our code is bounded query decomposition and retrieval expansion, without its programmatic REPL environment.

## Findings, in priority order

### 1. High: live BKT and replay disagree for stored question identities

`learning.py:292–302` chooses `generated_item_id OR question_id` as the current identity, but its SQL checks only `$.generated_item_id`. Replay at `learning.py:406–419` checks both keys. Nine correct synthetic events with the same `question_id` therefore give:

| Projection | Mastery | Confidence | Status |
|---|---:|---:|---|
| Live | .99999895 | .78977590 | verified |
| Rebuilt from identical events | .99999895 | .48236754 | developing |

This is a reproducible state-reconstruction defect. A rebuild after deletion/repair can change confidence and status without a change to retained evidence. Centralize item identity and chronological independence calculation, use it for both paths, and prove replay equality for stored, generated and source-derived item identities.

### 2. High: repeated exposure still inflates BKT mastery and IRT ability

Even for `generated_item_id`, where live/replay confidence agrees, repeat discount is applied only to BKT confidence mass, after the full mastery update (`learning.py:285–303`). Adaptive `_evidence_weight` (`adaptive.py:531–544`) does not account for prior item exposure. Nine repetitions yield BKT mastery `.99999895` and IRT theta `1.89665`, variance `.38133`, with difficulty routed to the hard band. The generated-item BKT confidence is lower, but the same response content still drives mastery and challenge strongly.

These are nine new event IDs, so event-id idempotency does not solve the problem. This is a dependence/modeling risk rather than a defect in Bayes' rule itself. Distinguish repeated practice and learning opportunities from fresh diagnostic evidence. Bind evidence to item/content/family identity, preserve assistance/attempt history, and require varied independent tasks before strong mastery claims. Simply multiplying every term by one guessed repeat factor is not a validated calibration strategy.

### 3. High: true/false guessing parameters are inconsistent end to end

`teaching.py:1305–1308` emits `c=.5` for boolean and two-option MCQ items. `_question_guessing`, `_event_guessing` and `_eap_update` clamp `c` to `.35` (`adaptive.py:337,460–465,510–515`). At `theta=b` and `a=1`, the emitted 3PL model implies `.75` success, while the effective code gives `.675`. Chance-level success can therefore be treated as stronger ability evidence than the configured item model supports.

Support valid format-specific guessing rates consistently (below 1), validate finite parameters, and distinguish an initial chance-rate assumption from a fitted lower asymptote. Shared response-curve helpers should serve selection, updating and display. Add boolean and two-/three-/four-option round-trip tests.

### 4. Medium: target difficulty solves a different model than the response curve

`adaptive.py:385–389` inverts a 1PL curve with `a=1,c=0`, while selection/update support variable `a,c`. With target success `.65`, theta `0`, and effective `c=.35`, it returns difficulty `.4393812`, whose 3PL success probability is `.7725`. The exact candidate selector does evaluate the 3PL curve, so this finding applies to the target used for routing/generation rather than every selected bank item.

For known item format/parameters, solve `u=(target-c)/(1-c)` then `b=theta-logit(u)/(D*a)`. Report unreachable targets when `target<=c`, rather than silently clipping. Where parameters are not calibrated, expose the target as a heuristic.

### 5. High modeling risk: Gaussian reprojection creates strong IRT order effects

Each event replaces the posterior grid with its mean/variance, then reconstructs a Gaussian for the next event (`adaptive.py:321–360`). For a hard correct item (difficulty `.9`) and easy incorrect item (difficulty `.1`), from mean `0`, variance `2.25`, with `a=1,c=0`:

| Same two observations | Final theta | Variance |
|---|---:|---:|
| Hard correct, then easy incorrect | +.51006886 | .89101250 |
| Easy incorrect, then hard correct | -.51006886 | .89101250 |

A static-ability exact Bayesian posterior is order invariant; the approx. **1.02014 theta difference** comes from projection, not different evidence. A deliberate learning-over-time model can legitimately depend on order, but that transition is not modeled here. Preserve a bounded posterior grid, or explicitly define and validate a dynamic-ability transition. Compare approximate versus exact grid posteriors on held-out and adversarial sequences.

### 6. Medium: grid truncation moves ability without meaningful new evidence

The grid is fixed to `[-4,4]` (`adaptive.py:39–41,364–366`). With mean `3.95`, variance `.25`, and likelihood weight `1e-6`, `_eap_update` returns mean `3.59742`, variance `.09922`. Almost all of that movement is prior truncation, not the observation. This is a boundary stress probe of the numeric updater, not a claim that ordinary new learners begin at that state.

Use a consistent bounded prior/posterior representation, measure boundary mass, and test near-zero evidence, saturation and recovery. Do not interpret truncated/reprojected variance as a calibrated uncertainty interval.

### 7. Medium defense-in-depth issue: zero evaluator confidence is still evidence

Both BKT and IRT floor evaluator confidence at `.1` (`learning.py:244`, `adaptive.py:540`). The low-level probe with explicit confidence `0` returns weight `.1`. Current teaching normally rejects uncertain semantic grading upstream, so this is not proof of a present user-visible grading bypass. It is a fragile downstream invariant for legacy/imported/internal evidence.

Explicit zero or invalid evaluator confidence should contribute no proficiency evidence. Centralize finite-value and score/confidence/assistance validation before all evidence writers. Preserve the distinction between confidence in grading and confidence in learned mastery.

### 8. High: RLM research expansion can be discarded before teaching

`rlm.py:188–263` preserves insertion order and takes the first 14 merged chunks, with original hits first and no relevance/diversity reranking. In the synthetic probe with eight base hits plus five distinct hits per each of three branches, retention is eight base + five branch1 + one branch2 + zero branch3. `teaching.py:724–726` and `harness/runtime.py:299–300` then pass/pin the first four hits, all original base hits in this example. The extra research can spend a call yet provide no new evidence to the initial draft. Explicit attached-document grants can permit a later read, but that is not guaranteed and consumes additional budget.

Select a bounded, query-relevant, source-diverse evidence set after expansion; retain coverage per subquestion and ensure that actual chosen chunks reach the draft/review manifests. Test a reconciliation answer whose decisive evidence appears only in a later branch. Hit count alone is not a coverage metric.

### 9. High when depth 2 is enabled: research can starve drafting/review

`rlm.py:210–261` spends remaining shared calls on branch refinement without reserving downstream work. At depth 2, the probe consumes all three live-turn slots, leaving zero for draft/review. `harness/actions.py:66` then correctly refuses to draft without two remaining slots. The default depth is 1, so the complete starvation requires the supported depth-2 configuration. At depth 1, a planner plus draft/review already uses all three slots, so an additional model-directed read round cannot fit.

Plan the whole root call schedule before research. Reserve draft and independent review first; optional refinement may use only surplus slots. Keep the overall cap and make the unavailable/partial-coverage outcome explicit. Test research plus tools plus review together, rather than testing each service's budget independently.

### 10. Medium: RLM availability and result validation remain inconsistent

The research guard checks only local/tutor availability (`rlm.py:150,334`), excluding a configured supervisor planning endpoint. The supervisor-only probe returns degraded plain RAG with zero planner calls. Use the shared planning route descriptor introduced for MCP.

Planner subqueries are also coerced rather than validated as a bounded list of strings (`rlm.py:181–182,246–247`); a string would be iterated character by character. `degraded` finally depends mostly on a nonempty evidence list, so unchanged base hits can still look like successful expansion. Validate planner output strictly and report actual branch coverage, expansion and failure reasons.

## Calibration and product meaning

BKT defaults, learning/slip/guess rates, evidence heuristics, mastery thresholds, IRT difficulty scale/discrimination and variance are not established as fitted, calibrated estimates by the inspected implementation. No BKT/IRT fitting pipeline, reliability diagram, Brier/log-loss validation or item-parameter uncertainty workflow was found in the backend source/scripts search. Generated items use assumed discrimination and format-based guessing. This limits claims that a displayed probability is a measured educational probability.

The absence of a forgetting transition is a standard four-parameter BKT assumption, not itself an implementation bug. The existing memory layer separately projects stale/review status. Keep historical mastery, current retrievability, item success probability, evaluator confidence and independent transfer evidence as distinct quantities.

## Backend repair sequence

1. Establish shared validated evidence/item identity and confidence semantics; fix live/replay equality before any state migration.
2. Unify the IRT response curve, format-specific guessing and target inversion. Add analytic/numeric oracle checks and finite-value rejection.
3. Replace repeated Gaussian reprojection with a validated bounded posterior representation, or explicitly document/fit a dynamic model. Version and replay changed state; preserve a rollback snapshot.
4. Make repeat/assistance/task-family handling consistent across BKT, IRT and proof-of-learning. Require independent varied evidence for strong status claims.
5. Fix research evidence selection and root-budget scheduling; propagate selected evidence and partial-coverage status through draft, review and delivery.
6. Run synthetic oracle tests first, then held-out learner/item calibration, repeat/retention/transfer checks, and end-to-end research quality evaluations before changing production thresholds.

No backend fixes, parameter changes, state rebuilds, commits or pushes were performed in this audit. DevRelay community research was attempted but its connector returned an account-connection error; no community claims were inferred from it.
