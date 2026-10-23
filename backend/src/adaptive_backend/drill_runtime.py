"""Bounded practice scheduling and independent verification orchestration.

Does NOT grade, generate item keys, or grant mastery. Only vetted bank items can
be selected. An existing, evaluated learning event is required to progress.
"""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from .database import Database
from .evidence_policy import provenance
from .practice_controller import PracticeController


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DrillError(ValueError):
    pass


class DrillCoordinator:
    def __init__(self, db: Database, practice: PracticeController, memory_mode: str = 'local_first'):
        self.db, self.practice = db, practice
        self.memory_mode = memory_mode

    def start(self, *, user_id: str, subject_id: str, concept_id: str,
              learner_intent: str = 'answer', idempotency_key: str | None = None) -> dict[str, Any]:
        if self.memory_mode != 'server':
            raise DrillError('Persistent drill tracking is unavailable in local-first privacy mode')
        row = self.db.fetchone('SELECT subject_id FROM concepts WHERE concept_id=?', (concept_id,))
        if not row or row['subject_id'] != subject_id:
            raise DrillError('Concept not in subject')
        consent = self.db.fetchone('SELECT personalization_enabled FROM privacy_settings WHERE user_id=?', (user_id,))
        if consent and not consent['personalization_enabled']:
            raise DrillError('Persistent practice requires personalization consent')
        if idempotency_key and (len(idempotency_key) > 128 or len(idempotency_key) < 8):
            raise DrillError('Invalid idempotency key')
        with self.db.transaction():
            if idempotency_key:
                existing = self.db.fetchone(
                    'SELECT * FROM harness_drill_runs WHERE user_id=? AND idempotency_key=?',
                    (user_id, idempotency_key))
                if existing:
                    if (existing['subject_id'], existing['concept_id']) != (subject_id, concept_id):
                        raise DrillError('Idempotency key reused for a different drill')
                    return self._public(existing)
            advice = self.practice.advise(user_id=user_id, subject_id=subject_id,
                                          concept_id=concept_id, learner_intent=learner_intent,
                                          diagnosis={})
            # Only human-approved or otherwise explicitly validated bank items.
            # Generated model items without review can NEVER auto-certify mastery.
            items = self.db.fetchall('''SELECT question_id,stem,answer_type,is_diagnostic,metadata_json
                FROM questions WHERE subject_id=? AND primary_concept_id=?
                ORDER BY question_id LIMIT 250''', (subject_id, concept_id))
            previously = self.db.fetchall('''SELECT DISTINCT question_id FROM harness_drill_runs
                 WHERE user_id=? AND subject_id=? AND question_id IS NOT NULL''', (user_id, subject_id))
            seen = {row['question_id'] for row in previously}
            # Also avoid recycling recently attempted questions outside this
            # coordinator. This is a bounded anti-repetition check, not proof
            # of a globally unseen question after unlimited history.
            for prior in self.db.fetchall('''SELECT metadata_json FROM learning_events
                    WHERE user_id=? AND subject_id=? ORDER BY timestamp DESC LIMIT 2000''',
                    (user_id,subject_id)):
                data = self.db.loads(prior['metadata_json'],{})
                if isinstance(data,dict):
                    attempted = data.get('source_question_id') or data.get('generated_item_id')
                    if attempted:
                        seen.add(str(attempted))
            suitable = []
            diagnostic = advice.stage == 'discriminating_probe'
            for item in items:
                meta = self.db.loads(item['metadata_json'], {})
                if not isinstance(meta, dict) or not (
                    meta.get('review_status') == 'approved' or meta.get('validated') is True
                ):
                    continue
                if diagnostic and not item['is_diagnostic']:
                    continue
                if item['question_id'] in seen:
                    continue
                suitable.append(item)
            selected = suitable[0] if suitable else None
            run_id = str(uuid4())
            status = 'awaiting_evaluated_attempt' if selected else 'needs_validated_item'
            # No answer key is ever included in returned artifacts.
            self.db.execute('''INSERT INTO harness_drill_runs(run_id,user_id,subject_id,concept_id,
                        stage,question_id,status,idempotency_key,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)''',
                        (run_id,user_id,subject_id,concept_id,advice.stage,
                         selected['question_id'] if selected else None,status,idempotency_key,_now(),_now()))
            return {'run_id':run_id,'subject_id':subject_id,'concept_id':concept_id,
                    'stage':advice.stage,'rationale':advice.rationale,'status':status,
                    'question': ({'question_id': selected['question_id'],
                                  'stem': selected['stem'], 'answer_type': selected['answer_type'],
                                  'options': self._question_options(selected['question_id'])}
                                 if selected else None),
                    'verification':advice.verification,'evaluated_event_id':None}

    def _public(self, row: Any) -> dict[str, Any]:
        q = self.db.fetchone('SELECT question_id,stem,answer_type FROM questions WHERE question_id=?', (row['question_id'],)) if row['question_id'] else None
        return {'run_id':row['run_id'],'subject_id':row['subject_id'],
                'concept_id':row['concept_id'],'stage':row['stage'], 'status':row['status'],
                'question':(dict(q) | {'options':self._question_options(row['question_id'])} if q else None), 'evaluated_event_id':row['evaluated_event_id']}

    def _question_options(self, question_id: str) -> list[str]:
        row = self.db.fetchone('SELECT metadata_json,answer_key_json FROM questions WHERE question_id=?',(question_id,))
        if not row:
            return []
        meta = self.db.loads(row['metadata_json'],{})
        key = self.db.loads(row['answer_key_json'],{})
        choices = meta.get('options',[]) if isinstance(meta,dict) else []
        if not choices and isinstance(key,dict):
            choices = key.get('options',[])
        return [str(s)[:300] for s in choices[:8]] if isinstance(choices,list) else []

    def get(self, *, user_id: str, run_id: str) -> dict[str, Any]:
        row = self.db.fetchone('SELECT * FROM harness_drill_runs WHERE run_id=? AND user_id=?', (run_id,user_id))
        if not row:
            raise DrillError('Unknown drill')
        return self._public(row)

    def verify(self, *, user_id: str, run_id: str, evaluated_event_id: str) -> dict[str, Any]:
        with self.db.transaction():
            run = self.db.fetchone('SELECT * FROM harness_drill_runs WHERE run_id=? AND user_id=?', (run_id,user_id))
            if not run:
                raise DrillError('Unknown drill')
            if run['evaluated_event_id'] == evaluated_event_id and run['status'].startswith('evaluated_'):
                return self._public(run)
            if run['status'] != 'awaiting_evaluated_attempt' or not run['question_id']:
                raise DrillError('No reviewed practice item awaiting verification')
            event = self.db.fetchone('''SELECT event_id,subject_id,primary_concept_id,correct,score,metadata_json,timestamp
                    FROM learning_events WHERE event_id=? AND user_id=?''', (evaluated_event_id,user_id))
            if not event or event['subject_id'] != run['subject_id'] or event['primary_concept_id'] != run['concept_id']:
                raise DrillError('Evidence does not belong to this learner and concept')
            if event['timestamp'] < run['created_at']:
                raise DrillError('Evidence predates the assigned drill')
            info = provenance(self.db.loads(event['metadata_json'],{}),
                              correct=event['correct'], score=event['score'])
            if not info.evaluated or info.item_id != run['question_id']:
                raise DrillError('An evaluated attempt on the assigned question is required')
            in_use = self.db.fetchone('SELECT run_id FROM harness_drill_runs WHERE evaluated_event_id=?',
                                      (evaluated_event_id,))
            if in_use and in_use['run_id'] != run_id:
                raise DrillError('Evaluated event already attributed to another drill')
            # This records graded conditions only. NO mastery or proof-of-learning write.
            passed = event['correct'] == 1 and (event['score'] is None or float(event['score']) >= 0.5)
            status = 'evaluated_' + info.independence + ('_correct' if passed else '_incorrect')
            self.db.execute('''UPDATE harness_drill_runs SET evaluated_event_id=?,
                 status=?,updated_at=? WHERE run_id=?''', (evaluated_event_id,status,_now(),run_id))
            return self.get(user_id=user_id, run_id=run_id)

    def configure_evaluation(self, *, evaluator, curator, proof, memory) -> None:
        """Attach existing single-writer and assessment services after app initialization."""
        self.evaluator, self.curator, self.proof, self.memory = evaluator, curator, proof, memory

    def submit_answer(self, *, user_id: str, run_id: str, text: str = '',
                      selected_option: int | None = None, numeric_value: float | None = None) -> dict[str, Any]:
        """Evaluate a reviewed drill item and transactionally commit exactly once.

        Model-generated or ambiguous free-text items abstain when the existing
        validator cannot grade without semantic inference. This does not prove
        the learner avoided assistance outside this interface.
        """
        if self.memory_mode != 'server':
            raise DrillError('Drill submission requires explicitly enabled server memory')
        from .assessment_evidence import AnswerSubmission, EvidencePart
        from .harness.budget import SemanticBudget
        from .schemas import EvidenceEvent
        with self.memory.write_lock, self.db.transaction():
            run = self.db.fetchone('SELECT * FROM harness_drill_runs WHERE run_id=? AND user_id=?',
                                   (run_id,user_id))
            if not run:
                raise DrillError('Drill not found')
            if run['status'].startswith('evaluated_') and run['evaluated_event_id']:
                return {'run':self._public(run),'status':'already_evaluated',
                        'event_id':run['evaluated_event_id'],'replayed':True}
            if run['status'] != 'awaiting_evaluated_attempt' or not run['question_id']:
                raise DrillError('A reviewed item must be assigned before submission')
            if not self.memory.personalization_enabled(user_id):
                raise DrillError('Personalization consent is required to store evaluated attempts')
            item = self.db.fetchone('''SELECT * FROM questions
                    WHERE question_id=? AND subject_id=? AND primary_concept_id=?''',
                    (run['question_id'],run['subject_id'],run['concept_id']))
            if not item:
                raise DrillError('The assigned question was removed or changed')
            metadata = self.db.loads(item['metadata_json'],{})
            if not isinstance(metadata,dict) or not (
                  metadata.get('review_status')=='approved' or metadata.get('validated') is True):
                raise DrillError('Question is no longer approved')
            key = self.db.loads(item['answer_key_json'],None)
            kind = str(item['answer_type'])
            if kind == 'short':
                kind = 'free_text'
            # Only first-party deterministic rubrics here; no model calls or
            # unreviewed AI judgment may write an evidence event.
            if kind not in {'mcq','boolean','numeric','free_text'}:
                return {'run':self._public(run),'status':'needs_review',
                        'reason':'No safe automatic evaluator for this answer format'}
            if kind == 'mcq' and isinstance(key,dict):
                key = key.get('correct_index',key.get('answer'))
            part = EvidencePart(modality=('choice' if kind=='mcq' else ('numeric' if kind=='numeric' else 'text')),
                    text=text[:20000],selected_option=selected_option,numeric_value=numeric_value)
            evaluation = self.evaluator.evaluate(
                    {'answer_type':kind,'answer_key':key},AnswerSubmission(parts=[part]),
                    budget=SemanticBudget(0))
            if evaluation.status != 'graded' or evaluation.score is None or evaluation.correct is None:
                return {'run':self._public(run),'status':'needs_review',
                        'reason':evaluation.needs_review_reason or 'Evaluation is uncertain'}
            # Grading, BKT/IRT, proof and drill run all commit together.
            session = self.memory.start_session(user_id=user_id,subject_id=run['subject_id'],
                    goal='harness_drill:'+run_id,source='system')
            eid = str(uuid4())
            independent_stage = run['stage'] in {'independent_drill','transfer','discriminating_probe','baseline'}
            event = EvidenceEvent(event_id=eid,session_id=session.session_id,
                user_id=user_id,subject_id=run['subject_id'],concept_ids=[run['concept_id']],
                primary_concept_id=run['concept_id'],activity_type='vetted_harness_drill',
                input_mode='text',correct=evaluation.correct,score=evaluation.score,
                evidence_strength=float(evaluation.confidence),
                # Raw answer never belongs in the summary or agent traces.
                response_text=None,metadata={
                  'source_question_id':run['question_id'],
                  'hint_count':0,'attempt_count':1,'assisted':not independent_stage,
                  'behavior':{'hint_count':0,'attempt_count':1,'evaluator_confidence':evaluation.confidence},
                  'assessment_evaluation':evaluation.public_dict(),
                  'verified_question_review':True,
                  'recorded_assistance_condition':'no_hints_in_this_interface',
                })
            self.curator.record(event)
            dimension = 'transfer' if run['stage']=='transfer' else (
                       'diagnostic' if run['stage']=='discriminating_probe' else
                       ('independent' if independent_stage else 'acquisition'))
            self.proof.record(event=event,requested_dimension=dimension,
                              assistance_level=0 if independent_stage else 3)
            status = 'evaluated_'+('independent' if independent_stage else 'assisted')+'_'+('correct' if evaluation.correct else 'incorrect')
            self.db.execute('''UPDATE harness_drill_runs SET evaluated_event_id=?,status=?,updated_at=?
                               WHERE run_id=? AND status='awaiting_evaluated_attempt' ''',
                            (eid,status,_now(),run_id))
            # Complete the temporary session within the same transaction.
            self.memory.complete_session(session.session_id)
            return {'run':self.get(user_id=user_id,run_id=run_id),
                    'status':status,'event_id':eid,'replayed':False,
                    'evaluation':evaluation.public_dict(),
                    'note':'Observed correct/incorrect response, not proof of outside-AI abstention'}
