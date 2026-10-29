"""A real paste -> ingest -> chapter teaching journey, without model credentials."""
from dataclasses import replace

import pytest

from adaptive_backend.lesson_workflow import compact_lesson
from adaptive_backend.text_courses import TextCourse, outline
from test_production_memory import drain

pytest_plugins = ['test_production_memory']


def test_outline_preserves_text_and_ignores_code_headings():
    text = '# DBMS\nOverview\n## Tables\nTables hold rows.\n```sql\n# not a chapter\n```\n## Keys\nKeys identify rows.\n'
    result = outline(TextCourse(title='DBMS', text=text))
    assert ''.join(c['text'] for c in result['chapters']) == text
    assert [c['title'] for c in result['chapters']] == ['Introduction', 'Tables', 'Keys']
    assert result['goal_needs_review'] and result['planning_method'] == 'source_structure'


def test_unstructured_outline_keeps_tail_and_bounds_chapters():
    text = 'rows and keys ' * 1600
    result = outline(TextCourse(title='DBMS', text=text))
    assert ''.join(c['text'] for c in result['chapters']) == text
    assert max(len(c['text']) for c in result['chapters']) <= 6000
    with pytest.raises(ValueError, match='64 chapters'):
        outline(TextCourse(title='Too many', text=''.join(f'## Topic {i}\nMaterial.\n' for i in range(65))))


@pytest.mark.parametrize('kwargs', [{'title': ' ', 'text': 'hello'}, {'title': 'DBMS', 'text': ' '},
    {'title': 'DBMS', 'text': 'one\ftwo'}, {'title': 'DBMS', 'text': 'hello', 'chapters': [{'title': 'a', 'text': 'b'}]}])
def test_empty_or_ambiguous_material_rejected(kwargs):
    with pytest.raises(ValueError):
        TextCourse(**kwargs)


def create_course(client, auth, key='dbms'):
    response = client.post('/v1/study-courses', headers={**auth, 'Idempotency-Key': key}, json={
        'title': 'Learn DBMS', 'goal': 'Understand relational tables and keys',
        'chapters': [
            {'title': 'Tables', 'text': 'TABLE_ONLY_MARKER. A relational table contains rows and named columns. Rows describe records.'},
            {'title': 'Keys', 'text': 'KEY_ONLY_MARKER. A primary key identifies a row uniquely. A foreign key references another table.'}]})
    assert response.status_code == 200, response.text
    return response.json()


def test_explicit_mcq_practice_reaches_generation_from_lesson(runtime, monkeypatch):
    services, client, user, auth = runtime
    created = create_course(client, auth)
    drain(services)
    started = client.post('/v1/study-courses/' + created['course_id'] + '/start', headers=auth)
    assert started.status_code == 200
    frames = []
    def capture(**kwargs):
        frames.append(kwargs['frame'])
        return None
    monkeypatch.setattr(services.teaching.semantic, 'generate_assessment', capture)
    result = client.post('/v1/learning/sessions/' + started.json()['teaching_session_id'] + '/turns',
        headers={**auth, 'Idempotency-Key': 'explicit-mcq-check'},
        json={'response': 'Give me one multiple-choice question about relational tables and rows', 'learner_intent': 'practice'})
    assert result.status_code == 200
    assert frames and frames[-1].semantic_requirement == 'assessment_generation'
    assert frames[-1].context['requested_answer_type'] == 'mcq'


@pytest.mark.parametrize('use_agents', [True, False])
def test_personal_course_full_text_journey_and_resume(runtime, monkeypatch, use_agents):
    s, client, user, auth = runtime
    monkeypatch.setattr(s.teaching.harness.runtime, 'settings', replace(s.settings, agent_execution_enabled=use_agents))
    value = create_course(client, auth)
    drain(s)
    course = value['course_id']
    ready = client.get(f'/v1/study-courses/{course}', headers=auth).json()
    assert ready['ready_to_start'], ready
    assert s.db.fetchone('SELECT source_text FROM text_course_plans WHERE course_id=?', (course,))['source_text'] == ''
    pages = s.db.fetchall('SELECT extracted_text FROM document_pages WHERE document_id=? ORDER BY page_no', (ready['document']['document_id'],))
    assert len(pages) == 2 and 'TABLE_ONLY_MARKER' in pages[0]['extracted_text'] and 'KEY_ONLY_MARKER' in pages[1]['extracted_text']
    hits = s.retrieval.search(query='tables', subject_id=ready['subject_id'], user_id=user, course_id=course,
        document_ids=[ready['document']['document_id']], page_ranges={ready['document']['document_id']: (1, 1)})
    assert hits, [dict(row) for row in s.db.fetchall('SELECT chunk_id,subject_id,version FROM knowledge_chunks WHERE course_id=?', (course,))]
    assert s.retrieval.search(query='', subject_id=ready['subject_id'], user_id=user, course_id=course,
        document_ids=[ready['document']['document_id']], page_ranges={ready['document']['document_id']: (2, 2)}), str([dict(row) for row in s.db.fetchall('SELECT chunk_id,subject_id,owner_user_id,version FROM knowledge_chunks WHERE course_id=?', (course,))])
    frames = []
    probes = []
    probe = s.teaching.decision.knowledge.probe
    def capture_probe(**kwargs):
        value = probe(**kwargs)
        probes.append((kwargs, [hit['chunk_id'] for hit in value.hits]))
        return value
    monkeypatch.setattr(s.teaching.decision.knowledge, 'probe', capture_probe)
    original = s.teaching._generate_move
    def capture(**kwargs):
        frames.append(kwargs['plan'])
        return original(**kwargs)
    monkeypatch.setattr(s.teaching, '_generate_move', capture)
    started = client.post(f'/v1/study-courses/{course}/start', headers=auth)
    assert started.status_code == 200, started.text
    state = started.json()
    sid = state['teaching_session_id']
    for step in state['lesson']['steps']:
        chunks = s.db.fetchall('SELECT concept_ids_json FROM knowledge_chunks WHERE document_id=? AND chunk_id LIKE ?',
            (ready['document']['document_id'], '%:p:' + str(step['material']['first_page'])))
        assert chunks and all(s.db.loads(row['concept_ids_json'], []) == [step['concept_id']] for row in chunks)
    assert state['lesson']['current_step'] == 'chapter-1'
    expected = 'unavailable' if use_agents else 'source_excerpt'
    assert state['move']['content_status'] == expected  # No live provider configured.
    assert frames[-1].source_hits
    assert all('TABLE_ONLY_MARKER' in hit['content'] and 'KEY_ONLY_MARKER' not in hit['content'] for hit in frames[-1].source_hits)
    assert client.post(f'/v1/study-courses/{course}/start', headers=auth).json()['teaching_session_id'] == sid
    for page in (1, 2):
        revision = s.teaching.get(user_id=user, session_id=sid)['lesson']['revision']
        moved = client.post(f'/v1/learning/sessions/{sid}/lesson/control', headers=auth,
            json={'action': 'next_step', 'expected_revision': revision})
        assert moved.status_code == 200, moved.text
        if page == 1:
            response = client.post(f'/v1/learning/sessions/{sid}/turns', headers={**auth, 'Idempotency-Key': 'chapter-two'},
                json={'response': 'Teach the next chapter', 'learner_intent': 'need_explanation'})
            assert response.status_code == 200, response.text
            result = response.json()
            assert result['move']['content_status'] == expected
            assert frames[-1].source_hits, str([(p[0]['page_ranges'], p[1]) for p in probes])
            assert all('KEY_ONLY_MARKER' in hit['content'] and 'TABLE_ONLY_MARKER' not in hit['content'] for hit in frames[-1].source_hits)
    from adaptive_backend.teaching import LearningTurnInput
    with pytest.raises(ValueError, match='complete'):
        s.teaching.turn(user_id=user, session_id=sid, idempotency_key='after-completion', turn=LearningTurnInput(response='continue'))
    assert not s.db.fetchone('SELECT 1 FROM learning_events WHERE user_id=? AND correct IS NOT NULL', (user,))


def test_course_creation_idempotency_and_private_access(runtime):
    s, client, user, auth = runtime
    first = create_course(client, auth)
    assert create_course(client, auth)['course_id'] == first['course_id']
    bad = client.post('/v1/study-courses', headers={**auth, 'Idempotency-Key': 'dbms'}, json={'title': 'Other', 'text': 'Other material'})
    assert bad.status_code == 409
    other = client.post('/v1/auth/register', json={'username': 'other-course-owner', 'password': 'a strong test password'}).json()
    denied = client.get('/v1/study-courses/' + first['course_id'], headers={'Authorization': 'Bearer ' + other['access_token']})
    assert denied.status_code == 404
    drain(s)
    doc = s.documents.get(user, first['document']['document_id'])
    s.db.execute('UPDATE documents SET version=2 WHERE document_id=?', (doc['document_id'],))
    changed = client.get('/v1/study-courses/' + first['course_id'], headers=auth).json()
    assert changed['status'] == 'source_changed' and not changed['ready_to_start']
    assert client.post('/v1/study-courses/' + first['course_id'] + '/start', headers=auth).status_code == 409
    s.documents.delete(user, doc['document_id'])
    assert client.get('/v1/study-courses/' + first['course_id'], headers=auth).json()['status'] == 'source_deleted'
    assert client.post('/v1/study-courses/' + first['course_id'] + '/start', headers=auth).status_code == 409


def test_model_capsule_does_not_repeat_entire_syllabus():
    steps = [{'step_id': str(i), 'title': 'Topic ' + str(i)} for i in range(64)]
    compact = compact_lesson({'lesson': {'goal': 'Learn', 'phase': 'teach', 'current_step': '3',
        'progress_meaning': 'navigation', 'steps': steps, 'visited': ['0', '1', '2']}})
    assert compact['current'] == steps[3] and compact['step_count'] == 64 and 'steps' not in compact


def test_interrupted_upload_is_recoverable_without_duplicate_courses(runtime, monkeypatch):
    s, client, user, auth = runtime
    original = s.documents.upload
    async def fail(**kwargs):
        raise ValueError('Synthetic storage interruption')
    monkeypatch.setattr(s.documents, 'upload', fail)
    payload = {'title': 'DBMS', 'text': 'A relational table stores rows and columns.'}
    headers = {**auth, 'Idempotency-Key': 'recoverable'}
    assert client.post('/v1/study-courses', headers=headers, json=payload).status_code == 409
    saved = s.db.fetchone('SELECT source_text FROM text_course_plans WHERE owner_user_id=?', (user,))
    assert saved['source_text'] == payload['text']
    monkeypatch.setattr(s.documents, 'upload', original)
    response = client.post('/v1/study-courses', headers=headers, json=payload)
    assert response.status_code == 200, response.text
    assert s.db.fetchone('SELECT COUNT(*) n FROM courses WHERE owner_user_id=?', (user,))['n'] == 1
    deleted = client.request('DELETE', '/v1/auth/account', headers=auth, json={'password': 'a strong test password'})
    assert deleted.status_code == 200, deleted.text
    assert not s.db.fetchone('SELECT 1 FROM text_course_plans WHERE owner_user_id=?', (user,))


def test_v11_upgrade_adds_course_plans_and_preserves_courses(runtime):
    s, client, user, auth = runtime
    value = create_course(client, auth)
    # An isolated fixture simulates the pre-feature schema; no live data is touched.
    s.db.execute('DROP TABLE text_course_plans')
    if s.db.dialect == 'postgresql':
        s.db.execute('DELETE FROM schema_migrations WHERE version=12')
        s.db.execute("INSERT INTO schema_migrations(version,applied_at) VALUES(11,'test') ON CONFLICT DO NOTHING")
    else:
        s.db.execute('PRAGMA user_version=11')
    s.db.initialize()
    assert s.db.fetchone('SELECT course_id FROM courses WHERE course_id=?', (value['course_id'],))
    assert not s.db.fetchone('SELECT 1 FROM text_course_plans')
    version = s.db.fetchone('SELECT MAX(version) v FROM schema_migrations')['v'] if s.db.dialect == 'postgresql' else s.db.fetchone('PRAGMA user_version')[0]
    assert version == 12
