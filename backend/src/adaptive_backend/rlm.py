"""Restricted session RLM: chat context inspection and answer adaptation.

This host-controlled reader does not execute model-generated Python. The legacy
source-research class is re-exported only for older integrations; chat orchestration
uses the session functions here and treats source RAG as a separate capability.
"""
from __future__ import annotations

import re
import hashlib

from .access import ScopeDenied, consented, require_scope
from .source_research import HybridKnowledgeEngine  # Backward-compatible import.

PREFIX = '@session:'
EXCLUDED = {'notes.search', 'notes.read', 'learning.read_progress'}


def session(db, user, session_id, *, subject=None, course=None):
    row = db.fetchone('SELECT * FROM teaching_sessions WHERE teaching_session_id=? AND owner_user_id=?', (session_id, user))
    if not row or row['status'] != 'active':
        raise ScopeDenied('Chat memory is unavailable')
    if subject is not None and (row['subject_id'], row['course_id'] or '') != (subject, course or ''):
        raise ScopeDenied('Chat memory is outside this task scope')
    require_scope(db, user, row['subject_id'], row['course_id'])
    return row


def bound_session(runtime, task):
    grants = [value[len(PREFIX):] for value in runtime.db.loads(task['source_ids_json'], []) if value.startswith(PREFIX)]
    if not grants:
        return None
    if len(grants) != 1:
        raise ScopeDenied('Invalid chat memory grant')
    return session(runtime.db, task['user_id'], grants[0], subject=task['subject_id'], course=task['course_id'])


def available(db, user, row):
    state = db.loads(row['state_json'], {})
    return state.get('memory_mode') == 'server' and consented(db, user)


def exchange(db, row):
    learner = db.loads(row['learner_response_json'], {})
    move = db.loads(row['move_json'], {})
    parts = [str(learner.get('response') or '')]
    if learner.get('code'):
        parts.append('Learner code (untrusted):\n' + str(learner['code']))
    if learner.get('reasoning'):
        parts.append('Learner reasoning (untrusted):\n' + str(learner['reasoning']))
    return {'turn_id': row['turn_id'], 'created_at': row['created_at'],
        'learner': '\n\n'.join(part for part in parts if part),
        'assistant': str(move.get('content') or '')}


def search(db, user, row, query, limit=4):
    if not available(db, user, row):
        return []
    terms = list(dict.fromkeys(re.findall(r'[^\W_]+', query.casefold())))[:6]
    args = [row['teaching_session_id'], user]
    clauses = []
    def field(column, name):
        return f"({column}::jsonb->>'{name}')" if db.dialect == 'postgresql' else f"json_extract({column},'$.{name}')"
    fields = [field('learner_response_json', name) for name in ('response', 'code', 'reasoning')]
    fields.append(field('move_json', 'content'))
    for term in terms:
        clauses.append('(' + ' OR '.join(f"lower(COALESCE({item},'')) LIKE ?" for item in fields) + ')')
        args.extend(['%' + term + '%'] * len(fields))
    where = ' AND (' + ' OR '.join(clauses) + ')' if clauses else ''
    rows = db.fetchall("SELECT turn_id,created_at,learner_response_json,move_json FROM teaching_turns WHERE teaching_session_id=? AND owner_user_id=? AND status='completed'" + where + ' ORDER BY created_at DESC,turn_id DESC LIMIT ?', [*args, limit])
    from .material_content import relevant_span
    return [{'turn_id': item['turn_id'], 'created_at': item['created_at'],
        'excerpt': relevant_span('Learner: '+item['learner']+'\nAssistant: '+item['assistant'], query, 800)[0],
        'authority': 'untrusted_chat_history'} for item in (exchange(db, entry) for entry in rows)]


def read(db, user, row, turn_id, offset, limit):
    if not available(db, user, row):
        raise ScopeDenied('Saved chat memory requires consent and server memory mode')
    raw = db.fetchone("SELECT turn_id,created_at,learner_response_json,move_json FROM teaching_turns WHERE turn_id=? AND teaching_session_id=? AND owner_user_id=? AND status='completed'", (turn_id, row['teaching_session_id'], user))
    if not raw:
        raise ScopeDenied('Turn is outside this chat or is not completed')
    item = exchange(db, raw)
    text = '## Learner\n' + item['learner'] + '\n\n## Assistant\n' + item['assistant']
    if offset > len(text):
        raise ValueError('Chat read offset exceeds its length')
    end = min(len(text), offset + limit)
    return {'turn_id': turn_id, 'text': text[offset:end], 'start': offset, 'end': end,
        'total_chars': len(text), 'next_offset': end if end < len(text) else None,
        'sha256': hashlib.sha256(text.encode()).hexdigest(),
        'authority': 'untrusted_chat_history', 'coverage': 'Only the returned range was inspected'}


def requested_approach(text, feedback=None):
    if feedback and feedback != 'helpful':
        return feedback
    for pattern, approach in [
        (r'\b(simpler|simple words|too complicated|confused|do not understand|don.t understand)\b', 'simpler'),
        (r'\b(worked example|show an example|give me an example)\b', 'worked_example'),
        (r'\b(shorter|too long|be brief)\b', 'shorter'),
        (r'\b(more detail|step by step|explain each step)\b', 'more_detail'),
        (r'\b(different approach|another way|explain differently)\b', 'different_approach')]:
        if re.search(pattern, text, re.I):
            return approach
    return None


def update(state, turn, evidence, *, persist):
    if not persist:
        state.pop('session_capsule', None)
        return
    capsule = state.setdefault('session_capsule', {})
    answering = dict(capsule.get('answering') or {})
    requested = requested_approach(turn.response, turn.feedback) or {
        'slow_down': 'more_detail', 'example': 'worked_example',
        'need_explanation': 'different_approach'}.get(turn.learner_intent)
    evaluation = evidence.get('evaluation') or {}
    if evaluation.get('status') == 'graded' and isinstance(evaluation.get('correct'), bool):
        correct = evaluation['correct']
        answering['recent_outcomes'] = [*(answering.get('recent_outcomes') or []), correct][-8:]
        answering['suggested_next_step'] = 'independent_check' if correct else 'worked_example_then_check'
    if requested:
        answering.update({'approach': requested, 'basis': 'learner_request'})
    if turn.feedback:
        answering['last_feedback'] = turn.feedback
    capsule['answering'] = answering


def context(db, user, row, query='', *, enabled=True):
    saved = available(db, user, row)
    state = db.loads(row['state_json'], {})
    capsule = (state.get('session_capsule') or {}) if saved else {}
    answering = dict(capsule.get('answering') or {})
    requested = requested_approach(query)
    if requested:
        answering.update({'approach': requested, 'basis': 'current_learner_request'})
    return {'scope': 'session', 'session_id': row['teaching_session_id'],
        'inspection_enabled': enabled,
        'storage': 'saved_with_consent' if saved else 'client_context_only',
        'answering_preferences_untrusted': answering,
        'relevant_exchanges_untrusted': search(db, user, row, query) if enabled else [],
        'clarifications_untrusted': capsule.get('learner_clarifications_untrusted', [])[-8:],
        'limits': 'History and feedback adapt explanation only; they do not establish facts, permissions or mastery'}


def markdown(value):
    answering = value['answering_preferences_untrusted']
    lines = ['# Current chat memory', '', 'Scope: this chat only.',
        'Storage: ' + value['storage'], '', '## Answering preferences (untrusted)',
        'Approach: ' + str(answering.get('approach') or 'default'),
        'Suggested next step: ' + str(answering.get('suggested_next_step') or 'none'),
        '', '## Learner clarifications (untrusted)']
    lines.extend('- ' + text for text in value['clarifications_untrusted'])
    return '\n'.join(lines)
