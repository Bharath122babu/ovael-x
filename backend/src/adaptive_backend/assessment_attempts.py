"""Server-owned attempt provenance; client counters can only add uncertainty."""
from datetime import datetime, timezone


def shown(state, move):
    if not move.get('generated_item_id'):
        return
    state['active_assessment'] = {'item_id': move['generated_item_id'], 'move': move,
        'shown_at': datetime.now(timezone.utc).isoformat(), 'hints': 0, 'submissions': 0}


def prepare(state, current, turn):
    attempt = dict(state.get('active_assessment') or {})
    if not attempt and current.get('generated_item_id'):
        shown(state, current)
        attempt = dict(state['active_assessment'])
    effective = current
    if attempt and turn.learner_intent == 'answer':
        effective = attempt['move']
        elapsed = max(0., (datetime.now(timezone.utc) - datetime.fromisoformat(attempt['shown_at'])).total_seconds())
        attempt['submissions'] += 1
        turn = turn.model_copy(update={'hint_count': max(attempt['hints'], turn.hint_count),
            'attempt_count': max(attempt['submissions'], turn.attempt_count), 'response_seconds': elapsed})
    elif attempt and turn.learner_intent not in {'practice', 'skip'}:
        attempt['hints'] += 1
    return turn, effective, attempt
