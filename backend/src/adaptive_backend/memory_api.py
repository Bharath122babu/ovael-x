"""Authenticated Markdown memory and specialist-job endpoints."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .access import ScopeDenied, require_scope
from .api_v1 import principal
from .markdown_memory import MemoryConflict

router=APIRouter(prefix='/v1')


class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')


class MemoryScope(Strict):
    subject_id: str=Field(min_length=1,max_length=200)
    course_id: str | None=Field(default=None,max_length=200)


class NoteCreate(MemoryScope):
    title: str=Field(min_length=1,max_length=120)
    markdown: str=Field(min_length=1,max_length=48000)


class NoteEdit(Strict):
    markdown: str=Field(min_length=1,max_length=48000)
    expected_revision: int=Field(ge=1)


class AgentCreate(MemoryScope):
    objective: str=Field(min_length=1,max_length=1000)
    idempotency_key: str=Field(min_length=8,max_length=128)
    role: Literal['teaching','assessment_draft','material']='teaching'


def call(operation):
    try:
        return operation()
    except MemoryConflict as exc:
        raise HTTPException(status_code=409,detail=str(exc)) from exc
    except ScopeDenied as exc:
        raise HTTPException(status_code=403,detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400,detail=str(exc)) from exc


@router.get('/capabilities')
def capabilities(request: Request):
    p=principal(request)
    s=request.app.state.services
    persistent=s.settings.memory_mode=='server' and s.memory.personalization_enabled(p.user_id)
    return {'persistent_memory':persistent and s.settings.markdown_memory_enabled,
        'memory_mode':s.settings.memory_mode,'graph_enabled':s.settings.graph_memory_enabled,
        'agents_enabled':persistent and s.settings.agent_execution_enabled,
        'models_configured':s.models.local_available or s.models.tutor_available,
        'database':s.db.dialect}


@router.get('/memory/documents')
def documents(request: Request,subject_id: str=Query(max_length=200),course_id: str | None=None,q: str=Query(default='',max_length=300)):
    p=principal(request)
    return call(lambda:request.app.state.services.markdown.list(user_id=p.user_id,subject_id=subject_id,course_id=course_id,query=q))


@router.post('/memory/notes',status_code=201)
def create_note(payload: NoteCreate,request: Request):
    p=principal(request)
    return call(lambda:request.app.state.services.markdown.create_note(user_id=p.user_id,**payload.model_dump()))


@router.get('/memory/documents/{document_id}')
def read_document(document_id: str,request: Request):
    p=principal(request)
    return call(lambda:request.app.state.services.markdown.read(user_id=p.user_id,document_id=document_id))


@router.get('/memory/documents/{document_id}/export')
def export_document(document_id: str,request: Request):
    p=principal(request)
    value=call(lambda:request.app.state.services.markdown.read(user_id=p.user_id,document_id=document_id))
    return Response(value['markdown'],media_type='text/markdown; charset=utf-8',headers={
        'Content-Disposition':'attachment; filename="memory.md"','Cache-Control':'no-store',
        'X-Content-Type-Options':'nosniff'})


@router.put('/memory/notes/{document_id}')
def update_note(document_id: str,payload: NoteEdit,request: Request):
    p=principal(request)
    return call(lambda:request.app.state.services.markdown.edit_note(user_id=p.user_id,document_id=document_id,**payload.model_dump()))


@router.delete('/memory/notes/{document_id}')
def delete_note(document_id: str,request: Request,expected_revision: int=Query(ge=1)):
    p=principal(request)
    call(lambda:request.app.state.services.markdown.delete_note(user_id=p.user_id,document_id=document_id,expected_revision=expected_revision))
    return {'deleted':True,'physical_erasure':'queued'}


@router.post('/memory/refresh',status_code=202)
def refresh_memory(payload: MemoryScope,request: Request):
    p=principal(request)
    s=request.app.state.services
    def operation():
        s.markdown.require(p.user_id,payload.subject_id,payload.course_id)
        job=s.markdown.schedule(user_id=p.user_id,subject_id=payload.subject_id,course_id=payload.course_id)
        return {'job_id':job['job_id'],'status':job['status']}
    return call(operation)


@router.post('/agents/jobs',status_code=202)
def create_agent_job(payload: AgentCreate,request: Request):
    p=principal(request)
    job=call(lambda:request.app.state.services.harness.runtime.submit(user_id=p.user_id,subject_id=payload.subject_id,
        course_id=payload.course_id,objective=payload.objective,key=payload.idempotency_key,role=payload.role))
    return {'job_id':job['job_id'],'status':job['status']}


@router.get('/work/{job_id}')
def job_status(job_id: str,request: Request):
    p=principal(request)
    s=request.app.state.services
    def operation():
        job=s.work.get(user_id=p.user_id,job_id=job_id)
        if job['kind']=='document.ingest':
            record=s.db.fetchone('SELECT payload_json FROM durable_jobs WHERE job_id=?',(job_id,))
            document_id=s.db.loads(record['payload_json'],{}).get('document_id')
            s.documents.get(p.user_id,document_id)
        elif job['kind']!='memory.purge':
            s.markdown.require(p.user_id,job['subject_id'],job['course_id'] or None)
        return job
    return call(operation)


@router.delete('/work/{job_id}')
def cancel_job(job_id: str,request: Request):
    p=principal(request)
    s=request.app.state.services
    def operation():
        with s.db.transaction():
            job=s.db.fetchone('SELECT * FROM durable_jobs WHERE job_id=? AND user_id=?',(job_id,p.user_id))
            if not job:
                raise ValueError('Unknown job')
            if job['kind']=='memory.purge':
                raise ScopeDenied('Erasure jobs cannot be cancelled')
            if job['kind']=='document.ingest':
                document_id=s.db.loads(job['payload_json'],{}).get('document_id')
                s.documents.get(p.user_id,document_id)
            else:
                require_scope(s.db,p.user_id,job['subject_id'],job['course_id'] or None)
            cancelled=s.work.cancel(user_id=p.user_id,job_id=job_id)
            root=s.db.loads(job['payload_json'],{}).get('root_id')
            if cancelled and root:
                s.db.execute('UPDATE inference_roots SET cancelled=1 WHERE root_id=? AND user_id=?',(root,p.user_id))
                s.db.execute("UPDATE agent_tasks SET status='cancelled',artifact_json=NULL WHERE root_id=? AND user_id=?",(root,p.user_id))
            return {'cancelled':cancelled}
    return call(operation)
