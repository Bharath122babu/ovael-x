"""Conservative projection of existing learner events for harness decisions.

Missing information is UNKNOWN, never silently equivalent to independent work.
This module does not replace the authoritative evidence/assessment services.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AttemptProvenance:
    independence: str  # independent | assisted | unknown
    hints: int | None
    attempts: int | None
    item_id: str | None
    evaluated: bool
    reasons: tuple[str, ...]


def provenance(meta: Any, *, correct: Any, score: Any) -> AttemptProvenance:
    m = meta if isinstance(meta, dict) else {}
    behavior = m.get('behavior') if isinstance(m.get('behavior'), dict) else {}
    reasons = []
    def metric(key: str, minimum: int) -> int | None:
        value = m[key] if key in m else behavior.get(key)
        if isinstance(value, bool) or value is None:
            return None
        try:
            parsed = int(value)
            if parsed < minimum or str(value).strip() != str(parsed):
                return None
            return parsed
        except (ValueError, TypeError):
            return None
    hints = metric('hint_count', 0)
    attempts = metric('attempt_count', 1)
    claim = m.get('independent', behavior.get('independent'))
    assisted = m.get('assisted', behavior.get('assisted'))
    if assisted is True or claim is False or (hints is not None and hints > 0) or (attempts is not None and attempts > 1):
        mode = 'assisted'
    elif claim is True and hints == 0 and attempts == 1:
        mode = 'independent'
    elif hints == 0 and attempts == 1 and assisted is False:
        mode = 'independent'
    elif hints == 0 and attempts == 1 and claim is None and assisted is None:
        # Both behavioral measurements are explicit. A known first attempt
        # without hints suffices for a low-stakes practice recommendation,
        # but is never certification of independent mastery.
        mode = 'independent'
        reasons.append('behavioral_independence_only')
    else:
        mode = 'unknown'
        reasons.append('missing_or_inconsistent_assistance_metadata')
    item = m.get('source_question_id') or m.get('generated_item_id') or m.get('question_id')
    item_id = str(item).strip()[:256] if item is not None and str(item).strip() else None
    return AttemptProvenance(mode, hints, attempts, item_id, correct is not None or score is not None, tuple(reasons))
