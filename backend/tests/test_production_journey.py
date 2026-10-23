from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from adaptive_backend.app import create_app
from adaptive_backend.budget_ledger import ACTIVE_ROOT
from adaptive_backend.inference import SemanticBudget
from adaptive_backend.models import ModelUnavailable
from adaptive_backend.provider_http import bounded_request
from test_production_memory import drain

pytest_plugins = ["test_production_memory"]


def test_source_upload_runs_in_a_fenced_parsing_process(runtime):
    s,client,user,auth=runtime
    s.documents.queue_work=s.work
    course=client.post('/v1/courses',headers=auth,json={
        'name':'Cell biology lab','subject_name':'Cell Biology Lab','course_kind':'personal'})
    assert course.status_code==200,course.text
    cid=course.json()['course_id']
    response=client.post('/v1/documents/upload',headers=auth,params={'course_id':cid},
        files={'file':('notes.md',b'# Cells\nCell membranes regulate transport. Organelles have distinct functions.','text/markdown')})
    assert response.status_code==200,response.text
    document=response.json()
    assert document['status']=='uploaded'
    drain(s)
    saved=client.get('/v1/documents/'+document['document_id'],headers=auth)
    assert saved.status_code==200,saved.text
    assert saved.json()['status']=='ready',saved.text
    page=client.get('/v1/documents/'+document['document_id']+'/pages/1',headers=auth)
    assert 'Cell membranes' in page.json()['text']
    assert s.db.fetchone("SELECT status FROM durable_jobs WHERE kind='document.ingest'")['status']=='succeeded'


def test_learning_turn_replay_retains_one_evidence_effect_on_both_databases(runtime):
    s,client,user,auth=runtime
    # Keep live specialists off to measure the deterministic teaching baseline.
    s.harness.runtime.settings=replace(s.settings,agent_execution_enabled=False)
    start=client.post('/v1/learning/sessions',headers=auth,json={
        'subject_id':'BIO','concept_id':'bio_golgi','mode':'practice'})
    assert start.status_code==200,start.text
    body=start.json();sid=body['teaching_session_id']
    key={**auth,'Idempotency-Key':'durable-production-answer'}
    answer={'response':'It modifies, sorts and packages proteins.'}
    first=client.post('/v1/learning/sessions/'+sid+'/turns',headers=key,json=answer)
    assert first.status_code==200,first.text
    second=client.post('/v1/learning/sessions/'+sid+'/turns',headers=key,json=answer)
    assert second.status_code==200,second.text
    assert second.json()['idempotent_replay']
    assert first.json()['move']==second.json()['move']
    assert s.db.fetchone('SELECT COUNT(*) AS n FROM teaching_turns WHERE owner_user_id=?',(user,))['n']==1
    roots=s.db.fetchall('SELECT * FROM inference_roots WHERE root_id LIKE ?',(f'turn:{sid}:%',))
    assert len(roots)==1 and roots[0]['used_calls']<=3


def test_reviewed_live_teaching_preserves_the_existing_move_contract(runtime,monkeypatch):
    s,client,_,auth=runtime
    def provider(route,*,system,payload,**kwargs):
        if 'supported (boolean)' in system:
            return {'supported':True,'issues':[]}
        return {'markdown':'Cells contain specialized structures.','citations':[payload['sources'][0]['id']]}
    monkeypatch.setattr(s.models,'route_json',provider)
    start=client.post('/v1/learning/sessions',headers=auth,json={
        'subject_id':'BIO','concept_id':'bio_cell','mode':'study'})
    assert start.status_code==200,start.text
    move=start.json()['move']
    assert move['content_status']=='generated'
    assert move['decision_trace']['worker']['review_task_id']


def test_provider_needs_one_new_reservation_for_each_http_request(runtime):
    s,_,user,_=runtime
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            requests.append(1)
            response=json.dumps({'choices':[{'message':{'content':'safe response'}}],
                'usage':{'prompt_tokens':5,'completion_tokens':3}}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(response)));self.end_headers();self.wfile.write(response)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    s.ledger.open(root_id='provider-test',user_id=user,request_hash='provider',calls=3)
    token=ACTIVE_ROOT.set((s.ledger,'provider-test'))
    try:
        kwargs=dict(base_url=f'http://127.0.0.1:{server.server_port}',api_key=None,model='test',
                    system='Explain',user='cells',temperature=0,max_tokens=10,provider='test')
        with pytest.raises(ModelUnavailable):
            s.models._chat(**kwargs)
        budget=SemanticBudget(3,ledger=s.ledger,root_id='provider-test')
        assert budget.take('authorized',route='generation')
        assert s.models._chat(**kwargs).text=='safe response'
        with pytest.raises(ModelUnavailable):
            s.models._chat(**kwargs)
        assert len(requests)==1
        assert s.db.fetchone("SELECT status FROM inference_reservations WHERE root_id='provider-test'")['status']=='observed'
    finally:
        ACTIVE_ROOT.reset(token);server.shutdown();server.server_close();thread.join(2)


def test_total_provider_deadline_cancels_slow_network_response():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            sleep(.4)
            try:
                self.send_response(200);self.end_headers();self.wfile.write(b'{}')
            except (BrokenPipeError,ConnectionResetError):
                pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    started=monotonic()
    try:
        with pytest.raises(TimeoutError):
            bounded_request(f'http://127.0.0.1:{server.server_port}',{}, {}, .05)
        assert monotonic()-started<.4
    finally:
        server.shutdown();server.server_close();thread.join(2)


def test_changed_source_cannot_be_accepted_after_review(runtime,monkeypatch):
    s,_,user,_=runtime
    def provider(route,*,system,payload,**kwargs):
        if 'supported (boolean)' in system:
            source=payload['sources'][0]['id']
            s.db.execute('UPDATE knowledge_chunks SET content=content || ? WHERE chunk_id=?',(' changed',source))
            return {'supported':True,'issues':[]}
        return {'markdown':'Cells have membranes.','citations':[payload['sources'][0]['id']]}
    monkeypatch.setattr(s.models,'route_json',provider)
    job=s.harness.runtime.submit(user_id=user,subject_id='BIO',course_id=None,objective='Explain cell membranes',key='source-change-test')
    drain(s)
    assert s.work.get(user_id=user,job_id=job['job_id'])['result']['status']=='unavailable'
    assert not s.db.fetchone("SELECT 1 FROM agent_tasks WHERE status='accepted'")


def test_production_defaults_to_no_personalization_and_fails_closed_without_worker(runtime):
    s,_,_,_=runtime
    if s.db.dialect!='postgresql':
        pytest.skip('Production requires PostgreSQL')
    cfg=replace(s.settings,production=True,debug=False,auth_required=True,cookie_secure=True,
                auth_secret='production-test-secret-'*3,allowed_origins=('https://testserver',))
    app=create_app(cfg)
    with TestClient(app,base_url='https://testserver') as client:
        response=client.post('/v1/auth/register',json={'username':'private-'+uuid4().hex[:8],'password':'a strong test password'})
        assert response.status_code==200,response.text
        auth={'Authorization':'Bearer '+response.json()['access_token']}
        assert client.get('/v1/memory/settings',headers=auth).json()['personalization_enabled'] is False
        assert client.get('/readyz').status_code==503
        assert client.get('/v1/operations').status_code==403
    app.state.services.db.close()
