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


@dataclass(frozen=True)
class Capability:
    arguments: type[BaseModel]
    roles: frozenset[str]
    description: str


ALL_ROLES = frozenset({'teaching', 'assessment_draft', 'material', 'reviewer'})
CAPABILITIES = {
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
        if name in {'materials.search', 'materials.read'}:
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
        elif name == 'memory.read':
            result = runtime.memory.capsule(user_id=task['user_id'], subject_id=task['subject_id'], course_id=task['course_id'] or None)
        else:
            permitted = set()
            for source in runtime._sources(user_id=task['user_id'], subject_id=task['subject_id'],
                    course_id=task['course_id'] or None, objective=task['objective']):
                if source['id'] in set(runtime.db.loads(task['source_ids_json'], [])):
                    chunk = runtime.db.fetchone('SELECT concept_ids_json FROM knowledge_chunks WHERE chunk_id=?', (source['id'],))
                    permitted.update(runtime.db.loads(chunk['concept_ids_json'], []) if chunk else [])
            rows = runtime.db.fetchall('''SELECT concept_id,acquisition,independent,transfer,retention,uncertainty
                FROM proof_learning_state WHERE user_id=? AND subject_id=? ORDER BY concept_id LIMIT 200''',
                (task['user_id'], task['subject_id']))
            result = [dict(row) for row in rows if row['concept_id'] in permitted][:40]
        runtime._check(task)
        if len(json.dumps(result, ensure_ascii=False).encode()) > 24_000:
            raise ValueError('Capability result exceeds its context bound.')
        return result
