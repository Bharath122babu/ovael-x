from __future__ import annotations

import hashlib
import importlib.util
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qsl,urlencode,urlsplit,urlunsplit
from uuid import uuid4

import pytest
from cryptography.exceptions import InvalidTag

from adaptive_backend.backup_crypto import decrypt,encrypt
from adaptive_backend.database import Database
from adaptive_backend.durable_work import DurableWork
from adaptive_backend.markdown_memory import MarkdownMemory

pytest_plugins=['test_production_memory']


def test_streaming_backup_roundtrip_and_tampering_are_detected():
    plaintext=(b'Private synthetic note\n'*150000)
    key=hashlib.sha256(b'test-key-not-for-production').digest()
    assert len(key)==32
    encrypted=BytesIO();encrypt(BytesIO(plaintext),encrypted,key)
    assert plaintext[:100] not in encrypted.getvalue()
    recovered=BytesIO();decrypt(BytesIO(encrypted.getvalue()),recovered,key)
    assert recovered.getvalue()==plaintext
    altered=bytearray(encrypted.getvalue());altered[100]^=1
    with pytest.raises(InvalidTag):
        decrypt(BytesIO(altered),BytesIO(),key)


def test_snapshot_migration_reconciles_rows_and_refuses_occupied_target(runtime,tmp_path):
    s,_,_,_=runtime
    if s.db.dialect!='postgresql':
        pytest.skip('Requires the real PostgreSQL migration target')
    from psycopg import connect,sql
    schema='migration_'+uuid4().hex
    with connect(s.db.url,autocommit=True) as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    parts=urlsplit(s.db.url);query=dict(parse_qsl(parts.query));query['options']='-csearch_path='+schema
    url=urlunsplit(parts._replace(query=urlencode(query)))
    source_path=tmp_path/'source.db'
    source=Database(source_path);source.initialize()
    source.execute("INSERT INTO subjects(subject_id,name) VALUES('MIGRATE','Migration source')")
    source.execute("INSERT INTO concepts(concept_id,subject_id,name) VALUES('m1','MIGRATE','A retained concept')")
    source.execute("INSERT INTO users(user_id,username,password_hash,recovery_hash,created_at,updated_at) VALUES('owner','owner','test-only-hash','test-only-hash','2026-10-22','2026-10-22')")
    source.execute("INSERT INTO privacy_settings(user_id,personalization_enabled,updated_at) VALUES('owner',1,'2026-10-22')")
    memory=MarkdownMemory(source,DurableWork(source),tmp_path/'source-memory',mode='server')
    note=memory.create_note(user_id='owner',subject_id='MIGRATE',course_id=None,title='Retained note',markdown='# Keep this exact note')
    before=hashlib.sha256(source_path.read_bytes()).hexdigest()
    script=Path(__file__).parents[1]/'scripts/migrate_sqlite_to_postgres.py'
    spec=importlib.util.spec_from_file_location('migration_test',script)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    target=None
    try:
        inventory=module.migrate(source_path)
        assert inventory['tables']['users']['rows']==1
        result=module.migrate(source_path,url,apply=True)
        assert result['verified']
        assert result['tables']['memory_documents']['rows']==1
        assert hashlib.sha256(source_path.read_bytes()).hexdigest()==before
        target=Database(url)
        row=target.fetchone('SELECT * FROM memory_documents WHERE document_id=?',(note['document_id'],))
        assert row['title']=='Retained note'
        restored=MarkdownMemory(target,DurableWork(target),memory.root,mode='server')
        assert restored.read(user_id='owner',document_id=note['document_id'])['markdown']=='# Keep this exact note'
        with pytest.raises(ValueError,match='contains application data'):
            module.migrate(source_path,url,apply=True)
    finally:
        if target:
            target.close()
        with connect(s.db.url,autocommit=True) as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
