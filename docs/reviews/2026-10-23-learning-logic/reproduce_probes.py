"""Synthetic audit only: temporary database, no provider/network calls."""
import io
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from PIL import Image
from adaptive_backend.app import create_app
from adaptive_backend.config import Settings
from adaptive_backend.harness.budget import SemanticBudget
from adaptive_backend.schemas import EvidenceEvent


def run():
    results = {}
    with tempfile.TemporaryDirectory(prefix="ovael-learning-audit-") as tmp:
        root = Path(tmp)
        settings = Settings(db_path=root / "audit.db", storage_dir=root / "uploads",
                            memory_dir=root / "memory", tutor_url=None, tutor_model=None,
                            tutor_api_key=None, local_model_url=None, local_model_name='audit',
                            local_model_api_key=None, supervisor_url=None, supervisor_model=None,
                            supervisor_api_key=None, allow_local_code_execution=False,
                            external_sandbox_url=None, whisper_cpp_bin=None, whisper_cpp_model=None,
                            stt_url=None, stt_model=None, tts_url=None, tts_model=None,
                            request_timeout_seconds=10, memory_compaction_session_threshold=10,
                            adaptive_target_success=.65, adaptive_micro_stage_size=3,
                            adaptive_max_difficulty_step=.08, debug=True)
        app = create_app(settings)
        with TestClient(app) as client:
            token = client.post('/v1/auth/register', json={
                'username': 'learningaudit', 'password': 'synthetic only password 12345'
            }).json()['access_token']
            headers = {'Authorization': 'Bearer ' + token}
            s = app.state.services
            course = client.post('/v1/courses', headers=headers, json={
                'name': 'Audit Biology', 'subject_id': 'BIO', 'course_kind': 'personal'
            }).json()

            def upload(name, data, mime):
                r = client.post('/v1/documents/upload', params={'course_id': course['course_id']},
                                headers=headers, files={'file': (name, data, mime)})
                assert r.status_code == 200, r.text
                return r.json()

            marker = 'TAILMARKERZEBRA'
            long_text = 'Photosynthesis energy in chloroplasts.\n' * 3000 + marker
            doc = upload('long-note.md', long_text.encode(), 'text/markdown')
            page = s.db.fetchone('SELECT extracted_text FROM document_pages WHERE document_id=?', (doc['document_id'],))
            chunks = s.db.fetchall('SELECT content FROM knowledge_chunks WHERE document_id=?', (doc['document_id'],))
            results['long_note'] = dict(status=doc['status'], source_chars=len(page['extracted_text']),
                indexed_chars=sum(len(r['content']) for r in chunks), marker_in_source=marker in page['extracted_text'],
                marker_in_index=any(marker in r['content'] for r in chunks))

            word = Document()
            word.add_paragraph('Photosynthesis in a biology textbook.')
            word.add_table(rows=1, cols=1).cell(0, 0).text = 'TABLEMARKEROTTER'
            stream = io.BytesIO(); word.save(stream)
            doc = upload('table.docx', stream.getvalue(), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            text = s.db.fetchone('SELECT extracted_text FROM document_pages WHERE document_id=?', (doc['document_id'],))['extracted_text']
            results['docx_table'] = dict(status=doc['status'], paragraph_present='Photosynthesis' in text,
                                         table_present='TABLEMARKEROTTER' in text)

            calls = []
            def fake_ocr(data, language='eng', **kw):
                calls.append(language)
                return SimpleNamespace(text='Photosynthesis page OCR result', engine='audit-fake', confidence=.01)
            s.documents.ocr = SimpleNamespace(extract=fake_ocr)
            writer = PdfWriter()
            for _ in range(31): writer.add_blank_page(width=300, height=400)
            stream = io.BytesIO(); writer.write(stream)
            with patch('adaptive_backend.documents.render_pdf_page', return_value=b'audit image'):
                doc = upload('31-page-scan.pdf', stream.getvalue(), 'application/pdf')
            queued = s.db.fetchall("SELECT kind,status FROM jobs WHERE resource_id=?", (doc['document_id'],))
            results['scan_continuation'] = dict(status=doc['status'], ocr_calls=len(calls),
                readable_pages=s.db.fetchone("SELECT count(*) AS n FROM document_pages WHERE document_id=? AND extracted_text<>''", (doc['document_id'],))['n'],
                legacy_jobs=[dict(r) for r in queued],
                durable_jobs=s.db.fetchone("SELECT count(*) AS n FROM durable_jobs WHERE kind='ocr_page_range'")['n'])

            stream = io.BytesIO(); Image.new('RGB', (30, 30), 'white').save(stream, format='PNG')
            doc = upload('low-confidence.png', stream.getvalue(), 'image/png')
            row = s.db.fetchone('SELECT provenance_json FROM document_pages WHERE document_id=?', (doc['document_id'],))
            results['low_confidence_material'] = dict(supplied_confidence=.01, status=doc['status'],
                                                       provenance=json.loads(row['provenance_json']))

            marker = 'PASSAGEMARKERFALCON'
            doc = upload('relevant-passage.md', ('Photosynthesis introduction. ' * 150 + marker).encode(), 'text/markdown')
            uid = s.db.fetchone('SELECT owner_user_id FROM documents WHERE document_id=?', (doc['document_id'],))['owner_user_id']
            concept_id = s.db.fetchone("SELECT concept_id FROM concepts WHERE subject_id='BIO' ORDER BY concept_id LIMIT 1")['concept_id']
            frame = s.teaching.decision.plan(user_id=uid, content_user_id=uid, subject_id='BIO',
                concept_id=concept_id, requested_mode='study', query=marker, course_id=course['course_id'], learner_intent='need_explanation')
            captured = {}
            def chat(*args, **kw):
                captured.update(json.loads(kw['user']))
                return SimpleNamespace(text='Audit stub')
            s.teaching.semantic.models = SimpleNamespace(local_available=False, tutor_available=True, route_chat=chat)
            s.teaching._generate_explanation(frame, SemanticBudget(1), 'Photosynthesis', subject_id='BIO', course_id=course['course_id'])
            results['passage_context'] = dict(marker_in_retrieved_hits=any(marker in h['content'] for h in frame.source_hits),
                marker_in_model_excerpt=marker in captured.get('trusted_source_excerpt', ''), payload_keys=sorted(captured))

            agent_args = {}
            def agent_run(**kw):
                agent_args.update(kw)
                return {'markdown': 'Audit stub', 'status': 'reviewed_proposal'}
            with patch.object(s.teaching, 'memory_mode', 'server'), patch.object(
                s.teaching.memory, 'personalization_enabled', return_value=True), patch.object(
                s.teaching.harness, 'runtime', SimpleNamespace(settings=SimpleNamespace(agent_execution_enabled=True), run=agent_run)):
                s.teaching._run_specialist(role='teaching', user_id=uid, subject_id='BIO',
                    course_id=course['course_id'], plan=frame, concept_name='Photosynthesis',
                    budget=SemanticBudget(2), producer=lambda *_: None)
            results['agent_context'] = dict(learner_query=frame.learner_query,
                objective=agent_args['objective'], supplied_argument_names=sorted(agent_args),
                learner_query_forwarded=frame.learner_query in str({k:v for k,v in agent_args.items() if k!='budget'}))

            session = s.memory.start_session(user_id=uid, subject_id='BIO', goal=None, source='system')
            def event(hints=0):
                return EvidenceEvent(session_id=session.session_id, user_id=uid, subject_id='BIO',
                    concept_ids=[concept_id], primary_concept_id=concept_id, activity_type='audit',
                    correct=True, score=1., evidence_strength=1.,
                    metadata={'behavior': {'hint_count': hints, 'attempt_count': 1, 'evaluator_confidence': 1.}})
            proof = s.teaching.proof_learning
            duplicate_event = event()
            first = proof.record(event=duplicate_event, requested_dimension='independent', assistance_level=0)
            second = proof.record(event=duplicate_event, requested_dimension='independent', assistance_level=0)
            results['proof_duplicate_service_call'] = dict(first_mass=first['evidence_mass'], replay_mass=second['evidence_mass'],
                caveat='Direct service replay, not an HTTP turn replay; parent HTTP transaction has separate idempotency protection.')
            assisted = proof.record(event=event(2), requested_dimension='retention', assistance_level=4, persist=False)
            results['assisted_retention_service_call'] = dict(retention_mass=assisted['evidence_mass']['retention'],
                retention=assisted['retention'], caveat='Direct service call; retention eligibility is not enforced here.')

            from adaptive_backend.worker import Worker
            with patch.object(s.documents, 'queue_work', s.work):
                doc = upload('background-lesson.txt', b'Photosynthesis converts light energy into chemical energy.', 'text/plain')
            processed = Worker(s).run_once()
            results['background_postprocessing'] = dict(initial_status=doc['status'], worker_processed=processed,
                final_status=s.documents.get(uid, doc['document_id'])['status'],
                source_roles=s.db.fetchone('SELECT count(*) AS n FROM document_source_roles WHERE document_id=?', (doc['document_id'],))['n'],
                learning_objects=s.db.fetchone('SELECT count(*) AS n FROM learning_ir_objects WHERE document_id=?', (doc['document_id'],))['n'])
    return results


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    output = json.dumps(run(), indent=2)
    if args.output:
        args.output.write_text(output + '\n', encoding='utf-8')
    print(output)
