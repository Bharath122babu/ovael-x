"""Versioned, private Markdown projections. Verified evidence stays in SQL."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from time import time
from uuid import uuid4

from .access import ScopeDenied, consented, require_scope
from .durable_work import now


class MemoryConflict(ValueError):
    pass


class MarkdownMemory:
    MAX_BYTES = 48000

    def __init__(self, db, jobs, root: Path, *, mode='local_first', enabled=True):
        self.db, self.jobs = db, jobs
        self.root = root.resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.mode, self.enabled = mode, enabled

    def require(self, user_id, subject_id, course_id=None):
        require_scope(self.db,user_id,subject_id,course_id)
        if not self.enabled or self.mode!='server' or not consented(self.db,user_id):
            raise ScopeDenied("Persistent memory requires server memory and personalization consent")

    def scope(self, user_id, subject_id, course_id=None):
        scope_id = hashlib.sha256(self.db.dumps([user_id,subject_id,course_id or '']).encode()).hexdigest()
        self.db.execute("""INSERT INTO memory_scopes(scope_id,user_id,subject_id,course_id) VALUES(?,?,?,?)
            ON CONFLICT(user_id,subject_id,course_id) DO NOTHING""",(scope_id,user_id,subject_id,course_id or ''))
        return dict(self.db.fetchone("SELECT * FROM memory_scopes WHERE scope_id=?",(scope_id,)))

    def path(self, key):
        if not isinstance(key,str) or not re.fullmatch(r'[0-9a-f]{32}\.md',key):
            raise ValueError("Invalid private memory object")
        p = self.root/key
        if p.is_symlink() or p.resolve().parent!=self.root:
            raise ValueError("Invalid private memory object")
        return p

    def _document(self, user_id, document_id):
        row = self.db.fetchone("""SELECT d.*,s.user_id,s.subject_id,s.course_id,s.generation
            FROM memory_documents d JOIN memory_scopes s ON s.scope_id=d.scope_id
            WHERE d.document_id=? AND s.user_id=? AND d.deleted=0""",(document_id,user_id))
        if not row:
            raise ValueError("Memory document is unavailable")
        self.require(user_id,row['subject_id'],row['course_id'] or None)
        return dict(row)

    def list(self, *, user_id, subject_id, course_id=None, query=''):
        self.require(user_id,subject_id,course_id)
        args = [user_id,subject_id,course_id or '']
        search = ''
        if query.strip():
            if len(query)>300:
                raise ValueError("Search query too long")
            if self.db.dialect=='postgresql':
                search = " AND to_tsvector('simple',r.search_text) @@ websearch_to_tsquery('simple',?)"
                args.append(query)
            else:
                search = " AND lower(r.search_text) LIKE ? ESCAPE '\\'"
                literal=query.lower().replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
                args.append('%'+literal+'%')
        rows=self.db.fetchall(f"""SELECT d.document_id,d.kind,d.title,d.revision,d.updated_at,d.evidence_watermark,
            substr(r.search_text,1,240) AS preview FROM memory_documents d
            JOIN memory_scopes s ON s.scope_id=d.scope_id
            JOIN memory_revisions r ON r.document_id=d.document_id AND r.revision=d.revision
            WHERE s.user_id=? AND s.subject_id=? AND s.course_id=? AND d.deleted=0{search}
            ORDER BY d.updated_at DESC,d.document_id LIMIT 100""",tuple(args))
        return [dict(row) for row in rows]

    def read(self, *, user_id, document_id):
        row=self._document(user_id,document_id)
        if not row['storage_key']:
            raise ValueError("Memory document is not yet published")
        body=self.path(row['storage_key']).read_text(encoding='utf-8')
        if hashlib.sha256(body.encode()).hexdigest()!=row['content_hash']:
            raise ValueError("Memory integrity check failed; regenerate this summary")
        latest=self.db.fetchone("""SELECT event_id FROM learning_events WHERE user_id=? AND subject_id=?
            ORDER BY timestamp DESC,event_id DESC LIMIT 1""",(user_id,row['subject_id']))
        return {k:row[k] for k in ('document_id','kind','title','revision','updated_at')} | {
            'markdown':body,'stale':row['kind']!='note' and row['evidence_watermark']!=(latest['event_id'] if latest else None)}

    def create_note(self, *, user_id, subject_id, course_id, title, markdown):
        self.require(user_id,subject_id,course_id)
        scope=self.scope(user_id,subject_id,course_id)
        document_id=uuid4().hex
        title=self._title(title)
        self.db.execute("""INSERT INTO memory_documents(document_id,scope_id,kind,title,created_at,updated_at)
            VALUES(?,?,'note',?,?,?)""",(document_id,scope['scope_id'],title,now(),now()))
        try:
            self.publish(user_id=user_id,document_id=document_id,markdown=markdown,expected_revision=0,
                         generation=scope['generation'],source_ids=[])
        except BaseException:
            self.db.execute("DELETE FROM memory_documents WHERE document_id=? AND revision=0",(document_id,))
            raise
        return self.read(user_id=user_id,document_id=document_id)

    @staticmethod
    def _title(title):
        title=title.strip()
        if not 1<=len(title)<=120 or any(ord(c)<32 for c in title):
            raise ValueError("Title must contain 1–120 printable characters")
        return title

    def edit_note(self, *, user_id, document_id, markdown, expected_revision):
        row=self._document(user_id,document_id)
        if row['kind']!='note':
            raise ValueError("Derived summaries are regenerated from evidence")
        self.publish(user_id=user_id,document_id=document_id,markdown=markdown,
                     expected_revision=expected_revision,generation=row['generation'],source_ids=[])
        return self.read(user_id=user_id,document_id=document_id)

    def publish(self, *, user_id, document_id, markdown, expected_revision, generation, source_ids, watermark=None, job=None):
        if not isinstance(markdown,str) or not markdown.strip() or len(markdown.encode())>self.MAX_BYTES or '\x00' in markdown:
            raise ValueError("Markdown must contain 1–48000 UTF-8 bytes without NUL characters")
        row=self._document(user_id,document_id)
        key=uuid4().hex+'.md'
        path=self.path(key)
        temporary=path.with_suffix('.part')
        accepted=False
        try:
            with temporary.open('xb') as output:
                output.write(markdown.encode());output.flush();os.fsync(output.fileno())
            temporary.replace(path)
            digest=hashlib.sha256(markdown.encode()).hexdigest()
            with self.db.writer_lock,self.db.coordination_lock('memory-scope:'+row['scope_id']),self.db.transaction():
                suffix=' FOR UPDATE' if self.db.dialect=='postgresql' else ''
                self.db.fetchone('SELECT generation FROM memory_scopes WHERE scope_id=?'+suffix,(row['scope_id'],))
                current=self._document(user_id,document_id)
                if current['generation']!=generation or current['revision']!=expected_revision:
                    raise MemoryConflict("Memory changed; reload before saving")
                if job and not self.jobs.active(job):
                    raise MemoryConflict("The memory job was cancelled or expired")
                for eid in source_ids:
                    if not self.db.fetchone("SELECT 1 FROM learning_events WHERE event_id=? AND user_id=? AND subject_id=?",
                                           (eid,user_id,current['subject_id'])):
                        raise MemoryConflict("Source evidence was removed")
                revision=expected_revision+1
                self.db.execute("""INSERT INTO memory_revisions(document_id,revision,storage_key,content_hash,
                    source_event_ids_json,search_text,generation,created_at) VALUES(?,?,?,?,?,?,?,?)""",
                    (document_id,revision,key,digest,self.db.dumps(source_ids),markdown,generation,now()))
                updated=self.db.execute("""UPDATE memory_documents SET revision=?,storage_key=?,content_hash=?,
                    evidence_watermark=?,updated_at=? WHERE document_id=? AND revision=? AND deleted=0""",
                    (revision,key,digest,watermark,now(),document_id,expected_revision))
                if updated!=1:
                    raise MemoryConflict("Memory changed; reload before saving")
            accepted=True
        finally:
            temporary.unlink(missing_ok=True)
            if not accepted:
                path.unlink(missing_ok=True)

    def schedule(self, *, user_id, subject_id, course_id=None, event_id=None):
        if not self.enabled or self.mode!='server' or not consented(self.db,user_id):
            return None
        require_scope(self.db,user_id,subject_id,course_id)
        scope=self.scope(user_id,subject_id,course_id)
        with self.db.transaction():
            suffix=' FOR UPDATE' if self.db.dialect=='postgresql' else ''
            self.db.fetchone('SELECT generation FROM memory_scopes WHERE scope_id=?'+suffix,(scope['scope_id'],))
            existing=self.db.fetchone("""SELECT * FROM durable_jobs WHERE user_id=? AND subject_id=? AND course_id=?
                AND kind='memory.refresh' AND status='queued' ORDER BY created_at LIMIT 1""",(user_id,subject_id,course_id or ''))
            if existing:
                return dict(existing)
            key=f"{scope['scope_id']}:{scope['generation']}:{event_id or uuid4().hex}"
            return self.jobs.enqueue(user_id=user_id,subject_id=subject_id,course_id=course_id,
                kind='memory.refresh',key=key,payload={'scope_id':scope['scope_id'],'generation':scope['generation']})

    def refresh(self, job):
        payload=self.db.loads(job['payload_json'],{})
        self.require(job['user_id'],job['subject_id'],job['course_id'] or None)
        scope=self.scope(job['user_id'],job['subject_id'],job['course_id'] or None)
        if scope['generation']!=payload['generation'] or not self.jobs.active(job):
            raise MemoryConflict("Memory refresh is stale")
        # Course-specific summaries never include another course's evidence. The
        # legacy ledger lacks universal course attribution, so only use events
        # explicitly linked through teaching sessions for a course scope.
        course_filter=''
        args=[job['user_id'],job['subject_id']]
        if job['course_id']:
            course_filter=""" AND EXISTS(SELECT 1 FROM teaching_turns tt JOIN teaching_sessions ts
                ON ts.teaching_session_id=tt.teaching_session_id WHERE ts.course_id=?
                AND ts.owner_user_id=e.user_id AND tt.evidence_json LIKE '%' || e.event_id || '%')"""
            args.append(job['course_id'])
        events=self.db.fetchall(f"""SELECT e.event_id,e.timestamp,e.primary_concept_id,e.correct,e.score,e.mistake_type
            FROM learning_events e WHERE e.user_id=? AND e.subject_id=?{course_filter}
            ORDER BY e.timestamp DESC,e.event_id DESC LIMIT 100""",tuple(args))
        ids=[e['event_id'] for e in events]
        watermark=ids[0] if ids else None
        scope_label=job['course_id'] or job['subject_id']
        overview=[f'# Learning overview: {scope_label}','',
            'This summary is derived from evaluated records. It does not establish mastery.',
            f'\nRecent retained evidence: {len(events)} items (maximum 100 shown).','', '## Observed evidence','']
        gaps=['# Practice priorities','', 'Mistakes are observations, not confirmed diagnoses.','']
        for e in events[:40]:
            result='ungraded' if e['correct'] is None else ('correct' if e['correct'] else 'incorrect')
            overview.append(f"- {e['timestamp']}: `{e['primary_concept_id']}` — {result}; evidence `{e['event_id']}`.")
            if e['correct']==0:
                gaps.append(f"- Review `{e['primary_concept_id']}`; evidence `{e['event_id']}`. Cause remains provisional.")
        if not events:
            overview.append('No retained evaluated evidence is available for this scope.')
        if len(gaps)==4:
            gaps.append('No incorrect evaluated attempts appear in this bounded summary. This is not proof of mastery.')
        for kind,title,body in [('overview','Learning overview','\n'.join(overview)),('gaps','Practice priorities','\n'.join(gaps))]:
            document_id=hashlib.sha256(f"{scope['scope_id']}:{kind}:{scope['generation']}".encode()).hexdigest()
            self.db.execute("""INSERT INTO memory_documents(document_id,scope_id,kind,title,created_at,updated_at)
                VALUES(?,?,?,?,?,?) ON CONFLICT(document_id) DO NOTHING""",(document_id,scope['scope_id'],kind,title,now(),now()))
            row=self._document(job['user_id'],document_id)
            self.publish(user_id=job['user_id'],document_id=document_id,markdown=body,
                expected_revision=row['revision'],generation=scope['generation'],source_ids=ids,watermark=watermark,job=job)
        return {'documents':2}

    def revoke(self, user_id, subject_id=None):
        """Tombstone inside the caller's transaction; physical erasure is queued."""
        scopes=self.db.fetchall('SELECT * FROM memory_scopes WHERE user_id=?'+(' AND subject_id=?' if subject_id else ''),
                                (user_id,subject_id) if subject_id else (user_id,))
        for scope in scopes:
            self.db.execute('UPDATE memory_scopes SET generation=generation+1 WHERE scope_id=?',(scope['scope_id'],))
            self.db.execute("""UPDATE memory_documents SET deleted=1,revision=revision+1,storage_key=NULL,
                content_hash=NULL,updated_at=? WHERE scope_id=?""",(now(),scope['scope_id']))
            self.db.execute("""UPDATE memory_revisions SET search_text='',source_event_ids_json='[]'
                WHERE document_id IN (SELECT document_id FROM memory_documents WHERE scope_id=?)""",(scope['scope_id'],))
            self.db.execute("""UPDATE durable_jobs SET status='cancelled',lease_token=NULL,lease_until=NULL,updated_at=?
                WHERE user_id=? AND subject_id=? AND course_id=? AND status IN ('queued','running')""",
                (now(),user_id,scope['subject_id'],scope['course_id']))
            self.db.execute("UPDATE agent_tasks SET status='cancelled',artifact_json=NULL,objective='' WHERE user_id=? AND subject_id=?",
                            (user_id,scope['subject_id']))
            self.db.execute("UPDATE durable_jobs SET payload_json='{}',result_json='{}' WHERE user_id=? AND subject_id=? AND course_id=? AND kind!='memory.purge'",
                (user_id,scope['subject_id'],scope['course_id']))
            self.db.execute("UPDATE inference_roots SET cancelled=1 WHERE user_id=?",(user_id,))
            self.jobs.enqueue(user_id=user_id,subject_id=scope['subject_id'],course_id=scope['course_id'],
                kind='memory.purge',key=f"{scope['scope_id']}:{scope['generation']+1}",payload={'scope_id':scope['scope_id']})

    def purge(self, job):
        scope_id=self.db.loads(job['payload_json'],{})['scope_id']
        rows=self.db.fetchall("""SELECT r.storage_key FROM memory_revisions r JOIN memory_documents d
            ON d.document_id=r.document_id WHERE d.scope_id=? AND d.deleted=1""",(scope_id,))
        for row in rows:
            self.path(row['storage_key']).unlink(missing_ok=True)
        self.db.execute("DELETE FROM memory_documents WHERE scope_id=? AND deleted=1",(scope_id,))
        return {'erased_versions':len(rows)}

    def delete_note(self, *, user_id, document_id, expected_revision):
        row=self._document(user_id,document_id)
        if row['kind']!='note':
            raise ValueError("Use memory privacy controls to delete derived history")
        with self.db.coordination_lock('memory-scope:'+row['scope_id']),self.db.transaction():
            current=self._document(user_id,document_id)
            if current['revision']!=expected_revision:
                raise MemoryConflict("Memory changed; reload before deleting")
            self.db.execute("UPDATE memory_documents SET deleted=1,storage_key=NULL,content_hash=NULL WHERE document_id=?",(document_id,))
            self.db.execute("UPDATE memory_revisions SET search_text='' WHERE document_id=?",(document_id,))
            self.jobs.enqueue(user_id=user_id,subject_id=row['subject_id'],course_id=row['course_id'],kind='memory.purge',
                key=f"note:{document_id}:{expected_revision}",payload={'scope_id':row['scope_id']})

    def capsule(self, *, user_id, subject_id, course_id=None, max_chars=4000):
        if not self.enabled or self.mode!='server' or not consented(self.db,user_id):
            return ''
        documents=self.list(user_id=user_id,subject_id=subject_id,course_id=course_id)
        # User-authored notes are not automatically promoted into teaching policy.
        fragments=[]
        for item in documents:
            if item['kind'] not in {'overview','gaps'}:
                continue
            value=self.read(user_id=user_id,document_id=item['document_id'])
            if not value['stale']:
                fragments.append(value['markdown'])
        return '\n\n'.join(fragments)[:max(0,min(max_chars,16000))]

    def collect_orphans(self, *, minimum_age_seconds=3600):
        referenced={r['storage_key'] for r in self.db.fetchall('SELECT storage_key FROM memory_revisions')}
        removed=0
        for p in self.root.glob('*.md'):
            if p.name not in referenced and time()-p.stat().st_mtime>minimum_age_seconds:
                self.path(p.name).unlink(missing_ok=True);removed+=1
        return removed
