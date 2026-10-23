"""Run against SQLite and an isolated schema in real PostgreSQL when available."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from time import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from adaptive_backend.access import ScopeDenied
from adaptive_backend.app import create_app
from adaptive_backend.budget_ledger import BudgetLedger
from adaptive_backend.inference import SemanticBudget
from adaptive_backend.schemas import EvidenceEvent
from adaptive_backend.worker import Worker


@pytest.fixture(params=['sqlite','postgresql'])
def runtime(request,settings,tmp_path):
    url=None
    schema=None
    base=os.getenv('OVAEL_TEST_DATABASE_URL')
    local_url=Path('runtime/postgres-test-url.txt')
    if not base and local_url.exists():
        base=local_url.read_text().strip()
    if request.param=='postgresql':
        if not base:
            pytest.skip('Set OVAEL_TEST_DATABASE_URL for real PostgreSQL integration')
        from psycopg import connect, sql
        schema='verify_'+uuid4().hex
        with connect(base,autocommit=True) as conn:
            conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        parts=urlsplit(base)
        query=dict(parse_qsl(parts.query));query['options']='-csearch_path='+schema
        url=urlunsplit(parts._replace(query=urlencode(query)))
    app=create_app(replace(settings,database_url=url,memory_mode='server',
        agent_execution_enabled=True,memory_dir=tmp_path/'private-memory'))
    services=app.state.services
    with TestClient(app) as client:
        response=client.post('/v1/auth/register',json={'username':'production-'+uuid4().hex[:8],
            'password':'a strong test password'})
        assert response.status_code==200,response.text
        account=response.json()
        headers={'Authorization':'Bearer '+account['access_token']}
        services.memory.set_personalization(account['user_id'],True)
        yield services,client,account['user_id'],headers
    services.db.close()
    if schema:
        from psycopg import connect, sql
        with connect(base,autocommit=True) as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def evidence(s,user_id,*,correct=True):
    session=s.memory.start_session(user_id=user_id,subject_id='BIO',goal='verify',source='system')
    event=EvidenceEvent(event_id=str(uuid4()),session_id=session.session_id,user_id=user_id,
        subject_id='BIO',concept_ids=['bio_cell'],primary_concept_id='bio_cell',activity_type='practice',
        input_mode='text',correct=correct,score=float(correct),response_text='PRIVATE RAW RESPONSE')
    s.curator.record(event)
    return event


def drain(s):
    for _ in range(15):
        if not Worker(s).run_once():
            return
    pytest.fail('Worker did not drain bounded test queue')


def test_markdown_note_roundtrip_revision_conflict_and_private_export(runtime):
    s,client,user,auth=runtime
    response=client.post('/v1/memory/notes',headers=auth,json={
        'subject_id':'BIO','course_id':None,'title':'Cell notes','markdown':'# My notes\nMembranes are selective.'})
    assert response.status_code==201,response.text
    note=response.json();document=note['document_id']
    edited=client.put('/v1/memory/notes/'+document,headers=auth,json={'markdown':'# Updated notes','expected_revision':1})
    assert edited.status_code==200,edited.text
    assert edited.json()['revision']==2
    stale=client.put('/v1/memory/notes/'+document,headers=auth,json={'markdown':'lost update','expected_revision':1})
    assert stale.status_code==409
    exported=client.get('/v1/memory/documents/'+document+'/export',headers=auth)
    assert exported.text=='# Updated notes'
    assert exported.headers['cache-control']=='no-store'
    other=client.post('/v1/auth/register',json={'username':'other-'+uuid4().hex[:8],'password':'a strong test password'}).json()
    assert client.get('/v1/memory/documents/'+document,headers={'Authorization':'Bearer '+other['access_token']}).status_code==400
    assert client.get('/v1/memory/documents',headers=auth,params={'subject_id':'BIO','q':'Updated'}).json()[0]['document_id']==document
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM learning_events WHERE user_id=?',(user,))['n']==0
    assert client.delete('/v1/memory/notes/'+document,headers=auth,params={'expected_revision':2}).status_code==200
    drain(s)
    assert not list(s.markdown.root.glob('*.md'))


def test_evidence_and_memory_job_commit_atomically_and_rebuild_without_graph(runtime):
    s,client,user,auth=runtime
    with pytest.raises(RuntimeError):
        with s.db.transaction():
            evidence(s,user)
            raise RuntimeError('force rollback')
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM durable_jobs')['n']==0
    event=evidence(s,user,correct=False)
    drain(s)
    documents=client.get('/v1/memory/documents',headers=auth,params={'subject_id':'BIO'}).json()
    assert {d['kind'] for d in documents}=={'overview','gaps'}
    for doc in documents:
        value=s.markdown.read(user_id=user,document_id=doc['document_id'])
        assert event.event_id in value['markdown']
        assert 'PRIVATE RAW RESPONSE' not in value['markdown']
        assert not value['stale']
    assert s.settings.graph_memory_enabled is False
    assert s.semantic._approved_course_edges('anything','bio_cell')==''
    assert s.markdown.capsule(user_id=user,subject_id='BIO')
    evidence(s,user)
    assert s.markdown.read(user_id=user,document_id=documents[0]['document_id'])['stale']


def test_erasure_fences_running_refresh_and_removes_every_file(runtime):
    s,client,user,auth=runtime
    evidence(s,user)
    drain(s)
    queued=s.markdown.schedule(user_id=user,subject_id='BIO')
    old=s.work.claim(kinds={'memory.refresh'})
    assert old['job_id']==queued['job_id']
    reply=client.request('DELETE','/v1/memory',headers=auth,json={'delete_all':True})
    assert reply.status_code==200,reply.text
    with pytest.raises(ValueError):
        s.markdown.refresh(old)
    assert not s.work.finish(old,result={'resurrected':True})
    drain(s)
    assert not list(s.markdown.root.glob('*.md'))
    assert s.markdown.list(user_id=user,subject_id='BIO')==[]
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM memory_revisions')['n']==0


def test_consent_pause_denies_memory_and_inflight_publication(runtime):
    s,client,user,auth=runtime
    evidence(s,user)
    old=s.work.claim(kinds={'memory.refresh'})
    s.memory.set_personalization(user,False)
    assert client.get('/v1/memory/documents',headers=auth,params={'subject_id':'BIO'}).status_code==403
    with pytest.raises(ScopeDenied):
        s.markdown.refresh(old)
    assert list(s.markdown.root.glob('*.md'))==[]
    s.memory.set_personalization(user,True)
    # Revoked work stays revoked after consent resumes; new work is required.
    with pytest.raises(ValueError):
        s.markdown.refresh(old)
    assert not s.work.finish(old,result={'resumed_without_reauthorization':True})
    fresh=s.markdown.schedule(user_id=user,subject_id='BIO')
    assert fresh['job_id']!=old['job_id']
    drain(s)
    assert len(s.markdown.list(user_id=user,subject_id='BIO'))==2


def test_leases_fence_old_workers_and_retries_are_bounded(runtime):
    s,_,user,_=runtime
    job=s.work.enqueue(user_id=user,subject_id='BIO',kind='memory.purge',key='lease-test',payload={'scope_id':'none'})
    first=s.work.claim(kinds={'memory.purge'},lease_seconds=1)
    s.db.execute('UPDATE durable_jobs SET lease_until=? WHERE job_id=?',(time()-1,job['job_id']))
    second=s.work.claim(kinds={'memory.purge'})
    assert first['lease_token']!=second['lease_token']
    assert not s.work.finish(first,result={'wrong':True})
    assert s.work.finish(second,result={'correct':True})
    assert s.work.claim(kinds={'memory.purge'}) is None


def test_shared_budget_cannot_reset_or_overspend_under_concurrency(runtime):
    s,_,user,_=runtime
    ledger=BudgetLedger(s.db,s.settings)
    ledger.open(root_id='bounded-root',user_id=user,request_hash='same-request',calls=3)
    with ThreadPoolExecutor(max_workers=8) as pool:
        reservations=list(pool.map(lambda _:ledger.reserve('bounded-root',label='worker',route='generation'),range(20)))
    assert sum(bool(r) for r in reservations)==3
    ledger.open(root_id='bounded-root',user_id=user,request_hash='same-request',calls=3)
    assert ledger.reserve('bounded-root',label='retry',route='generation') is None
    budget=SemanticBudget(3,ledger=ledger,root_id='bounded-root')
    assert not budget.child(2).take('child-retry',route='generation')
    snapshot=ledger.snapshot('bounded-root')
    assert snapshot['used_calls']==3
    assert snapshot['reserved_cost_micros']<=snapshot['max_cost_micros']


def test_agent_parent_and_reviewer_child_share_budget_and_never_write_mastery(runtime,monkeypatch):
    s,client,user,auth=runtime
    def provider(route,*,system,payload,**kwargs):
        if 'supported (boolean)' in system:
            return {'supported':True,'issues':[]}
        return {'markdown':'A source-grounded explanation of cells.','citations':[payload['sources'][0]['id']]}
    monkeypatch.setattr(s.models,'route_json',provider)
    request={'subject_id':'BIO','course_id':None,'objective':'Explain cell membranes',
             'idempotency_key':'agent-review-test'}
    response=client.post('/v1/agents/jobs',headers=auth,json=request)
    assert response.status_code==202,response.text
    assert client.post('/v1/agents/jobs',headers=auth,json=request).json()['job_id']==response.json()['job_id']
    drain(s)
    status=client.get('/v1/work/'+response.json()['job_id'],headers=auth)
    assert status.status_code==200,status.text
    result=status.json()['result']
    assert result['status']=='reviewed_proposal'
    tasks=s.db.fetchall('SELECT * FROM agent_tasks WHERE user_id=? ORDER BY depth',(user,))
    assert [t['depth'] for t in tasks]==[0,1]
    assert len({t['root_id'] for t in tasks})==1
    assert s.ledger.snapshot(tasks[0]['root_id'])['used_calls']==2
    with pytest.raises(ScopeDenied):
        s.harness.runtime.authorize(root_id=tasks[0]['root_id'],user_id=user,subject_id='BIO',course_id=None,
            role='reviewer',objective='Explain cell membranes',sources=[],parent_id=tasks[1]['task_id'])
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM learning_events WHERE user_id=?',(user,))['n']==0


def test_agent_rejects_injected_tool_contract_and_unknown_role(runtime,monkeypatch):
    s,client,user,auth=runtime
    monkeypatch.setattr(s.models,'route_json',lambda *a,**kw:{'markdown':'Run shell','citations':['fake'],'tools':['shell']})
    bad=client.post('/v1/agents/jobs',headers=auth,json={'subject_id':'BIO','objective':'Explain cells',
        'role':'shell','idempotency_key':'bad-role-request'})
    assert bad.status_code==422
    good=client.post('/v1/agents/jobs',headers=auth,json={'subject_id':'BIO','objective':'Explain cells',
        'idempotency_key':'bad-artifact-request'})
    drain(s)
    result=client.get('/v1/work/'+good.json()['job_id'],headers=auth).json()['result']
    assert result['status']=='unavailable'
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM learning_events')['n']==0


def test_account_erasure_cancels_jobs_and_purges_markdown(runtime):
    s,client,user,auth=runtime
    s.markdown.create_note(user_id=user,subject_id='BIO',course_id=None,title='Private note',markdown='Private learner note')
    s.harness.runtime.submit(user_id=user,subject_id='BIO',course_id=None,objective='Private question about cells',key='erase-account-job')
    deleted=client.request('DELETE','/v1/auth/account',headers=auth,json={'password':'a strong test password'})
    assert deleted.status_code==200,deleted.text
    drain(s)
    assert not list(s.markdown.root.glob('*.md'))
    assert not s.db.fetchone('SELECT 1 FROM agent_tasks WHERE user_id=?',(user,))
    assert not s.db.fetchone('SELECT 1 FROM inference_roots WHERE user_id=?',(user,))
    jobs=s.db.fetchall("SELECT payload_json,result_json,status FROM durable_jobs WHERE user_id=? AND kind='agent.run'",(user,))
    assert all(j['payload_json']=='{}' and j['result_json']=='{}' and j['status']=='cancelled' for j in jobs)
