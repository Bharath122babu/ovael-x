"""Regression journeys for source fidelity, conversational context and evidence."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4
from zipfile import ZipFile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation
from pypdf import PdfWriter

from adaptive_backend.app import create_app
from adaptive_backend.assessment_evidence import EvaluationResult
from adaptive_backend.harness.budget import SemanticBudget
from adaptive_backend.material_content import spans
from adaptive_backend.schemas import EvidenceEvent, OCRResult
from adaptive_backend.worker import Worker

pytest_plugins = ['test_production_memory']


@pytest.fixture
def learner(settings):
    app = create_app(replace(settings, memory_mode='server'))
    with TestClient(app) as client:
        result = client.post('/v1/auth/register', json={'username':'logic-learner', 'password':'Synthetic test password 123!'}).json()
        yield app.state.services, client, result['user_id'], {'Authorization': 'Bearer '+result['access_token']}


def course(client, headers):
    return client.post('/v1/courses', headers=headers, json={'name':'Biology notes', 'subject_id':'BIO', 'course_kind':'personal'}).json()


def upload(client, headers, name, content, course_id=None, **params):
    response = client.post('/v1/documents/upload', headers=headers, params={'course_id':course_id, **params} if course_id else params,
        files={'file':(name,content,'application/octet-stream')})
    assert response.status_code == 200, response.text
    return response.json()


def start(client, headers, course_id=None, **extra):
    response = client.post('/v1/learning/sessions', headers=headers, json={
        'subject_id':'BIO','concept_id':'bio_golgi','mode':'study','goal':'Explain photosynthesis',
        **({'course_id':course_id} if course_id else {}), **extra})
    assert response.status_code == 200, response.text
    return response.json()


def turn(client, headers, sid, text, intent='ask_question', **extra):
    response = client.post(f'/v1/learning/sessions/{sid}/turns', headers={**headers,'Idempotency-Key':uuid4().hex},
        json={'response':text,'learner_intent':intent, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_long_note_has_lossless_index_and_learning_objects(learner):
    s, client, user, headers = learner
    c = course(client, headers)
    text = '# Photosynthesis\n' + 'Light energy in chloroplasts.\n' * 4500 + 'TAILZEBRAMARKER'
    doc = upload(client, headers, 'long.md', text.encode(), c['course_id'])
    chunks = s.db.fetchall('SELECT content FROM knowledge_chunks WHERE document_id=?', (doc['document_id'],))
    assert sum(len(r['content']) for r in chunks) == len(text)
    assert any('TAILZEBRAMARKER' in r['content'] for r in chunks)
    assert s.db.fetchone("SELECT count(*) AS n FROM learning_ir_objects WHERE document_id=? AND content LIKE '%TAILZEBRAMARKER%'", (doc['document_id'],))['n'] == 1
    assert doc['outline'][0]['heading'] == 'Photosynthesis'
    assert s.retrieval.search(query='TAILZEBRAMARKER', subject_id='BIO', user_id=user, course_id=c['course_id'])
    assert ''.join(p for _,_,p in spans(text)) == text


def test_docx_and_slide_tables_keep_content(learner):
    s, client, user, headers = learner
    c = course(client, headers)
    word = Document(); word.add_paragraph('Photosynthesis paragraph')
    word.add_table(rows=1,cols=1).cell(0,0).text = 'TABLEOTTERMARKER'
    data=BytesIO(); word.save(data)
    doc = upload(client, headers, 'cells.docx', data.getvalue(), c['course_id'])
    assert 'TABLEOTTERMARKER' in s.documents.page(user,doc['document_id'],1)['text']
    slides=Presentation(); slide=slides.slides.add_slide(slides.slide_layouts[6])
    slide.shapes.add_table(1,1,0,0,1000000,1000000).table.cell(0,0).text='SLIDEBEAVERMARKER'
    data=BytesIO(); slides.save(data)
    doc=upload(client,headers,'slides.pptx',data.getvalue(),c['course_id'])
    assert 'SLIDEBEAVERMARKER' in s.documents.page(user,doc['document_id'],1)['text']


def test_epub_uses_spine_and_not_zip_order(learner):
    s,client,user,headers=learner
    data=BytesIO()
    with ZipFile(data,'w') as z:
        z.writestr('mimetype','application/epub+zip')
        z.writestr('META-INF/container.xml','<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>')
        z.writestr('book.opf','<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
        z.writestr('a.xhtml','<p>Second photosynthesis section</p>')
        z.writestr('b.xhtml','<p>First photosynthesis section</p>')
    doc=upload(client,headers,'book.epub',data.getvalue(),course(client,headers)['course_id'])
    assert s.documents.page(user,doc['document_id'],1)['text'].startswith('First')


def test_ocr_confidence_is_preserved_and_not_indexed(learner,monkeypatch):
    s,client,user,headers=learner
    monkeypatch.setattr(s.documents,'ocr',SimpleNamespace(extract=lambda *a,**k: OCRResult(text='Noisy photosynthesis',engine='test-ocr',confidence=.01)))
    data=BytesIO();Image.new('RGB',(50,50),'white').save(data,format='PNG')
    doc=upload(client,headers,'noisy.png',data.getvalue(),course(client,headers)['course_id'])
    assert doc['status']=='failed_retryable' and doc['review_pages']==1
    assert s.documents.page(user,doc['document_id'],1)['provenance']['confidence']==.01
    assert not s.db.fetchall('SELECT chunk_id FROM knowledge_chunks WHERE document_id=?',(doc['document_id'],))
    def no_renderer(*a): raise RuntimeError('Controlled missing renderer')
    monkeypatch.setattr('adaptive_backend.documents.render_pdf_page',no_renderer)
    pdf=BytesIO();Image.new('RGB',(50,50),'white').save(pdf,format='PDF')
    fallback=upload(client,headers,'fallback.pdf',pdf.getvalue(),doc['course_id'])
    assert fallback['status']=='failed_retryable'
    assert s.documents.page(user,fallback['document_id'],1)['provenance']['confidence']==.01


def test_scan_continuation_uses_real_queue_and_cached_pages(learner,monkeypatch):
    s,client,user,headers=learner
    calls=[]
    monkeypatch.setattr('adaptive_backend.documents.render_pdf_page',lambda *a:b'controlled-page')
    monkeypatch.setattr(s.documents,'ocr',SimpleNamespace(extract=lambda *a,**k:(calls.append(k['language']) or OCRResult(text='Photosynthesis page text',engine='test-ocr',confidence=.98))))
    pdf=PdfWriter()
    for _ in range(31):pdf.add_blank_page(width=100,height=200)
    data=BytesIO();pdf.write(data)
    doc=upload(client,headers,'scan.pdf',data.getvalue(),course(client,headers)['course_id'],language='eng+hin')
    assert len(calls)==30 and doc['pending_pages']==1
    job=s.work.claim(kinds={'document.ingest'})
    assert job
    result=s.documents._native_extract(user,doc['document_id'])
    s.work.finish(job,result=result)
    assert result['status']=='ready' and len(calls)==31 and set(calls)=={'eng+hin'}
    assert s.documents.page(user,doc['document_id'],1)['provenance']['confidence']==.98


def test_actual_background_worker_finalizes_ir_and_preserves_roles(learner,monkeypatch):
    s,client,user,headers=learner
    monkeypatch.setattr(s.documents,'queue_work',s.work)
    c=course(client,headers)
    doc=upload(client,headers,'queued.txt',b'Photosynthesis uses light energy.',c['course_id'])
    assert doc['status']=='uploaded'
    assert Worker(s).run_once()
    assert s.documents.get(user,doc['document_id'])['status']=='ready'
    assert s.db.fetchone('SELECT count(*) AS n FROM learning_ir_objects WHERE document_id=?',(doc['document_id'],))['n']>0
    s.course_intelligence.set_document_role(user_id=user,course_id=c['course_id'],document_id=doc['document_id'],authority='reference')
    s.documents._native_extract(user,doc['document_id'])
    assert s.db.fetchone('SELECT authority FROM document_source_roles WHERE document_id=?',(doc['document_id'],))['authority']=='reference'


def test_selected_document_relevant_tail_and_optout_scope(learner,monkeypatch):
    s,client,user,headers=learner
    c=course(client,headers)
    first=upload(client,headers,'first.md',('Photosynthesis introduction. '*150+' FALCONPASSAGE').encode(),c['course_id'])
    second=upload(client,headers,'second.md',b'Photosynthesis contradictory BOOKTWOMARKER',c['course_id'])
    captured=[]
    def chat(*a,**k):
        import json
        captured.append(json.loads(k['user']))
        return SimpleNamespace(text='Source-grounded response')
    monkeypatch.setattr(s.semantic,'models',SimpleNamespace(local_available=False,tutor_available=True,route_chat=chat))
    s.memory.set_personalization(user,False)
    response=start(client,headers,c['course_id'],goal='FALCONPASSAGE',attachments=[{'document_id':first['document_id']}])
    assert response['move']['content_status']=='generated'
    assert 'FALCONPASSAGE' in captured[0]['trusted_source_excerpt']
    assert 'BOOKTWOMARKER' not in captured[0]['trusted_source_excerpt']
    sid=response['teaching_session_id']
    assert client.get(f'/v1/learning/sessions/{sid}',headers=headers).json()['attachments'][0]['document_id']==first['document_id']
    assert not s.retrieval.search(query='astronautunrelated',subject_id='BIO',user_id=user,course_id=c['course_id'])
    assert s.retrieval.search(query='BOOKTWOMARKER',subject_id='BIO',user_id=user,course_id=c['course_id'],document_ids=[second['document_id']])


def test_followup_history_and_general_chat_do_not_require_course(learner,monkeypatch):
    s,client,user,headers=learner
    captured=[]
    def chat(*a,**k):
        import json
        captured.append(json.loads(k['user']))
        return SimpleNamespace(text='First step: observe. Second step: compare.')
    monkeypatch.setattr(s.semantic,'models',SimpleNamespace(local_available=False,tutor_available=True,route_chat=chat))
    response=client.post('/v1/learning/sessions',headers=headers,json={'interaction':'chat','goal':'How do I study effectively?'} )
    assert response.status_code==200,response.text
    sid=response.json()['teaching_session_id']
    turn(client,headers,sid,'Explain the second step')
    assert any('Second step' in h['text'] for h in captured[-1]['conversation_history_untrusted'])
    saved=client.get(f'/v1/learning/sessions/{sid}',headers=headers).json()
    assert len(saved['history'])>=4
    assert s.db.fetchone('SELECT count(*) AS n FROM proof_learning_events WHERE user_id=?',(user,))['n']==0


def test_help_during_assessment_cannot_become_independent_evidence(learner,monkeypatch):
    s,client,user,headers=learner
    response=start(client,headers,mode='practice')
    assert response['move']['generated_item_id']
    sid=response['teaching_session_id']
    turn(client,headers,sid,'Please help with this question')
    monkeypatch.setattr(s.teaching.evidence_engine,'evaluate',lambda *a,**k: EvaluationResult(score=1,correct=True,confidence=1,status='graded'))
    result=turn(client,headers,sid,'My corrected answer','answer')
    assert result['evidence']['score']==1
    event=s.db.fetchone('SELECT metadata_json FROM learning_events WHERE user_id=? ORDER BY timestamp DESC LIMIT 1',(user,))
    assert s.db.loads(event['metadata_json'],{})['behavior']['hint_count']>=1
    proof=result['evidence']['proof_learning']
    assert proof['evidence_mass']['independent']==0 and proof['evidence_mass']['assisted']>0


def test_proof_replay_and_assistance_gates_on_both_databases(runtime):
    s,_,user,_=runtime
    session=s.memory.start_session(user_id=user,subject_id='BIO',goal=None,source='system')
    event=EvidenceEvent(session_id=session.session_id,user_id=user,subject_id='BIO',concept_ids=['bio_golgi'],primary_concept_id='bio_golgi',activity_type='regression',score=1,correct=True,evidence_strength=1,metadata={'behavior':{'hint_count':0,'attempt_count':1,'evaluator_confidence':1}})
    first=s.proof_learning.record(event=event,requested_dimension='independent',assistance_level=0)
    replay=s.proof_learning.record(event=event,requested_dimension='independent',assistance_level=0)
    assert replay==first
    hinted=event.model_copy(update={'event_id':uuid4().hex,'metadata':{'behavior':{'hint_count':2,'attempt_count':1,'evaluator_confidence':1}}})
    result=s.proof_learning.record(event=hinted,requested_dimension='retention',assistance_level=4)
    assert result['retention']==0
    with pytest.raises(ValueError):
        s.proof_learning.record(event=event.model_copy(update={'score':0}),requested_dimension='independent',assistance_level=0)


def test_page_correction_reindexes_and_stale_attachment_can_be_replaced(learner):
    s,client,user,headers=learner
    c=course(client,headers)
    doc=upload(client,headers,'correct.md',b'Photosynthesis incorrect OCR sentence',c['course_id'])
    lesson=start(client,headers,c['course_id'],attachments=[{'document_id':doc['document_id']}])
    page=s.documents.page(user,doc['document_id'],1)
    payload={'text':'Photosynthesis CORRECTEDLEMURTEXT','expected_version':doc['version'],'expected_hash':page['text_hash']}
    response=client.patch(f"/v1/documents/{doc['document_id']}/pages/1",headers=headers,json=payload)
    assert response.status_code==200,response.text
    updated=response.json(); assert updated['version']==doc['version']+1
    assert s.retrieval.search(query='CORRECTEDLEMURTEXT',subject_id='BIO',user_id=user,course_id=c['course_id'])
    assert client.patch(f"/v1/documents/{doc['document_id']}/pages/1",headers=headers,json=payload).status_code==409
    sid=lesson['teaching_session_id']
    assert client.post(f'/v1/learning/sessions/{sid}/turns',headers={**headers,'Idempotency-Key':uuid4().hex},json={'response':'Explain it','learner_intent':'ask_question'}).status_code==400
    assert client.post(f'/v1/learning/sessions/{sid}/attachments',headers=headers,json=[{'document_id':doc['document_id'],'version':str(updated['version'])}]).status_code==200
    turn(client,headers,sid,'Explain photosynthesis')


def test_selected_notes_cannot_fall_back_to_unrelated_anchor_questions(learner):
    s,client,user,headers=learner
    c=course(client,headers)
    s.course_intelligence.update_constitution(user_id=user,course_id=c['course_id'],policy={'external_sources_allowed':True})
    doc=upload(client,headers,'notes.md',b'Photosynthesis uses light energy.',c['course_id'])
    frame=s.decision.plan(user_id=user,content_user_id=user,subject_id='BIO',concept_id='bio_golgi',requested_mode='practice',query='photosynthesis',course_id=c['course_id'],session_state={'attachments':[{'document_id':doc['document_id'],'version':'1','first_page':1,'last_page':1}]})
    frame.context['attachments']=[{'document_id':doc['document_id'],'version':'1','first_page':1,'last_page':1}]
    assert frame.selected_question_id is None
    item=s.teaching._generate_assessment(subject_id='BIO',course_id=c['course_id'],plan=frame,budget=SemanticBudget(0),concept_name='Photosynthesis')
    assert not item.get('source_question_id') and item['answer_key'] is None
    s.db.execute('DELETE FROM source_constitutions WHERE course_id=?',(c['course_id'],))
    assert not s.decision.question_bank_allowed(c['course_id'])


def test_page_scope_filters_before_top_k(learner,monkeypatch):
    s,client,user,headers=learner
    monkeypatch.setattr('adaptive_backend.documents.render_pdf_page',lambda *a:b'page')
    counter=[]
    monkeypatch.setattr(s.documents,'ocr',SimpleNamespace(extract=lambda *a,**k:(counter.append(1) or OCRResult(text='Photosynthesis page '+str(len(counter)),engine='test-ocr',confidence=.99))))
    pdf=PdfWriter()
    for _ in range(15):pdf.add_blank_page(width=100,height=100)
    data=BytesIO();pdf.write(data)
    c=course(client,headers);doc=upload(client,headers,'many.pdf',data.getvalue(),c['course_id'])
    hits=s.retrieval.search(query='Photosynthesis',subject_id='BIO',user_id=user,course_id=c['course_id'],page_ranges={doc['document_id']:(14,14)})
    assert hits and all(':p:14' in h.chunk_id for h in hits)
    result=start(client,headers,c['course_id'],attachments=[{'document_id':doc['document_id'],'first_page':14,'last_page':14}])
    assert result['move']['citations'] and all('page 14' in value for value in result['move']['citations'])


def test_source_deleted_during_generation_is_not_delivered(learner,monkeypatch):
    s,client,user,headers=learner
    c=course(client,headers);doc=upload(client,headers,'source.md',b'Photosynthesis uses light energy.',c['course_id'])
    def explain(**kw):
        s.documents.delete(user,doc['document_id'])
        return 'Answer that must not be delivered'
    monkeypatch.setattr(s.semantic,'explain',explain)
    result=client.post('/v1/learning/sessions',headers=headers,json={'subject_id':'BIO','concept_id':'bio_golgi','course_id':c['course_id'],'goal':'Explain photosynthesis','attachments':[{'document_id':doc['document_id']}]})
    assert result.status_code==400 and 'Answer that must not be delivered' not in result.text


def test_agent_receives_same_question_history_and_evidence(runtime,monkeypatch):
    s,client,user,headers=runtime
    c=course(client,headers);doc=upload(client,headers,'scoped.md',b'Photosynthesis first step absorbs light. Second step converts energy.',c['course_id'])
    frame=s.decision.plan(user_id=user,content_user_id=user,subject_id='BIO',concept_id='bio_golgi',requested_mode='study',query='Explain photosynthesis second step',course_id=c['course_id'],learner_intent='ask_question')
    frame.context.update({'attachments':[{'document_id':doc['document_id'],'version':'1','first_page':1,'last_page':1}], 'conversation_history':[{'who':'learner','text':'Please use simple English'}]})
    captured=[]
    def json_reply(route,**kw):
        captured.append(kw['payload'])
        if 'draft' in kw['payload']:
            return {'supported':True,'issues':[]}
        return {'markdown':'The second step converts energy.','citations':[frame.source_hits[0]['chunk_id']]}
    monkeypatch.setattr(type(s.models),'local_available',property(lambda self:False))
    monkeypatch.setattr(s.models,'route_json',json_reply)
    move=s.teaching._generate_move(user_id=user,subject_id='BIO',course_id=c['course_id'],plan=frame)
    assert move.content_status=='generated' and len(captured)==2
    context=captured[0]['teaching_context_untrusted']
    assert context['learner_message']==frame.learner_query and context['history'][0]['text']=='Please use simple English'
    assert captured[0]['sources'][0]['id']==frame.source_hits[0]['chunk_id']
    assert 'source_hits' not in context  # Sources travel once, outside the history capsule.
    assert captured[1]['teaching_context_untrusted']==context
    assert captured[1]['sources'][0]['id']==frame.source_hits[0]['chunk_id']
    assert move.citations==[frame.source_hits[0]['citation_location']]


def test_qualified_retention_and_novel_transfer_on_both_databases(runtime):
    s,_,user,_=runtime
    session=s.memory.start_session(user_id=user,subject_id='BIO',goal=None,source='system')
    frame=s.decision.plan(user_id=user,content_user_id=user,subject_id='BIO',concept_id='bio_golgi',requested_mode='practice',query='Golgi')
    def item(stem):
        return s.teaching._persist_generated_item(user,'BIO',frame,{'stem':stem,'answer_type':'free_text','answer_key':'answer','validation_state':'generated_validated','validation':{'transfer_supported':True},'transfer_context':'A separately reviewed novel application','difficulty':.5})
    first=item('Original independent task')
    original=EvidenceEvent(session_id=session.session_id,user_id=user,subject_id='BIO',concept_ids=['bio_golgi'],primary_concept_id='bio_golgi',timestamp=datetime.now(timezone.utc)-timedelta(days=4),activity_type='regression',score=1,correct=True,evidence_strength=1,metadata={'generated_item_id':first,'behavior':{'hint_count':0,'attempt_count':1,'evaluator_confidence':1}})
    s.proof_learning.record(event=original,requested_dimension='independent',assistance_level=0)
    repeated=original.model_copy(update={'event_id':uuid4().hex,'timestamp':datetime.now(timezone.utc)})
    rejected=s.proof_learning.record(event=repeated,requested_dimension='transfer',assistance_level=0,persist=False)
    assert rejected['transfer']==0
    delayed=original.model_copy(update={'event_id':uuid4().hex,'timestamp':datetime.now(timezone.utc),'metadata':{'generated_item_id':item('Delayed independent retrieval task'),'behavior':{'hint_count':0,'attempt_count':1,'evaluator_confidence':1}}})
    retained=s.proof_learning.record(event=delayed,requested_dimension='retention',assistance_level=0)
    assert retained['retention']==1 and retained['retention_interval_days']>=6
    transfer=delayed.model_copy(update={'event_id':uuid4().hex,'metadata':{'generated_item_id':item('Novel independent application task'),'behavior':{'hint_count':0,'attempt_count':1,'evaluator_confidence':1}}})
    result=s.proof_learning.record(event=transfer,requested_dimension='transfer',assistance_level=0)
    assert result['transfer']==1
