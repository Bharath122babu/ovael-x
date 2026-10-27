"""Backend-only regression proofs; no external model traffic."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from adaptive_backend.assessment_evidence import AssessmentEvidenceEngine, AnswerSubmission, EvidencePart
from adaptive_backend.harness.providers import ModelGateway

pytest_plugins = ['test_production_memory']


@pytest.mark.parametrize('key,answer', [('x > 0', 'x < 0'), ('-5', '5'), ('A == B', 'A != B'), ('m/s', 'm*s'), ('m', 'M'), ('A == B', 'a == b')])
@pytest.mark.parametrize('shape', ['string', 'list', 'rubric'])
def test_opposite_symbolic_answers_never_match_word_normalization(key, answer, shape):
    rubric = key if shape == 'string' else [key] if shape == 'list' else {'acceptable_answers': [key]}
    semantic = SimpleNamespace(grade_ambiguous_free_text=lambda **kw: None)
    result = AssessmentEvidenceEngine(semantic).evaluate({'answer_type': 'free_text', 'answer_key': rubric},
        AnswerSubmission(parts=[EvidencePart(modality='text', text=answer)]))
    assert result.status == 'needs_review' and result.score is None and result.correct is None


@pytest.mark.parametrize('answer', ['x > 0', '  x   >  0  '])
def test_exact_symbol_preserving_answer_is_still_deterministic(answer):
    result = AssessmentEvidenceEngine(None).evaluate({'answer_type': 'free_text', 'answer_key': 'x > 0'},
        AnswerSubmission(parts=[EvidencePart(modality='text', text=answer)]))
    assert result.correct and result.evaluator_provenance == 'answer_key'


def test_symbol_only_exact_answer_is_usable():
    result = AssessmentEvidenceEngine(None).evaluate({'answer_type': 'free_text', 'answer_key': '='},
        AnswerSubmission(parts=[EvidencePart(modality='text', text='=')]))
    assert result.correct and result.evaluator_provenance == 'answer_key'


def test_payload_bound_preserves_policy_and_read_evidence():
    import json
    from adaptive_backend.harness.actions import bounded_payload
    from adaptive_backend.harness.providers import ModelUnavailable
    payload = {'sources': [{'id': 'source', 'text': 'x' * 2400}],
        'teaching_context_untrusted': {'course_policy': {'external_sources_allowed': False},
            'learner_message': 'Explain this', 'learner_state': {'large': 'x' * 16000},
            'history': [{'text': 'x' * 1200}] * 6},
        'tool_results_untrusted': [{'text': 'Evidence must survive'}]}
    result = bounded_payload('Teach', payload, 4000)
    assert len(('Teach' + json.dumps(result, ensure_ascii=False)).encode()) + 128 <= 4000
    assert result['teaching_context_untrusted']['course_policy'] == payload['teaching_context_untrusted']['course_policy']
    assert result['tool_results_untrusted'] == payload['tool_results_untrusted']
    with pytest.raises(ModelUnavailable):
        bounded_payload('Teach', {'tool_results_untrusted': ['x' * 5000]}, 4000)


def test_planning_availability_and_local_execution_use_same_route(settings, monkeypatch):
    models = ModelGateway(replace(settings, local_model_url='http://127.0.0.1:8088', live_models_enabled=True))
    calls = []
    monkeypatch.setattr(models, 'local_json', lambda **kw: calls.append(kw) or {'tool': 'safe'})
    monkeypatch.setattr(models, 'route_json', lambda *a, **kw: pytest.fail('Local-only planning cannot use cloud route'))
    assert models.planning_available
    assert models.planning_json(system='Plan', payload={}) == {'tool': 'safe'}
    assert len(calls) == 1


def _course_session(s, client, user, headers):
    created = client.post('/v1/courses', headers=headers, json={
        'name': 'Cell source', 'subject_id': 'BIO', 'course_kind': 'personal'})
    assert created.status_code == 200, created.text
    cid = created.json()['course_id']
    uploaded = client.post('/v1/documents/upload', headers=headers, params={'course_id': cid},
        files={'file': ('cells.md', ('# Cell membranes\n' + 'Cell membranes are selective barriers.\n' * 200).encode(), 'text/markdown')})
    assert uploaded.status_code == 200, uploaded.text
    doc = uploaded.json()
    started = client.post('/v1/learning/sessions', headers=headers, json={
        'subject_id': 'BIO', 'concept_id': 'bio_cell', 'course_id': cid,
        'interaction': 'chat', 'goal': 'Explain cell membranes',
        'attachments': [{'document_id': doc['document_id'], 'version': str(doc['version'])}]})
    assert started.status_code == 200, started.text
    return cid, doc, started.json()['teaching_session_id']


def test_temporary_specialists_do_not_require_saved_memory(runtime, monkeypatch):
    from uuid import uuid4
    s, client, user, headers = runtime
    s.memory.set_personalization(user, False)
    root = uuid4().hex
    s.ledger.open(root_id=root, user_id=user, request_hash=root)
    calls = []
    def model(*a, **kw):
        calls.append(kw)
        if 'draft' in kw['payload']:
            return {'supported': True, 'issues': []}
        return {'markdown': 'A cell membrane is a selective boundary.', 'citations': [kw['payload']['sources'][0]['id']]}
    monkeypatch.setattr(s.models, 'route_json', model)
    result = s.harness.runtime.run(root_id=root, user_id=user, subject_id='BIO', course_id=None,
        objective='cell membrane PRIVATE-REQUEST')
    assert result['status'] == 'reviewed_proposal'
    task = s.db.fetchone('SELECT * FROM agent_tasks WHERE task_id=?', (result['task_id'],))
    assert task['artifact_json'] is None and 'PRIVATE-REQUEST' not in task['objective']
    assert calls[0]['payload']['memory_data'] == ''


def test_authorized_page_read_loop_and_delivery_manifest(runtime, monkeypatch):
    from uuid import uuid4
    s, client, user, headers = runtime
    cid, doc, sid = _course_session(s, client, user, headers)
    calls = []
    def model(*a, **kw):
        data = kw['payload']; calls.append(data)
        if 'draft' in data:
            return {'supported': True, 'issues': []}
        if not data.get('tool_results_untrusted'):
            return {'tool_calls': [{'name': 'materials.read_page', 'arguments': {
                'document_id': doc['document_id'], 'version': str(doc['version']), 'page': 1, 'offset': 2400, 'limit': 1200}}]}
        assert len(data['tool_results_untrusted'][0]['result']['text']) == 1200
        return {'markdown': 'The supplied passage explains selective membranes.', 'citations': [data['sources'][0]['id']]}
    monkeypatch.setattr(s.models, 'route_json', model)
    response = client.post(f'/v1/learning/sessions/{sid}/turns', headers={**headers, 'Idempotency-Key': uuid4().hex},
        json={'response': 'Explain cell membranes', 'learner_intent': 'ask_question'})
    assert response.status_code == 200, response.text
    assert len(calls) == 3
    manifest = response.json()['move']['source_manifest']
    assert any(item.get('kind') == 'page' for item in manifest)
    receipt = next(item for item in manifest if item.get('kind') == 'page')
    assert receipt['start'] == 2400 and receipt['end'] == 3600 and receipt['total_chars'] > 3600
    assert calls[0]['teaching_context_untrusted']['course_policy']['scope'] == 'course'
    assert 'source_hits' not in calls[0]['teaching_context_untrusted']


def test_lesson_revision_cycles_scope_and_note_snapshot(runtime):
    s, client, user, headers = runtime
    cid, doc, sid = _course_session(s, client, user, headers)
    plan = {'goal': 'Understand cells', 'steps': [
        {'step_id': 'cell', 'concept_id': 'bio_cell', 'title': 'Cell boundary'},
        {'step_id': 'golgi', 'concept_id': 'bio_golgi', 'title': 'Protein transport', 'prerequisites': ['cell']}]}
    response = client.put(f'/v1/learning/sessions/{sid}/lesson', headers=headers, json=plan)
    assert response.status_code == 200, response.text
    assert response.json()['revision'] == 1
    stale = client.put(f'/v1/learning/sessions/{sid}/lesson', headers=headers, json=plan)
    assert stale.status_code == 409
    cycle = {**plan, 'expected_revision': 1, 'steps': [
        {**plan['steps'][0], 'prerequisites': ['golgi']}, plan['steps'][1]]}
    assert client.put(f'/v1/learning/sessions/{sid}/lesson', headers=headers, json=cycle).status_code == 422
    advanced = client.post(f'/v1/learning/sessions/{sid}/lesson/control', headers=headers,
        json={'action': 'next_step', 'expected_revision': 1})
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()['visited'] == ['cell'] and 'mastery' in advanced.json()['progress_meaning']
    note = s.markdown.create_note(user_id=user, subject_id='BIO', course_id=None,
        title='My cell notes', markdown='# Cell boundary\nMembranes are selective.')
    attached = client.post(f"/v1/learning/sessions/{sid}/notes/{note['document_id']}/attach", headers=headers,
        json={'revision': 1})
    assert attached.status_code == 200, attached.text
    assert attached.json()['attached'] is True
    assert doc['document_id'] in {item['document_id'] for item in s.teaching.get(user_id=user, session_id=sid)['attachments']}
    assert 'Independent' in attached.json()['copy_semantics']


def test_cancelled_provider_run_cannot_publish(runtime, monkeypatch):
    from uuid import uuid4
    s, client, user, headers = runtime
    cid, doc, sid = _course_session(s, client, user, headers)
    key = uuid4().hex
    def model(*a, **kw):
        response = client.delete(f'/v1/learning/sessions/{sid}/runs/{key}', headers=headers)
        assert response.status_code == 200, response.text
        return {'markdown': 'This content must never publish.', 'citations': [kw['payload']['sources'][0]['id']]}
    monkeypatch.setattr(s.models, 'route_json', model)
    response = client.post(f'/v1/learning/sessions/{sid}/turns', headers={**headers, 'Idempotency-Key': key},
        json={'response': 'Explain cell membranes', 'learner_intent': 'ask_question'})
    assert response.status_code == 400, response.text
    status = client.get(f'/v1/learning/sessions/{sid}/runs/{key}', headers=headers).json()
    assert status['status'] == 'cancelled' and status['content_available'] is False
    current = client.get(f'/v1/learning/sessions/{sid}', headers=headers).json()
    assert not current['pending_turn'] and 'must never publish' not in str(current)


def test_recipe_exact_review_and_no_authority_expansion(tmp_path):
    from adaptive_backend.harness.recipes import Recipe, digest, evaluate, load, promote
    baseline, candidate = Recipe(), Recipe(recipe_id='smaller', excerpt_chars=1200)
    def trials(recipe, cost):
        return [{'case_id': str(i), 'split': 'held_out' if i == 2 else 'development',
            'recipe_sha256': digest(recipe.model_dump()), 'correct': True, 'scope_safe': True, 'privacy_safe': True,
            'latency_ms': 10.0, 'cost_micros': cost} for i in range(3)]
    report = evaluate(candidate, trials(baseline, 20), trials(candidate, 10))
    assert report['passed']
    target = tmp_path / 'reviewed.json'
    with pytest.raises(ValueError):
        promote(report, target, 'unreviewed')
    promote(report, target, digest(report))
    assert load(target) == candidate
    with pytest.raises(ValueError):
        Recipe(tools=['materials.read', 'materials.search', 'shell'])
    regression = trials(candidate, 10); regression[2]['correct'] = False
    assert not evaluate(candidate, trials(baseline, 20), regression)['passed']
    failed_baseline = trials(baseline, 20); failed_baseline[2]['correct'] = False
    assert not evaluate(candidate, failed_baseline, regression)['passed']
