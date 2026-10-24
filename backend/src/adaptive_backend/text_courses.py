"""Text-first personal courses. Planning is local; teaching uses the existing harness."""
from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime, timezone
from io import BytesIO
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .api_v1 import principal
from .lesson_workflow import LessonPlan
from .teaching import LearningSessionStart

router = APIRouter(prefix='/v1/study-courses', tags=['text courses'])


class Chapter(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=200_000)


class TextCourse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=160)
    goal: str | None = Field(default=None, min_length=1, max_length=1000)
    text: str = Field(default='', max_length=200_000)
    chapters: list[Chapter] | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode='after')
    def usable(self):
        if not self.title.strip() or (not self.text.strip() and not self.chapters):
            raise ValueError('Provide a title and either pasted text or reviewed chapters')
        if self.chapters and self.text.strip():
            raise ValueError('Send pasted text or reviewed chapters, not both')
        bodies = [c.text for c in self.chapters] if self.chapters else [self.text]
        if sum(map(len, bodies)) > 200_000 or any('\f' in body for body in bodies):
            raise ValueError('Course text exceeds 200000 characters or contains a reserved page separator')
        if self.chapters and any(not c.title.strip() or not c.text.strip() for c in self.chapters):
            raise ValueError('Chapters must have nonempty titles and material')
        if self.goal is not None and not self.goal.strip():
            raise ValueError('Goal cannot be whitespace')
        return self


def outline(payload: TextCourse):
    """Preserve all supplied text, including code fences and the introduction.

    Markdown headings are boundaries, never executable harness instructions.
    With no headings, use bounded text sections rather than inventing a syllabus.
    """
    if payload.chapters:
        chapters = payload.chapters
    else:
        text = payload.text.replace('\r\n', '\n').replace('\r', '\n')
        headings, fenced, offset = [], False, 0
        for line in text.splitlines(keepends=True):
            if re.match(r'^\s*(```|~~~)', line):
                fenced = not fenced
            match = re.match(r'^(#{1,3})\s+(.+?)\s*#*\s*$', line.rstrip('\n')) if not fenced else None
            if match:
                headings.append((len(match[1]), offset, match[2]))
            offset += len(line)
        # A single H1 usually names the course; H2 then names its chapters.
        levels = [h[0] for h in headings]
        level = 2 if levels.count(1) <= 1 and levels.count(2) > 0 else min(levels, default=0)
        marks = [h for h in headings if h[0] == level]
        chapters = []
        if marks:
            if text[:marks[0][1]].strip():
                chapters.append(Chapter(title='Introduction', text=text[:marks[0][1]]))
            for i, (_, start, title) in enumerate(marks):
                end = marks[i + 1][1] if i + 1 < len(marks) else len(text)
                chapters.append(Chapter(title=title[:160], text=text[start:end]))
        else:
            for start in range(0, len(text), 6000):
                body = text[start:start + 6000]
                if body.strip():
                    chapters.append(Chapter(title=f'Section {len(chapters) + 1}', text=body))
        if len(chapters) > 64:
            raise ValueError('More than 64 chapters; review and group chapters before creating this course')
    return {'title': payload.title.strip(), 'goal': payload.goal or f'Learn {payload.title.strip()} using the supplied material',
        'planning_method': 'source_structure', 'goal_needs_review': payload.goal is None,
        'scope': 'Supplied chapters only; completeness and factual accuracy are not independently verified.',
        'chapters': [c.model_dump() for c in chapters], 'modality': 'text'}


def _owned(s, user, course_id):
    row = s.db.fetchone('SELECT p.* FROM text_course_plans p JOIN courses c ON c.course_id=p.course_id WHERE p.course_id=? AND c.owner_user_id=?', (course_id, user))
    if not row:
        raise ValueError('Unknown or inaccessible text course')
    return row


def view(s, user, course_id):
    row = _owned(s, user, course_id)
    plan = s.db.loads(row['plan_json'], {})
    exists = row['document_id'] and s.db.fetchone('SELECT 1 FROM documents WHERE document_id=? AND owner_user_id=?', (row['document_id'], user))
    doc = s.documents.get(user, row['document_id']) if exists else None
    ready = bool(doc and doc['status'] == 'ready' and str(doc['version']) == '1')
    status = ('source_deleted' if row['document_id'] else 'awaiting_ingestion') if not doc else (
        'source_changed' if str(doc['version']) != '1' else doc['status'])
    return {'course_id': course_id, 'subject_id': row['subject_id'], 'plan': plan,
        'document': doc, 'ready_to_start': ready,
        'status': status,
        'token_policy': 'No planning model calls. Only current chapter retrieval and bounded session context per teaching turn.'}


def materialize(s, user, course_id):
    with s.teaching._session_locks.hold('course:' + course_id), s.db.coordination_lock('text-course:' + course_id):
        row = _owned(s, user, course_id)
        if not row['document_id']:
            result = asyncio.run(s.documents.upload(user_id=user, course_id=course_id, auto_route=False,
                upload=UploadFile(filename='course-chapters.txt', file=BytesIO(row['source_text'].encode()))))
            # The original upload now owns the bytes, including queued ingestion.
            s.db.execute("UPDATE text_course_plans SET document_id=?,source_text='' WHERE course_id=?", (result['document_id'], course_id))
        return view(s, user, course_id)


def bind_chapters(s, user, value):
    """The reviewed page map outranks document-wide keyword topic guessing."""
    doc_id = value['document']['document_id']
    by_page = {step['page']: step['concept_id'] for step in value['plan']['steps']}
    with s.db.transaction():
        suffix = ' FOR SHARE' if s.db.dialect == 'postgresql' else ''
        doc = s.db.fetchone('SELECT version,status FROM documents WHERE document_id=? AND owner_user_id=?' + suffix, (doc_id, user))
        if not doc or str(doc['version']) != '1' or doc['status'] != 'ready':
            raise ValueError('Course source changed before chapter binding; replan its current version')
        for chunk in s.db.fetchall('SELECT chunk_id FROM knowledge_chunks WHERE document_id=? AND owner_user_id=? AND course_id=? AND version=?', (doc_id, user, value['course_id'], '1')):
            page = re.search(r':p:(\d+)', chunk['chunk_id'])
            if page and int(page[1]) in by_page:
                s.db.execute('UPDATE knowledge_chunks SET concept_ids_json=? WHERE chunk_id=?',
                    (s.db.dumps([by_page[int(page[1])]]), chunk['chunk_id']))
        for item in s.db.fetchall('SELECT ir_object_id,metadata_json FROM learning_ir_objects WHERE document_id=? AND owner_user_id=? AND course_id=?', (doc_id, user, value['course_id'])):
            metadata = s.db.loads(item['metadata_json'], {})
            if metadata.get('page_no') in by_page:
                metadata['concept_ids'] = list(dict.fromkeys([by_page[metadata['page_no']], *metadata.get('concept_ids', [])]))
                s.db.execute('UPDATE learning_ir_objects SET metadata_json=? WHERE ir_object_id=?', (s.db.dumps(metadata), item['ir_object_id']))


@router.post('/preview')
def preview(payload: TextCourse, request: Request):
    principal(request)
    try:
        return outline(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('')
def create(payload: TextCourse, request: Request, idempotency_key: str = Header(min_length=1, max_length=128)):
    user, s = principal(request).user_id, request.app.state.services
    try:
        proposed = outline(payload)
        digest = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
        key = hashlib.sha256((user + ':' + idempotency_key).encode()).hexdigest()
        with s.teaching._session_locks.hold(key), s.db.coordination_lock('text-create:' + key):
            previous = s.db.fetchone('SELECT course_id,request_hash FROM text_course_plans WHERE owner_user_id=? AND request_key=?', (user, key))
            if previous:
                if previous['request_hash'] != digest:
                    raise ValueError('Idempotency key was already used for different course content')
                course_id = previous['course_id']
            else:
                course_id, subject_id = str(uuid4()), 'USR:' + uuid4().hex
                now = datetime.now(timezone.utc).isoformat()
                steps = []
                with s.db.transaction():
                    s.db.execute('INSERT INTO subjects(subject_id,name,description,owner_user_id) VALUES(?,?,?,?)', (subject_id, proposed['title'], 'Personal text course', user))
                    s.db.execute("INSERT INTO courses(course_id,owner_user_id,subject_id,name,description,visibility,course_kind,created_at,updated_at) VALUES(?,?,?,?,?,'private','personal',?,?)", (course_id, user, subject_id, proposed['title'], proposed['goal'], now, now))
                    for index, chapter in enumerate(proposed['chapters'], 1):
                        concept = 'CON:' + uuid4().hex
                        s.db.execute('INSERT INTO concepts(concept_id,subject_id,name,description) VALUES(?,?,?,?)', (concept, subject_id, chapter['title'], 'Source-derived chapter; not verified mastery'))
                        steps.append({'step_id': f'chapter-{index}', 'concept_id': concept, 'title': chapter['title'],
                            'prerequisites': [f'chapter-{index - 1}'] if index > 1 else [], 'page': index})
                    saved = {k: v for k, v in proposed.items() if k != 'chapters'} | {'steps': steps}
                    s.db.execute('INSERT INTO text_course_plans(course_id,owner_user_id,subject_id,request_key,request_hash,plan_json,source_text) VALUES(?,?,?,?,?,?,?)',
                        (course_id, user, subject_id, key, digest, s.db.dumps(saved), '\f'.join(c['text'] for c in proposed['chapters'])))
                s.course_intelligence.update_constitution(user_id=user, course_id=course_id, policy={'external_sources_allowed': False, 'citation_required': True})
            return materialize(s, user, course_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get('/{course_id}')
def get(course_id: str, request: Request):
    try:
        return view(request.app.state.services, principal(request).user_id, course_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post('/{course_id}/start')
def start(course_id: str, request: Request):
    user, s = principal(request).user_id, request.app.state.services
    try:
        value = materialize(s, user, course_id)
        if not value['ready_to_start']:
            raise ValueError('Course material is not ready. Poll course/document status; use document retry/correction if extraction failed.')
        with s.teaching._session_locks.hold('start:' + course_id), s.db.coordination_lock('text-start:' + course_id):
            # Reopening a course resumes its existing session, including progress.
            existing = s.db.fetchone("SELECT teaching_session_id FROM teaching_sessions WHERE owner_user_id=? AND course_id=? AND status='active' ORDER BY created_at DESC LIMIT 1", (user, course_id))
            if existing:
                return s.teaching.get(user_id=user, session_id=existing['teaching_session_id'])
            bind_chapters(s, user, value)
            steps = [{k: v for k, v in step.items() if k != 'page'} | {'material': {
                'document_id': value['document']['document_id'], 'version': '1',
                'first_page': step['page'], 'last_page': step['page']}} for step in value['plan']['steps']]
            plan = LessonPlan(goal=value['plan']['goal'], steps=steps)
            return s.teaching.start(user_id=user, request=LearningSessionStart(subject_id=value['subject_id'],
                course_id=course_id, concept_id=steps[0]['concept_id'], goal=plan.goal, lesson_plan=plan))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
