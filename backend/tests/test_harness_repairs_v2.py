"""Regression gates for repaired harness (no external model/provider needed)."""
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from adaptive_backend.app import create_app
from adaptive_backend.evidence_policy import provenance
from adaptive_backend.drill_runtime import DrillError


def register(client, username):
    response = client.post('/v1/auth/register',json={'username':username,
                   'password':'harness-repairs-password-12345'})
    assert response.status_code == 200,response.text
    return response.json()['user_id'],{'Authorization':'Bearer '+response.json()['access_token']}


def event(db, *, user, subject='BIO', concept='bio_cell', meta=None, question=None,
          correct=1, score=1.0, mistake=None, concept_ids=None, timestamp=None):
    sid = str(uuid4())
    when = timestamp or datetime.now(timezone.utc)
    db.execute('''INSERT INTO sessions(session_id,user_id,subject_id,started_at,status,source)
                  VALUES(?,?,?,?,?,?)''',(sid,user,subject,(when-timedelta(seconds=3)).isoformat(),'active','web'))
    eid = str(uuid4())
    metadata = meta or {}
    if question:
        metadata['source_question_id'] = question
    db.execute('''INSERT INTO learning_events(event_id,session_id,user_id,subject_id,
          primary_concept_id,concept_ids_json,timestamp,activity_type,input_mode,correct,
          score,evidence_strength,mistake_type,metadata_json)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(
          eid,sid,user,subject,concept,db.dumps(concept_ids or [concept]),when.isoformat(),
          'practice','text',correct,score,0.9,mistake,db.dumps(metadata)))
    return eid


def test_unknown_assistance_does_not_become_independent(settings):
    services = create_app(settings).state.services
    uid = 'test-unknown'
    event(services.db,user=uid,meta={},question='vetted-1')
    advice = services.practice.advise(user_id=uid,subject_id='BIO',concept_id='bio_cell',
                                      learner_intent='answer',diagnosis={})
    assert advice.independent_attempts == 0
    graph = services.subject_workspace.graph(uid,'BIO')
    assert graph['evidence_nodes'][0]['assistance_status'] == 'unknown'
    assert graph['evidence_nodes'][0]['hint_count'] is None
    assert provenance({'hint_count':0,'attempt_count':1},correct=1,score=1).independence == 'independent'
    assert provenance({'hint_count':1,'attempt_count':1},correct=1,score=1).independence == 'assisted'


def test_no_concept_index_needed_for_source_anchored_discovery(settings,monkeypatch):
    app = create_app(settings)
    with TestClient(app) as client:
        uid,auth = register(client,'discovery-owner-v2')
        course = client.post('/v1/courses',headers=auth,json={'name':'Expert notes','subject_name':'Novel Lesson','course_kind':'personal'}).json()
        subject,course_id = course['subject_id'],course['course_id']
        services = app.state.services
        existing = services.db.fetchall('SELECT * FROM concepts WHERE subject_id=?',(subject,))
        assert len(existing) < 2
        chunk = str(uuid4())
        services.db.execute('''INSERT INTO knowledge_chunks(chunk_id,owner_user_id,course_id,source_id,subject_id,
                content_type,content,verified,created_at) VALUES(?,?,?,?,?,?,?,?,?)''',(
                chunk,uid,course_id,'verified-owned-text',subject,'text',
                'Optimal substructure lets solutions be composed from smaller optimal solutions.',
                1,datetime.now(timezone.utc).isoformat()))
        monkeypatch.setattr(type(services.models),'local_available',property(lambda s:False))
        monkeypatch.setattr(type(services.models),'tutor_available',property(lambda s:True))
        def model(route, *, system, payload, **kwargs):
            assert route=='generation' and 'untrusted' in payload['source_excerpt_untrusted'].__class__.__name__.lower() or route=='generation'
            return {'concepts':[{'name':'Optimal Substructure',
                 'description':'Optimal solution has optimal subproblems',
                 'source_quote':'Optimal substructure lets solutions be composed'}]}
        monkeypatch.setattr(services.models,'route_json',model)
        result = client.post(f'/v1/harness/subjects/{subject}/graph/discover',headers=auth,
                         json={'chunk_id':chunk,'course_id':course_id})
        assert result.status_code == 200,result.text
        proposal = result.json()['proposals'][0]
        assert result.json()['model_calls_used']==1
        assert services.db.fetchone('SELECT 1 FROM concepts WHERE subject_id=? AND name=?',
                                  (subject,'Optimal Substructure')) is None
        _,other_auth = register(client,'discovery-other-v2')
        other = client.post(f"/v1/harness/graph/concepts/{proposal['proposal_id']}/approve",headers=other_auth)
        assert other.status_code == 400
        accepted=client.post(f"/v1/harness/graph/concepts/{proposal['proposal_id']}/approve",headers=auth)
        assert accepted.status_code == 200,accepted.text
        assert accepted.json()['status']=='approved'
        assert services.db.fetchone('SELECT name FROM concepts WHERE concept_id=?',
                                    (accepted.json()['concept_id'],))['name']=='Optimal Substructure'
        assert client.post(f"/v1/harness/graph/concepts/{proposal['proposal_id']}/approve",headers=auth).status_code==400


def test_drill_requires_reviewed_item_and_evaluated_event(settings):
    app = create_app(replace(settings,memory_mode='server'))
    with TestClient(app) as client:
        uid,auth = register(client,'drill-v2')
        other,other_auth = register(client,'drill-other-v2')
        db=app.state.services.db
        question_id='vetted-question-v2'
        db.execute('''INSERT INTO questions(question_id,subject_id,primary_concept_id,stem,answer_type,
                    answer_key_json,is_diagnostic,metadata_json) VALUES(?,?,?,?,?,?,?,?)''',
            (question_id,'BIO','bio_cell','What is a cell?', 'short_text',db.dumps('unit of life'),
             0,db.dumps({'review_status':'approved'})))
        start=client.post('/v1/harness/subjects/BIO/drills',headers=auth,json={
                 'concept_id':'bio_cell','idempotency_key':'unique-v2-0001'})
        assert start.status_code==200,start.text
        result=start.json()
        assert result['question']['question_id']==question_id
        assert 'answer_key' not in str(result)
        again=client.post('/v1/harness/subjects/BIO/drills',headers=auth,json={
                 'concept_id':'bio_cell','idempotency_key':'unique-v2-0001'})
        assert again.json()['run_id']==result['run_id']
        assert client.get(f"/v1/harness/drills/{result['run_id']}",headers=other_auth).status_code==404
        # Same question without evaluator output cannot close a drill.
        event_id=event(db,user=uid,question=question_id,correct=None,score=None,meta={})
        assert client.post(f"/v1/harness/drills/{result['run_id']}/verify",headers=auth,json={'event_id':event_id}).status_code==400
        evaluated=event(db,user=uid,question=question_id,correct=1,score=1.0,meta={})
        verified=client.post(f"/v1/harness/drills/{result['run_id']}/verify",headers=auth,json={'event_id':evaluated})
        assert verified.status_code==200,verified.text
        assert verified.json()['status']=='evaluated_unknown_correct'
        assert client.post(f"/v1/harness/drills/{result['run_id']}/verify",headers=auth,json={'event_id':evaluated}).status_code==200
        assert db.fetchone('SELECT COUNT(*) AS n FROM concept_state WHERE user_id=?',(uid,))['n']==0
        assert client.post('/v1/harness/subjects/BIO/drills',headers=auth,json={
                 'concept_id':'bio_cell','idempotency_key':'unique-v2-0001'}).json()['status']=='evaluated_unknown_correct'
        # No reuse of identical item as a fresh independent check.
        next_response=client.post('/v1/harness/subjects/BIO/drills',headers=auth,json={'concept_id':'bio_cell'})
        assert next_response.json()['status']=='needs_validated_item'
        assert db.fetchone('SELECT COUNT(*) AS n FROM harness_drill_runs WHERE user_id=?',(other,))['n']==0


def test_gap_report_includes_actual_wrong_events_without_answers(settings):
    app=create_app(settings)
    with TestClient(app) as client:
        uid,auth=register(client,'gap-history-v2')
        eid=event(app.state.services.db,user=uid,correct=0,score=0.0,
                  question='mcm-problem-1',mistake='missing_transition_cost',meta={})
        result=client.get('/v1/harness/subjects/BIO/gaps',headers=auth)
        assert result.status_code==200,result.text
        report=result.json()
        assert any(row['event_id']==eid for row in report['mistake_history'])
        assert 'missing_transition_cost' in report['markdown']
        assert 'unknown' in report['markdown']
        assert 'response_text' not in result.text
        app.state.services.memory.delete_memory(user_id=uid,delete_all=True)
        after=client.get('/v1/harness/subjects/BIO/gaps',headers=auth).json()
        assert not after['mistake_history']


def test_vetted_drill_answer_commits_once_and_scores_real_evidence(settings):
    app = create_app(replace(settings,memory_mode='server'))
    with TestClient(app) as client:
        uid,auth = register(client,'drill-e2e-2')
        db = app.state.services.db
        qid = 'drill-numeric-v2'
        db.execute('''INSERT INTO questions(question_id,subject_id,primary_concept_id,
            stem,answer_type,answer_key_json,metadata_json) VALUES(?,?,?,?,?,?,?)''',
            (qid,'DSA','binary_search','2 + 3 = ?', 'numeric',db.dumps(5),db.dumps({'validated':True})))
        created=client.post('/v1/harness/subjects/DSA/drills',headers=auth,
                  json={'concept_id':'binary_search','idempotency_key':'unique-drill-e2e'})
        assert created.status_code==200,created.text
        run=created.json()
        assert run['question']['question_id']==qid
        assert run['status']=='awaiting_evaluated_attempt'
        # A graded numeric answer traverses the existing assessment, memory,
        # adaptive state and proof-learning services atomically.
        answer=client.post(f"/v1/harness/drills/{run['run_id']}/answer",headers=auth,
                  json={'numeric_value':5})
        assert answer.status_code==200,answer.text
        outcome=answer.json()
        assert outcome['evaluation']['score']==1.0
        assert outcome['status'].startswith('evaluated_')
        assert outcome['event_id']
        event=db.fetchone('SELECT metadata_json FROM learning_events WHERE event_id=?',(outcome['event_id'],))
        assert event is not None
        assert db.fetchone('SELECT evidence_count FROM concept_state WHERE user_id=? AND concept_id=?',
               (uid,'binary_search'))['evidence_count']==1
        assert db.fetchone('SELECT COUNT(*) AS n FROM proof_learning_events WHERE user_id=?',(uid,))['n']==1
        repeat=client.post(f"/v1/harness/drills/{run['run_id']}/answer",headers=auth,
                           json={'numeric_value':0})
        assert repeat.status_code==200
        assert repeat.json()['replayed'] is True
        assert db.fetchone('SELECT evidence_count FROM concept_state WHERE user_id=? AND concept_id=?',
               (uid,'binary_search'))['evidence_count']==1
        # Subject-level deletion removes both the source evidence and drill metadata.
        app.state.services.memory.delete_memory(user_id=uid,subject_id='DSA')
        assert db.fetchone('SELECT 1 FROM harness_drill_runs WHERE user_id=?',(uid,)) is None


def test_ambiguous_drill_answer_abstains_and_privacy_mode_blocks_tracking(settings):
    local = create_app(settings)
    with TestClient(local) as client:
        _,auth=register(client,'local-no-durable-drills')
        response=client.post('/v1/harness/subjects/DSA/drills',headers=auth,json={
            'concept_id':'binary_search'})
        assert response.status_code==400
        assert local.state.services.db.fetchone('SELECT COUNT(*) AS n FROM harness_drill_runs')['n']==0
    app=create_app(replace(settings,db_path=settings.db_path.parent/'separate.db',memory_mode='server'))
    with TestClient(app) as client:
        uid,auth=register(client,'needs-review-drills')
        db=app.state.services.db
        qid='free-text-reviewed-2'
        db.execute('''INSERT INTO questions(question_id,subject_id,primary_concept_id,
            stem,answer_type,answer_key_json,metadata_json) VALUES(?,?,?,?,?,?,?)''',
            (qid,'BIO','bio_cell','Explain the cell', 'free_text',db.dumps({'rubric':'valid'}),
             db.dumps({'review_status':'approved'})))
        started=client.post('/v1/harness/subjects/BIO/drills',headers=auth,json={'concept_id':'bio_cell'})
        assert started.status_code==200,started.text
        rid=started.json()['run_id']
        assessed=client.post(f'/v1/harness/drills/{rid}/answer',headers=auth,json={'text':'the cell'})
        assert assessed.status_code==200
        assert assessed.json()['status']=='needs_review'
        assert db.fetchone('SELECT COUNT(*) AS n FROM learning_events WHERE user_id=?',(uid,))['n']==0
        assert db.fetchone('SELECT COUNT(*) AS n FROM concept_state WHERE user_id=?',(uid,))['n']==0


def test_iris_abstains_without_traceable_distinct_items(settings):
    app=create_app(settings)
    uid='no-item-ids-v2'
    db=app.state.services.db
    now=datetime.now(timezone.utc)
    for i in range(3):
        event(db,user=uid,concept='bio_cell',correct=0,score=0,
              mistake='recurring',meta={'hint_count':0,'attempt_count':1},
              timestamp=now+timedelta(seconds=i))
    quality, independent=app.state.services.causal_gaps._evidence_quality(
        db.fetchall('SELECT * FROM learning_events WHERE user_id=?',(uid,)))
    assert quality > 0
    assert independent == 0


def test_gap_markdown_stream_exports_more_than_preview_without_leaking_private_subjects(settings):
    app=create_app(replace(settings,memory_mode='server'))
    with TestClient(app) as client:
        uid,auth=register(client,'gap-long-export-v2')
        _,other=register(client,'gap-long-other-v2')
        db=app.state.services.db
        now=datetime.now(timezone.utc)
        session=str(uuid4())
        db.execute('''INSERT INTO sessions(session_id,user_id,subject_id,started_at,status,source)
                      VALUES(?,?,?,?,?,?)''',(session,uid,'BIO',(now-timedelta(days=2)).isoformat(),'active','system'))
        with db.transaction():
            for i in range(106):
                db.execute('''INSERT INTO learning_events(event_id,session_id,user_id,subject_id,primary_concept_id,
                    concept_ids_json,timestamp,activity_type,input_mode,correct,score,evidence_strength,mistake_type,metadata_json)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(
                    str(uuid4()),session,uid,'BIO','bio_cell',db.dumps(['bio_cell']),
                    (now-timedelta(minutes=i)).isoformat(),'practice','text',0,0,0.75,
                    'test_mistake',db.dumps({'source_question_id':f'question-{i}',
                                              'hint_count':0,'attempt_count':1})))
        preview=client.get('/v1/harness/subjects/BIO/gaps',headers=auth).json()
        assert len(preview['mistake_history']) == 100
        full=client.get('/v1/harness/subjects/BIO/gaps.md',headers=auth)
        assert full.status_code==200
        assert full.headers['cache-control']=='private, no-store'
        assert full.text.count('test_mistake')==106
        assert 'question-105' in full.text
        assert 'response_text' not in full.text
        # Subject is a built-in public curriculum, but learner history must stay private.
        assert 'question-105' not in client.get('/v1/harness/subjects/BIO/gaps.md',headers=other).text
