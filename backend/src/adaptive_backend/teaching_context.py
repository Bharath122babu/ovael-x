"""Task context is separate from opt-in durable learner memory."""
from __future__ import annotations

import re
from pydantic import BaseModel, ConfigDict, Field
from .material_content import relevant_span


class Attachment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    document_id: str = Field(min_length=1, max_length=128)
    version: str | None = Field(default=None, max_length=64)
    first_page: int = Field(default=1, ge=1, le=4000)
    last_page: int = Field(default=4000, ge=1, le=4000)


class Exchange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    who: str = Field(pattern='^(learner|ovael)$')
    text: str = Field(max_length=1200)


class TeachingContext(BaseModel):
    model_config = ConfigDict(extra='forbid')
    learner_message: str = Field(max_length=8000)
    goal: str = Field(default='', max_length=1000)
    language: str = 'en'
    interaction: str = 'study'
    history: list[Exchange] = Field(default_factory=list, max_length=6)
    attachments: list[Attachment] = Field(default_factory=list, max_length=20)
    source_hits: list[dict] = Field(default_factory=list, max_length=8)
    teaching_program: dict = Field(default_factory=dict)
    presentation: dict = Field(default_factory=dict)
    evidence_dimension: str = 'acquisition'
    course_policy: dict = Field(default_factory=dict)
    learner_state: dict = Field(default_factory=dict)
    session_capsule: dict = Field(default_factory=dict)
    session_id: str | None = Field(default=None, max_length=128)
    session_memory: dict = Field(default_factory=dict)


def course_policy(db, course_id):
    """Only server-resolved fields enter the prompt; never credentials/free text."""
    if not course_id:
        return {'external_sources_allowed': True, 'scope': 'subject'}
    row = db.fetchone('SELECT policy_json FROM source_constitutions WHERE course_id=?', (course_id,))
    value = db.loads(row['policy_json'], {}) if row else {}
    return {'scope': 'course', **{key: value.get(key) is True for key in (
        'external_sources_allowed', 'teacher_terminology_required')},
        'student_personal_sources_allowed': value.get('student_personal_sources_allowed', True) is True}


def authorized_attachments(db, user_id, course_id, values):
    result = []
    for value in values:
        item = Attachment.model_validate(value)
        if item.last_page < item.first_page:
            raise ValueError('Attachment page range is reversed')
        doc = db.fetchone('SELECT document_id,owner_user_id,course_id,version,status FROM documents WHERE document_id=?', (item.document_id,))
        if not doc:
            raise ValueError('Attached material was deleted or is unavailable')
        owned = doc['owner_user_id'] == user_id
        linked = False
        if course_id:
            access = db.fetchone("""SELECT 1 FROM courses c LEFT JOIN course_enrollments e ON e.course_id=c.course_id
                AND e.learner_user_id=? AND e.status='active' WHERE c.course_id=? AND (c.owner_user_id=? OR e.learner_user_id=?)""", (user_id, course_id, user_id, user_id))
            linked = bool(access and (doc['course_id'] == course_id or db.fetchone('SELECT 1 FROM course_personal_sources WHERE course_id=? AND learner_user_id=? AND document_id=? AND active=1', (course_id, user_id, item.document_id))))
            if not linked:
                raise ValueError('Attach this private material to the current course before using it')
            if doc['course_id'] != course_id:
                policy = db.fetchone('SELECT policy_json FROM source_constitutions WHERE course_id=?', (course_id,))
                if policy and not db.loads(policy['policy_json'], {}).get('student_personal_sources_allowed', True):
                    raise ValueError('Personal source access was revoked by the course')
        if not owned and not linked:
            raise ValueError('Attached material is outside this conversation scope')
        if item.version is not None and item.version != str(doc['version']):
            raise ValueError('Attached material changed; select its current version')
        if doc['status'] not in {'ready', 'ready_partial'}:
            raise ValueError('Attached material is not ready; inspect its processing status')
        result.append(item.model_copy(update={'version': str(doc['version'])}).model_dump())
    return result


def scoped_hits(hits, attachments):
    if not attachments:
        return hits
    allowed = {a['document_id']: a for a in attachments}
    result = []
    for hit in hits:
        scope = allowed.get(hit.get('document_id') or hit.get('source_id'))
        page = re.search(r':p:(\d+)', str(hit.get('chunk_id', '')))
        if scope and page and scope['first_page'] <= int(page[1]) <= scope['last_page'] and str(hit.get('version', '1')) == scope['version']:
            result.append(hit)
    return result


def source_excerpt(hits, query, limit=2400):
    blocks = []
    for hit in hits[:4]:
        excerpt, start, end = relevant_span(str(hit.get('content', '')), query, limit)
        blocks.append(f"[{str(hit.get('source_role') or ('verified_global' if hit.get('verified') else 'private_source')).upper()} | {hit.get('citation_location') or hit.get('source_id')} | {hit.get('chunk_id')} | excerpt chars {start}–{end} | extraction warnings: {hit.get('quality_warnings') or []}]\n{excerpt}")
    return '\n\n'.join(blocks)


def validate_sources(services, user_id, course_id, manifest):
    import hashlib
    if not manifest:
        return
    suffix = ' FOR SHARE' if services.db.dialect == 'postgresql' else ''
    validate_read_receipts(services.db, user_id, course_id,
        [item for item in manifest if item.get('kind') in {'page', 'note', 'session_turn'}], getattr(services, 'markdown', None))
    manifest = [item for item in manifest if 'chunk_id' in item]
    ids = [item['chunk_id'] for item in manifest]
    if not ids:
        return
    services.db.fetchall(f"SELECT chunk_id FROM knowledge_chunks WHERE chunk_id IN ({','.join('?' for _ in ids)})"+suffix, ids)
    hits = {h.chunk_id: h for h in services.decision.retrieval.get_chunks(ids, user_id=user_id, course_id=course_id)}
    for item in manifest:
        hit = hits.get(item['chunk_id'])
        if not hit or hit.version != item['version'] or hashlib.sha256(hit.content.encode()).hexdigest() != item['sha256']:
            raise ValueError('Teaching sources changed or access was revoked; retry this turn')


def validate_read_receipts(db, user_id, course_id, receipts, memory):
    import hashlib
    suffix = ' FOR SHARE' if db.dialect == 'postgresql' else ''
    for item in receipts:
        if item['kind'] == 'session_turn':
            from .rlm import read, session
            db.fetchone('SELECT turn_id FROM teaching_turns WHERE turn_id=?'+suffix, (item['turn_id'],))
            chat = session(db, user_id, item['session_id'])
            if (chat['course_id'] or '') != (course_id or ''):
                raise ValueError('Chat memory scope changed')
            if read(db, user_id, chat, item['turn_id'], 0, 1)['sha256'] != item['sha256']:
                raise ValueError('Chat memory changed during generation')
        elif item['kind'] == 'note':
            db.fetchone('SELECT revision FROM memory_documents WHERE document_id=?'+suffix, (item['document_id'],))
            if memory is None:
                raise ValueError('Private note access unavailable')
            row = memory._document(user_id, item['document_id'])
            if row['revision'] != item['revision'] or row['course_id'] != (course_id or ''):
                raise ValueError('Note changed during generation')
        else:
            authorized_attachments(db, user_id, course_id, [{'document_id': item['document_id'],
                'version': item['version'], 'first_page': item['page'], 'last_page': item['page']}])
            row = db.fetchone('SELECT extracted_text FROM document_pages WHERE document_id=? AND page_no=?'+suffix,
                (item['document_id'], item['page']))
            if not row or hashlib.sha256((row['extracted_text'] or '').encode()).hexdigest() != item['sha256']:
                raise ValueError('Read page changed during generation')
