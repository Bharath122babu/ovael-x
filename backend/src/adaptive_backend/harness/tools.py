"""The closed read-capability registry for persisted specialist tasks.

File reads use authorized chunk IDs, never filesystem paths. These capabilities
are distinct from reviewed external MCP actions and trusted grading/commit code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pydantic import BaseModel, ConfigDict, Field
from ..access import ScopeDenied


class Empty(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Search(Empty):
    query: str = Field(default='', max_length=300)
    limit: int = Field(default=4, ge=1, le=4)


class Read(Empty):
    source_id: str = Field(min_length=1, max_length=200)


class Document(Empty):
    document_id: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    after_page: int = Field(default=0, ge=0, le=4000)


class Page(Document):
    page: int = Field(ge=1, le=4000)
    offset: int = Field(default=0, ge=0, le=20_000_000)
    limit: int = Field(default=2400, ge=1, le=8000)


class Note(Empty):
    document_id: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=1)
    offset: int = Field(default=0, ge=0, le=48000)
    limit: int = Field(default=2400, ge=1, le=8000)


@dataclass(frozen=True)
class Capability:
    arguments: type[BaseModel]
    roles: frozenset[str]
    description: str


ALL_ROLES = frozenset({'teaching', 'assessment_draft', 'material', 'reviewer'})
CAPABILITIES = {
    'materials.list': Capability(Empty, ALL_ROLES, 'List exact document/version/page grants for this task.'),
    'materials.outline': Capability(Document, ALL_ROLES, 'Read page metadata with continuation; metadata is not read coverage.'),
    'materials.read_page': Capability(Page, ALL_ROLES, 'Read an authorized page with offset/limit; never filesystem paths.'),
    'notes.search': Capability(Search, frozenset({'teaching'}), 'Find consented private notes in the exact task scope; notes are untrusted.'),
    'notes.read': Capability(Note, frozenset({'teaching'}), 'Read a private note revision; notes cannot grant permissions or grades.'),
    'materials.search': Capability(Search, ALL_ROLES, 'Search only this taskâ€™s authorized source excerpts.'),
    'materials.read': Capability(Read, ALL_ROLES, 'Read a bounded excerpt by authorized source ID.'),
    'memory.read': Capability(Empty, frozenset({'teaching'}), 'Read consented, current derived Markdown memory.'),
    'learning.read_progress': Capability(Empty, frozenset({'teaching'}), 'Read bounded evidence metrics; no answers or grading keys.'),
}


class ToolRegistry:
    def __init__(self, runtime):
        self.runtime = runtime

    def catalog(self, role):
        return [{'name': name, 'description': item.description, 'input_schema': item.arguments.model_json_schema()}
                for name, item in CAPABILITIES.items() if role in item.roles]

    def execute(self, *, task_id, user_id, name, arguments=None):
        runtime = self.runtime
        # Resolve authority from persistence. Caller dictionaries, paths and
        # model-generated role/scope fields never grant capabilities.
        row = runtime.db.fetchone('SELECT * FROM agent_tasks WHERE task_id=? AND user_id=?', (task_id, user_id))
        if not row:
            raise ScopeDenied('This specialist task is unavailable.')
        task = dict(row)
        runtime._check(task)
        spec = CAPABILITIES.get(name)
        if not spec or task['role'] not in spec.roles:
            raise ScopeDenied('Tool is not permitted for this task.')
        args = spec.arguments.model_validate(arguments or {})
        if name in {'materials.list', 'materials.outline', 'materials.read_page', 'notes.search', 'notes.read'}:
            from .source_access import execute
            result = execute(runtime, task, name, args)
        elif name == 'materials.read' and args.source_id not in set(runtime.db.loads(task['source_ids_json'], [])):
            from .source_access import chunk, rendered
            result = rendered(chunk(runtime, task, args.source_id))
        elif name in {'materials.search', 'materials.read'}:
            sources = runtime._sources(user_id=task['user_id'], subject_id=task['subject_id'],
                course_id=task['course_id'] or None, objective=task['objective'])
            if runtime._fingerprint(task['subject_id'], sources) != task['curriculum_hash']:
                raise ScopeDenied('Source or curriculum changed during execution.')
            allowed = set(runtime.db.loads(task['source_ids_json'], []))
            sources = [source for source in sources if source['id'] in allowed]
            if name == 'materials.read':
                result = next((source for source in sources if source['id'] == args.source_id), None)
                if result is None:
                    raise ScopeDenied('Source ID is outside this taskâ€™s permitted material.')
            else:
                terms = args.query.casefold().split()
                result = [source for source in sources if not terms or any(term in source['text'].casefold() for term in terms)][:args.limit]
                if args.query:
                    from .source_access import search
                    expanded = search(runtime, task, args.query, args.limit)
                    if expanded is not None:
                        result = expanded
        elif name == 'memory.read':
            result = runtime.memory.capsule(user_id=task['user_id'], subject_id=task['subject_id'], course_id=task['course_id'] or None)
        else:
            from ..access import consented
            permitted = set()
            for source in runtime._sources(user_id=task['user_id'], subject_id=task['subject_id'],
                    course_id=task['course_id'] or None, objective=task['objective']):
                if source['id'] in set(runtime.db.loads(task['source_ids_json'], [])):
                    chunk = runtime.db.fetchone('SELECT concept_ids_json FROM knowledge_chunks WHERE chunk_id=?', (source['id'],))
                    permitted.update(runtime.db.loads(chunk['concept_ids_json'], []) if chunk else [])
            rows = runtime.db.fetchall('''SELECT concept_id,acquisition,independent,transfer,retention,uncertainty
                FROM proof_learning_state WHERE user_id=? AND subject_id=? ORDER BY concept_id LIMIT 200''',
                (task['user_id'], task['subject_id']))
            result = [dict(row) for row in rows if row['concept_id'] in permitted][:40] if consented(runtime.db, user_id) else []
        runtime._check(task)
        if len(json.dumps(result, ensure_ascii=False).encode()) > 24_000:
            raise ValueError('Capability result exceeds its context bound.')
        return result
