"""Deterministic IRIS/Practice Controller proposals; never grants mastery.

Returns *advice* to DecisionKernel. Scoring and proof remain owned by the
existing assessment, proof-learning, and transactional memory services.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

from .database import Database
from .evidence_policy import provenance


@dataclass(frozen=True)
class PracticeAdvice:
    stage: str
    rationale: str
    objective: str
    verification: str
    evidence_count: int
    recent_weak_attempts: int
    independent_attempts: int
    can_recommend_diagnostic: bool
    terminal: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PracticeController:
    """Choose among explanation, diagnosis, guided work and independent checks.

    No opaque learning-style profiles; no model calls. Caps the diagnostic
    stage to two recent weak observations, avoiding perpetual quiz loops.
    """

    def __init__(self, db: Database):
        self.db = db

    def advise(
        self, *, user_id: str, subject_id: str, concept_id: str,
        learner_intent: str, diagnosis: dict[str, Any],
        causal_case: dict[str, Any] | None = None,
    ) -> PracticeAdvice:
        state = self.db.fetchone(
            "SELECT evidence_count,mastery_belief FROM concept_state WHERE user_id=? AND concept_id=?",
            (user_id, concept_id),
        )
        rows = self.db.fetchall(
            """SELECT event_id,correct,score,metadata_json,activity_type FROM learning_events
               WHERE user_id=? AND subject_id=? AND primary_concept_id=?
               ORDER BY timestamp DESC,event_id DESC LIMIT 8""",
            (user_id, subject_id, concept_id),
        )
        weak = 0
        independent = 0
        counted_weak_items: set[str] = set()
        counted_independent_items: set[str] = set()
        for row in rows:
            if row["correct"] is None and row["score"] is None:
                continue
            meta = self.db.loads(row["metadata_json"], {})
            if not isinstance(meta, dict):
                meta = {}
            signal = provenance(meta, correct=row["correct"], score=row["score"])
            # Unknown question identity cannot establish a DISTINCT independent
            # item; the event still counts as a weak observation when graded.
            item_id = signal.item_id or row["event_id"]
            if (row["correct"] == 0 or (row["score"] is not None and float(row["score"]) < 0.5)) and item_id not in counted_weak_items:
                counted_weak_items.add(item_id)
                weak += 1
            if signal.independence == "independent" and signal.item_id is not None and row["correct"] == 1 and item_id not in counted_independent_items:
                counted_independent_items.add(item_id)
                independent += 1
        count = max(len(rows), int(state["evidence_count"]) if state else 0)
        mastery = float(state["mastery_belief"]) if state else 0.0
        supported_gap = bool(causal_case and not causal_case.get("abstained"))
        # User intent always wins: an explicit request to learn is not a test.
        if learner_intent in {"ask_question", "need_explanation", "repeat", "slow_down", "example"}:
            return PracticeAdvice("guided_explanation", "Learner requested help", "Explain the requested idea",
                                  "Optional independent check later", count, weak, independent, False)
        if learner_intent == "skip":
            return PracticeAdvice("pause", "Learner chose to skip", "Preserve parent goal",
                                  "No evidence implied", count, weak, independent, False, True)
        if count == 0:
            return PracticeAdvice("baseline", "No supported evidence", "Teach or offer a short baseline probe",
                                  "Fresh independent question", count, weak, independent, False)
        if weak >= 2 and not supported_gap:
            return PracticeAdvice("discriminating_probe", "Multiple weak attempts; cause remains uncertain",
                                  "Test one competing misconception hypothesis",
                                  "Validated diagnostic question", count, weak, independent, True)
        if supported_gap and weak:
            return PracticeAdvice("guided_repair", "An evidence-backed gap needs repair",
                                  "Target the smallest supported blocker",
                                  "Fresh independent problem", count, weak, independent, False)
        if weak and not independent:
            return PracticeAdvice("worked_example", "Weak evidence, insufficient independent success",
                                  "Show a smaller example then fade hints",
                                  "Independent problem", count, weak, independent, False)
        if independent >= 2 and mastery >= 0.7:
            return PracticeAdvice("transfer", "Recent independent successes warrant a different context",
                                  "Test transfer and later retention",
                                  "Unseen or delayed problem", count, weak, independent, False)
        return PracticeAdvice("independent_drill", "Collect another independent observation",
                              "Use a different appropriately difficult problem",
                              "Independent validation", count, weak, independent, False)
