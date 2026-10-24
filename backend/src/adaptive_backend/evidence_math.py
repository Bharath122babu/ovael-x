"""Shared evidence independence and validated item-response mathematics."""
from __future__ import annotations

import hashlib
import math
import unicodedata
from types import SimpleNamespace

from .schemas import ResponseBehavior


def quality_weight(event, strength):
    if not math.isfinite(strength) or strength <= 0:
        return 0.
    raw = event.metadata.get('behavior') or {}
    try:
        behavior = ResponseBehavior.model_validate(raw if isinstance(raw, dict) else {'invalid': True})
    except ValueError:
        return 0.
    weight = min(1., strength) / (1 + .35 * behavior.hint_count) / (1 + .15 * (behavior.attempt_count - 1))
    if behavior.evaluator_confidence is not None:
        weight *= behavior.evaluator_confidence
    return weight


def item_identity(db, user, metadata):
    if metadata.get('_server_item_identity_version') == 1 and isinstance(metadata.get('_server_item_identity'), str):
        return metadata['_server_item_identity']
    source = metadata.get('source_question_id') or metadata.get('question_id')
    if source:
        return 'question:' + str(source)
    generated = metadata.get('generated_item_id')
    if not generated:
        return None
    row = db.fetchone('SELECT item_json FROM generated_items WHERE generated_item_id=? AND owner_user_id=?', (generated, user))
    if row:
        item = db.loads(row['item_json'], {})
        if item.get('source_question_id'):
            return 'question:' + str(item['source_question_id'])
        # Reissuing the same prompt under a fresh UUID is not fresh evidence.
        stem = ' '.join(unicodedata.normalize('NFC', str(item.get('stem') or '')).split())
        if stem:
            return 'content:' + hashlib.sha256((str(item.get('answer_type')) + '\n' + stem).encode()).hexdigest()
    return 'generated:' + str(generated)


def prepare_identity(db, event):
    # Incoming optional metadata cannot choose the server's independence key.
    event.metadata.pop('_server_item_identity', None)
    event.metadata.pop('_server_item_identity_version', None)
    identity = item_identity(db, event.user_id, event.metadata)
    if identity:
        event.metadata['_server_item_identity'] = identity
        event.metadata['_server_item_identity_version'] = 1


def independence_weight(db, event, concept_id):
    identity = item_identity(db, event.user_id, event.metadata)
    if identity is None:
        # Trusted legacy observations without an item identity cannot be matched.
        return 1.
    stamp = event.timestamp.isoformat()
    rows = db.fetchall('''SELECT event_id,concept_ids_json,metadata_json,evidence_strength FROM learning_events
        WHERE user_id=? AND subject_id=? AND event_id<>? AND (correct IS NOT NULL OR score IS NOT NULL)
        AND (timestamp<? OR (timestamp=? AND event_id<?)) ORDER BY timestamp,event_id''',
        (event.user_id, event.subject_id, event.event_id, stamp, stamp, event.event_id))
    for row in rows:
        if concept_id not in db.loads(row['concept_ids_json'], []):
            continue
        metadata = db.loads(row['metadata_json'], {})
        prior = SimpleNamespace(metadata=metadata)
        if quality_weight(prior, row['evidence_strength']) > 0 and item_identity(db, event.user_id, metadata) == identity:
            return 0.
    return 1.


def finite(value, label):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(label + ' must be finite')
    return result


def parameters(discrimination=1., guessing=0.):
    a, c = finite(discrimination, 'IRT discrimination'), finite(guessing, 'IRT guessing')
    if not .01 <= a <= 10 or not 0 <= c < 1:
        raise ValueError('IRT requires .01 <= discrimination <= 10 and 0 <= guessing < 1')
    return a, c


def logistic(value):
    if value >= 0:
        z = math.exp(-value)
        return 1 / (1 + z)
    z = math.exp(value)
    return z / (1 + z)


def probability(theta, b, a=1., c=0.):
    a, c = parameters(a, c)
    return c + (1 - c) * logistic(1.702 * a * (finite(theta, 'IRT theta') - finite(b, 'IRT location')))


def target_location(theta, target, a=1., c=0.):
    a, c = parameters(a, c)
    if not c < target < 1:
        raise ValueError('Requested success probability must exceed the guessing floor and be below one')
    u = (target - c) / (1 - c)
    return finite(theta, 'IRT theta') - math.log(u / (1 - u)) / (1.702 * a)
