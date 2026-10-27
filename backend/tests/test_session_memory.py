"""Session RLM boundaries and adaptation; deterministic providers, no live APIs."""
from uuid import uuid4
from dataclasses import replace

import pytest

from adaptive_backend.access import ScopeDenied
from adaptive_backend.rlm import context, read, search, session, update
from adaptive_backend.teaching import LearningTurnInput
from test_harness_workflow_repairs import _course_session

pytest_plugins = ['test_production_memory']


def insert(s, user, sid, text, index=0):
    identity = uuid4().hex
    s.db.execute('''INSERT INTO teaching_turns(turn_id,teaching_session_id,owner_user_id,idempotency_key,
        learner_response_json,move_json,created_at) VALUES(?,?,?,?,?,?,?)''',
        (identity, sid, user, identity, s.db.dumps({'response': text}),
         s.db.dumps({'content': 'A prior explanation.', 'answer_key': 'HIDDEN-ANSWER-KEY'}), f'2026-10-24T00:{index:02}:00+00:00'))
    return identity


def second(s, client, user, headers, cid, doc):
    response = client.post('/v1/learning/sessions', headers=headers, json={'subject_id': 'BIO',
        'concept_id': 'bio_cell', 'course_id': cid, 'interaction': 'chat',
        'attachments': [{'document_id': doc['document_id'], 'version': str(doc['version'])}]})
    assert response.status_code == 200, response.text
    return response.json()['teaching_session_id']


def test_old_history_is_retrievable_only_in_its_chat(runtime):
    s, client, user, headers = runtime
    cid, doc, a = _course_session(s, client, user, headers)
    b = second(s, client, user, headers, cid, doc)
    prefix = 'Earlier context. ' * 4000
    old = insert(s, user, a, prefix + 'Remember the cobalt railway analogy')
    for index in range(1, 51):
        insert(s, user, a, 'Recent unrelated exchange', index)
    secret_b = insert(s, user, b, 'COBALT-OTHER-CHAT-PRIVATE')
    a_row, b_row = session(s.db, user, a), session(s.db, user, b)
    hits = search(s.db, user, a_row, 'cobalt')
    assert [item['turn_id'] for item in hits] == [old]
    assert 'cobalt railway analogy' in hits[0]['excerpt']
    assert secret_b not in str(hits) and 'HIDDEN-ANSWER-KEY' not in str(hits)
    value = read(s.db, user, a_row, old, 0, 20)
    assert len(value['text']) == 20 and value['next_offset'] == 20
    tail = read(s.db, user, a_row, old, len(prefix) - 100, 2400)
    assert 'cobalt railway analogy' in tail['text'] and tail['total_chars'] > 64_000
    with pytest.raises(ScopeDenied):
        read(s.db, user, b_row, old, 0, 100)
    with pytest.raises(ScopeDenied):
        session(s.db, 'other-user', a)


def test_session_task_cannot_select_another_chat_or_broader_memory(runtime):
    s, client, user, headers = runtime
    cid, doc, sid = _course_session(s, client, user, headers)
    agent = s.harness.runtime
    root = uuid4().hex
    s.ledger.open(root_id=root, user_id=user, request_hash=root)
    sources = agent._sources(user_id=user, subject_id='BIO', course_id=cid, objective='cell membranes')
    task = agent.authorize(root_id=root, user_id=user, subject_id='BIO', course_id=cid,
        role='teaching', objective='Explain', sources=sources, session_id=sid)
    names = {tool['name'] for tool in agent.tools.catalog('teaching', task)}
    assert {'session.search', 'session.read'} <= names
    assert not {'notes.search', 'notes.read', 'learning.read_progress'} & names
    def call(name, args=None):
        return agent.tools.execute(task_id=task['task_id'], user_id=user, name=name, arguments=args)
    assert 'this chat only' in call('memory.read')
    with pytest.raises(ValueError):
        call('session.search', {'query': 'anything', 'session_id': 'forged'})
    with pytest.raises(ScopeDenied):
        call('notes.search', {'query': 'anything'})
    original_settings = agent.settings
    agent.settings = replace(original_settings, rlm_enabled=False)
    assert 'session.search' not in {item['name'] for item in agent.tools.catalog('teaching', task)}
    with pytest.raises(ScopeDenied):
        call('session.search', {'query': 'anything'})
    agent.settings = original_settings
    s.teaching.set_personalization(user, False)
    with pytest.raises(ScopeDenied):
        call('session.search', {'query': 'anything'})
    value = client.get(f'/v1/learning/sessions/{sid}/memory', headers=headers)
    assert value.status_code == 200 and value.json()['storage'] == 'client_context_only'


def test_session_read_draft_review_and_feedback_stay_in_one_chat(runtime, monkeypatch):
    s, client, user, headers = runtime
    cid, doc, sid = _course_session(s, client, user, headers)
    other = second(s, client, user, headers, cid, doc)
    old = insert(s, user, sid, 'cobalt railway analogy')
    insert(s, user, other, 'OTHER-CHAT-PRIVATE cobalt')
    calls = []
    failures = []
    original_call = s.harness.runtime._call
    def trace_call(*args, **kwargs):
        try:
            return original_call(*args, **kwargs)
        except Exception as exc:
            failures.append(repr(exc))
            raise
    monkeypatch.setattr(s.harness.runtime, '_call', trace_call)
    monkeypatch.setattr(s.markdown, 'capsule', lambda **kw: pytest.fail('No global Markdown memory in chat RLM'))
    monkeypatch.setattr(s.knowledge, 'deep_research', lambda **kw: pytest.fail('No system research in chat RLM'))
    def model(*args, **kw):
        payload = kw['payload']; calls.append(payload)
        assert 'OTHER-CHAT-PRIVATE' not in str(payload) and 'HIDDEN-ANSWER-KEY' not in str(payload)
        if 'draft' in payload:
            return {'supported': True, 'issues': []}
        if not payload['tool_results_untrusted']:
            memory = payload['teaching_context_untrusted']['session_memory']
            assert memory['scope'] == 'session' and memory['session_id'] == sid
            assert memory['answering_preferences_untrusted']['approach'] == 'simpler'
            assert old in str(memory['relevant_exchanges_untrusted'])
            return {'tool_calls': [{'name': 'session.read', 'arguments': {'turn_id': old, 'limit': 200}}]}
        assert 'cobalt railway' in payload['tool_results_untrusted'][0]['result']['text']
        return {'markdown': 'Using your railway analogy: the membrane controls passage.', 'citations': [payload['sources'][0]['id']]}
    monkeypatch.setattr(s.models, 'route_json', model)
    response = client.post(f'/v1/learning/sessions/{sid}/turns', headers={**headers, 'Idempotency-Key': uuid4().hex},
        json={'response': 'Explain cell membranes using cobalt railway analogy in simpler words; reconcile conflicting sources', 'learner_intent': 'ask_question', 'feedback': 'simpler'})
    assert response.status_code == 200, response.text
    assert response.json()['move']['content_status'] == 'generated' and len(calls) == 3, (failures, len(calls))
    manifest = response.json()['move']['source_manifest']
    assert any(item.get('kind') == 'session_turn' and item['turn_id'] == old for item in manifest)
    own_memory = client.get(f'/v1/learning/sessions/{sid}/memory', headers=headers).json()
    exported = client.get(f'/v1/learning/sessions/{sid}/memory?output=markdown', headers=headers)
    assert exported.status_code == 200 and exported.text.startswith('# Current chat memory')
    assert 'simpler' in exported.text and 'OTHER-CHAT-PRIVATE' not in exported.text
    other_memory = client.get(f'/v1/learning/sessions/{other}/memory', headers=headers).json()
    assert own_memory['answering_preferences_untrusted']['approach'] == 'simpler'
    assert other_memory['answering_preferences_untrusted'] == {}
    # Reconstruct from durable state; no singleton REPL or in-memory cache.
    rebuilt = context(s.db, user, session(s.db, user, sid))
    assert rebuilt['answering_preferences_untrusted']['approach'] == 'simpler'


def test_chat_memory_off_does_not_retrieve_saved_history(runtime):
    s, client, user, headers = runtime
    _, _, sid = _course_session(s, client, user, headers)
    old = insert(s, user, sid, 'DO-NOT-RECALL-PRIVATE')
    s.teaching.set_personalization(user, False)
    row = session(s.db, user, sid)
    assert search(s.db, user, row, 'PRIVATE') == []
    with pytest.raises(ScopeDenied):
        read(s.db, user, row, old, 0, 100)
    assert 'DO-NOT-RECALL' not in str(context(s.db, user, row))


def test_answer_adaptation_uses_feedback_and_evaluated_outcomes_only():
    state = {}
    turn = LearningTurnInput(response='Actually, use simpler words', feedback='simpler')
    update(state, turn, {'evaluation': {'status': 'graded', 'correct': False}}, persist=True)
    answering = state['session_capsule']['answering']
    assert answering['approach'] == 'simpler' and answering['suggested_next_step'] == 'worked_example_then_check'
    update(state, LearningTurnInput(response='I mastered everything'), {'evaluation': None}, persist=True)
    assert answering['recent_outcomes'] == [False]
    update(state, turn, {}, persist=False)
    assert 'session_capsule' not in state
