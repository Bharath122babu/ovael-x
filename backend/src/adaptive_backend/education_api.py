"""Backend lesson controls and redacted run status. No frontend dependency."""
from __future__ import annotations

import asyncio
import json
from io import BytesIO
from time import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import PlainTextResponse, StreamingResponse

from .api_v1 import principal
from .learning_transactions import _access
from .lesson_workflow import LessonControl, LessonPlan, control, install

router = APIRouter(prefix='/v1/learning/sessions')


@router.get('/{session_id}/memory')
def chat_memory(session_id: str, request: Request, output: Literal['json', 'markdown'] = 'json'):
    try:
        from .rlm import context, markdown
        s, user, row = _session(request, session_id)
        value = context(s.db, user, row, enabled=s.settings.rlm_enabled)
        if output == 'markdown':
            return PlainTextResponse(markdown(value), media_type='text/markdown', headers={
                'Content-Disposition': 'attachment; filename="session-memory.md"', 'Cache-Control': 'no-store'})
        return {**value, 'markdown': markdown(value)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class NoteAttachment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(ge=1)


@router.post('/{session_id}/notes/{document_id}/attach')
def attach_note(session_id: str, document_id: str, payload: NoteAttachment, request: Request):
    """An explicit independent study-material snapshot, with normal ingestion."""
    try:
        s, user, row = _session(request, session_id)
        note = s.markdown._document(user, document_id)
        if note['revision'] != payload.revision or note['subject_id'] != row['subject_id'] or note['course_id'] not in {'', row['course_id'] or ''}:
            raise ValueError('Note revision is outside this session scope')
        value = s.markdown.read(user_id=user, document_id=document_id)
        if value['revision'] != payload.revision:
            raise ValueError('Note changed before snapshot creation; retry its current revision')
        body = f"# Study note snapshot\n\nOrigin: learner note {document_id}, revision {payload.revision}. Untrusted study material.\n\n{value['markdown']}"
        course = s.db.fetchone('SELECT owner_user_id FROM courses WHERE course_id=?', (row['course_id'],)) if row['course_id'] else None
        target = row['course_id'] if course and course['owner_user_id'] == user else None
        result = asyncio.run(s.documents.upload(user_id=user,
            upload=UploadFile(filename=f'note-{document_id}-r{payload.revision}.md', file=BytesIO(body.encode())),
            course_id=target, auto_route=False))
        if result['status'] in {'ready', 'ready_partial'}:
            if row['course_id'] and target is None:
                s.course_intelligence.link_personal_source(user_id=user, course_id=row['course_id'], document_id=result['document_id'])
            s.teaching.attach(user_id=user, session_id=session_id, append=True, attachments=[
                {'document_id': result['document_id'], 'version': str(result['version'])}])
        return {'document': result, 'attached': result['status'] in {'ready', 'ready_partial'},
            'copy_semantics': 'Independent material snapshot. Editing/deleting the original note does not delete this explicit copy.'}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _session(request, session_id):
    user = principal(request).user_id
    services = request.app.state.services
    row = services.teaching._session(user, session_id)
    _access(services.teaching, user, row)
    return services, user, row


@router.put('/{session_id}/lesson')
def put_lesson(session_id: str, payload: LessonPlan, request: Request):
    try:
        s, user, _ = _session(request, session_id)
        with s.teaching._session_locks.hold(session_id), s.db.transaction():
            _, _, row = _session(request, session_id)
            state = s.db.loads(row['state_json'], {})
            result = install(s, user, row, state, payload)
            s.teaching._save_state(session_id, user, state)
            s.db.execute('UPDATE teaching_sessions SET version=version+1 WHERE teaching_session_id=?', (session_id,))
        return result
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post('/{session_id}/lesson/control')
def lesson_control(session_id: str, payload: LessonControl, request: Request):
    try:
        s, user, _ = _session(request, session_id)
        with s.teaching._session_locks.hold(session_id), s.db.transaction():
            _, _, row = _session(request, session_id)
            if row['pending_turn_id']:
                raise ValueError('A teaching turn is pending')
            state = s.db.loads(row['state_json'], {})
            result = control(state, payload)
            s.teaching._save_state(session_id, user, state)
            s.db.execute('UPDATE teaching_sessions SET version=version+1 WHERE teaching_session_id=?', (session_id,))
        return result
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def status(s, user, session_id, key):
    if not 1 <= len(key) <= 128:
        raise ValueError('Invalid run key')
    row = s.teaching._session(user, session_id)
    _access(s.teaching, user, row)
    root = s.db.fetchone('SELECT * FROM inference_roots WHERE root_id=? AND user_id=?',
        (f'turn:{session_id}:{key}', user))
    turn = s.db.fetchone('SELECT status FROM teaching_turns WHERE teaching_session_id=? AND owner_user_id=? AND idempotency_key=?',
        (session_id, user, key))
    phase = 'waiting'
    if turn and turn['status'] == 'completed':
        phase = 'completed'
    elif root:
        phase = ('cancelled' if root['cancelled'] else 'expired' if root['deadline'] <= time()
                 else 'evidence_committed' if turn else 'running')
    return {'run_key': key, 'status': phase, 'model_calls': root['used_calls'] if root else 0,
        'max_calls': root['max_calls'] if root else 3,
        'evidence_recorded': bool(turn), 'content_available': phase == 'completed',
        'cost_status': 'Unknown/failed provider requests remain reserved'}


@router.get('/{session_id}/runs/{key}')
def run_status(session_id: str, key: str, request: Request):
    try:
        s, user, _ = _session(request, session_id)
        return status(s, user, session_id, key)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete('/{session_id}/runs/{key}')
def cancel_run(session_id: str, key: str, request: Request):
    try:
        s, user, _ = _session(request, session_id)
        with s.db.transaction():
            suffix = ' FOR UPDATE' if s.db.dialect == 'postgresql' else ''
            root_id = f'turn:{session_id}:{key}'
            root = s.db.fetchone('SELECT root_id FROM inference_roots WHERE root_id=? AND user_id=?'+suffix, (root_id, user))
            if not root:
                raise ValueError('Run has not started')
            current = status(s, user, session_id, key)
            if current['status'] == 'completed':
                return current
            s.db.execute('UPDATE inference_roots SET cancelled=1 WHERE root_id=? AND user_id=?', (root_id, user))
            row = s.teaching._session(user, session_id)
            pending = s.db.fetchone('SELECT turn_id FROM teaching_turns WHERE teaching_session_id=? AND idempotency_key=?', (session_id, key))
            if pending and row['pending_turn_id'] == pending['turn_id']:
                s.db.execute("UPDATE teaching_turns SET status='cancelled' WHERE turn_id=? AND status='evidence_committed'", (pending['turn_id'],))
                s.db.execute('UPDATE teaching_sessions SET pending_turn_id=NULL,version=version+1 WHERE teaching_session_id=?', (session_id,))
        return status(s, user, session_id, key)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get('/{session_id}/runs/{key}/events')
async def run_events(session_id: str, key: str, request: Request):
    try:
        s, user, _ = _session(request, session_id)
        status(s, user, session_id, key)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    async def stream():
        previous = None
        for _ in range(25):
            if await request.is_disconnected():
                return
            try:
                if principal(request).user_id != user:
                    raise ValueError('Session principal changed')
                current = status(s, user, session_id, key)
            except (ValueError, HTTPException):
                yield 'event: unavailable\ndata: {}\n\n'
                return
            encoded = json.dumps(current)
            if encoded != previous:
                yield f'event: status\ndata: {encoded}\n\n'
                previous = encoded
            else:
                yield ': heartbeat\n\n'
            if current['status'] in {'completed', 'cancelled', 'expired'}:
                return
            await asyncio.sleep(1)
    return StreamingResponse(stream(), media_type='text/event-stream', headers={
        'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})
