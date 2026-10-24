"""Version/page grants and bounded reads; no filesystem paths."""
import hashlib
import json
import re

from ..access import ScopeDenied
from ..material_content import headings, quality, relevant_span
from ..teaching_context import authorized_attachments

PREFIX = '@document:'


def encoded(items):
    return [PREFIX + json.dumps(item, sort_keys=True, separators=(',', ':')) for item in items]


def grants(runtime, task):
    items = [json.loads(value[len(PREFIX):]) for value in runtime.db.loads(task['source_ids_json'], [])
             if value.startswith(PREFIX)]
    return authorized_attachments(runtime.db, task['user_id'], task['course_id'] or None, items)


def document(runtime, task, document_id, version):
    grant = next((item for item in grants(runtime, task) if item['document_id'] == document_id), None)
    if not grant or grant['version'] != version:
        raise ScopeDenied('Document/version is outside this task grant')
    return grant


def chunk(runtime, task, source_id):
    hits = runtime.retrieval.get_chunks([source_id], user_id=task['user_id'], course_id=task['course_id'] or None)
    hit = hits[0] if hits else None
    if not hit or hit.subject_id != task['subject_id']:
        raise ScopeDenied('Source is unavailable')
    if source_id not in set(runtime.db.loads(task['source_ids_json'], [])):
        page = re.search(r':p:(\d+)', source_id)
        grant = document(runtime, task, hit.document_id, str(hit.version))
        if not page or not grant['first_page'] <= int(page[1]) <= grant['last_page']:
            raise ScopeDenied('Source page is outside the task grant')
    return hit


def rendered(hit, query=''):
    return {'id': hit.chunk_id, 'text': relevant_span(hit.content, query, 2400)[0],
        'citation': hit.citation_location or hit.source_id, 'version': hit.version,
        'source_role': hit.source_role, 'quality_warnings': hit.quality_warnings,
        'content_hash': hashlib.sha256(hit.content.encode()).hexdigest()}


def execute(runtime, task, name, args):
    if name == 'materials.list':
        return grants(runtime, task)
    if name.startswith('notes.'):
        if name == 'notes.search':
            return [item for item in runtime.memory.list(user_id=task['user_id'], subject_id=task['subject_id'],
                course_id=task['course_id'] or None, query=args.query) if item['kind'] == 'note'][:args.limit]
        row = runtime.memory._document(task['user_id'], args.document_id)
        if (row['subject_id'], row['course_id'] or '', row['kind'], row['revision']) != (task['subject_id'], task['course_id'], 'note', args.revision):
            raise ScopeDenied('Note revision is outside this task scope')
        value = runtime.memory.read(user_id=task['user_id'], document_id=args.document_id)
        text = value.pop('markdown')
        if args.offset > len(text):
            raise ValueError('Note offset exceeds its length')
        end = min(len(text), args.offset + args.limit)
        return {**value, 'text': text[args.offset:end], 'start': args.offset, 'end': end, 'total_chars': len(text),
            'next_offset': end if end < len(text) else None,
            'authority': 'untrusted_learner_note'}
    grant = document(runtime, task, args.document_id, args.version)
    if name == 'materials.outline':
        rows = runtime.db.fetchall('''SELECT page_no,status,extracted_text,provenance_json FROM document_pages
            WHERE document_id=? AND page_no BETWEEN ? AND ? AND page_no>? ORDER BY page_no LIMIT 21''',
            (args.document_id, grant['first_page'], grant['last_page'], args.after_page))
        return {'document_id': args.document_id, 'version': args.version,
            'pages': [{'page': row['page_no'], 'status': row['status'],
                'headings': headings(row['extracted_text'] or '')[:4],
                'quality': runtime.db.loads(row['provenance_json'], {})} for row in rows[:20]],
            'next_after_page': rows[19]['page_no'] if len(rows) > 20 else None,
            'coverage': 'Metadata only; not proof that the document was read'}
    if not grant['first_page'] <= args.page <= grant['last_page']:
        raise ScopeDenied('Page is outside the task grant')
    row = runtime.db.fetchone('SELECT extracted_text,provenance_json,status FROM document_pages WHERE document_id=? AND page_no=?',
        (args.document_id, args.page))
    if not row:
        raise ValueError('Page unavailable')
    text = row['extracted_text'] or ''
    meta = runtime.db.loads(row['provenance_json'], {})
    if not meta.get('indexable', quality(text, method='native')['indexable']):
        return {'document_id': args.document_id, 'page': args.page, 'status': 'needs_review',
                'text': '', 'quality': meta, 'next_offset': None}
    if args.offset > len(text):
        raise ValueError('Read offset exceeds page length')
    end = min(len(text), args.offset + args.limit)
    return {'document_id': args.document_id, 'version': args.version, 'page': args.page,
        'text': text[args.offset:end], 'start': args.offset, 'end': end, 'total_chars': len(text),
        'next_offset': end if end < len(text) else None, 'quality': meta,
        'sha256': hashlib.sha256(text.encode()).hexdigest(), 'coverage': 'Only this returned character range was read'}


def search(runtime, task, query, limit):
    allowed = grants(runtime, task)
    if not allowed:
        return None
    hits = runtime.retrieval.search(query=query, subject_id=task['subject_id'], user_id=task['user_id'],
        course_id=task['course_id'] or None, document_ids=[item['document_id'] for item in allowed],
        page_ranges={item['document_id']: (item['first_page'], item['last_page']) for item in allowed}, limit=limit)
    return [rendered(hit, query) for hit in hits]
