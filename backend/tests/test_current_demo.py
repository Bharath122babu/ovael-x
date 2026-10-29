import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest


def seed_module():
    spec = importlib.util.spec_from_file_location('current_demo_seed', Path(__file__).parents[1] / 'scripts/seed_current_demo.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_current_seed_has_source_courses_resume_and_no_fabricated_mastery(tmp_path, monkeypatch):
    from adaptive_backend.harness.providers import ModelGateway
    def no_provider(*args, **kwargs):
        raise AssertionError('Seeding must not call a model')
    monkeypatch.setattr(ModelGateway, '_chat', no_provider)
    seed = seed_module()
    path = tmp_path / 'current.db'
    seed.seed_demo(path)
    with sqlite3.connect(path) as conn:
        preferences = json.loads(conn.execute('SELECT preferences_json FROM learner_profiles').fetchone()[0])
        assert preferences['frontend_demo_version'] == 2
        assert preferences['interaction']['voice_enabled'] is False
        assert conn.execute('SELECT COUNT(*) FROM text_course_plans').fetchone()[0] == 4
        assert conn.execute('SELECT COUNT(*) FROM document_pages').fetchone()[0] == 11
        assert conn.execute('SELECT COUNT(*) FROM synthetic_teaching_episodes').fetchone()[0] == 66
        assert conn.execute('SELECT COUNT(*) FROM learning_events').fetchone()[0] == 0
        assert conn.execute('SELECT COUNT(*) FROM concept_state WHERE evidence_count>0').fetchone()[0] == 0
        row = conn.execute('SELECT state_json FROM teaching_sessions WHERE teaching_session_id=?', (preferences['demo_resume_session_id'],)).fetchone()
        assert json.loads(row[0])['lesson']['current_step'] == 'chapter-2'
        conn.execute("UPDATE courses SET name='My retained edit' WHERE course_id=?", (preferences['demo_course_ids'][0],))
    seed.seed_demo(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM courses WHERE name='My retained edit'").fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM synthetic_teaching_episodes').fetchone()[0] == 66


def test_current_seed_rejects_an_unrecognized_database_without_modification(tmp_path):
    path = tmp_path / 'real.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE keep_me(value TEXT)')
        conn.execute("INSERT INTO keep_me VALUES('original')")
    before = path.read_bytes()
    with pytest.raises(ValueError):
        seed_module().seed_demo(path)
    assert path.read_bytes() == before


def test_sdg_rejects_private_sources_of_real_accounts(core):
    from adaptive_backend.sdg import SyntheticDataGenerator
    db = core[0]
    with pytest.raises(ValueError, match='explicitly synthetic'):
        SyntheticDataGenerator(db).generate(synthetic_owner_id='not-a-synthetic-user')
    assert db.fetchone('SELECT COUNT(*) AS n FROM sdg_runs')['n'] == 0


def test_public_sdg_does_not_export_private_source_references(core):
    from adaptive_backend.sdg import SyntheticDataGenerator
    db = core[0]
    db.execute('''INSERT INTO knowledge_chunks(chunk_id,owner_user_id,source_id,subject_id,concept_ids_json,
        content_type,content,citation_location,verified,version,created_at)
        VALUES(?,?,?,?,?,?,?,?,1,'1',?)''',
        ('private-demo-probe', 'another-user', 'PRIVATE_SOURCE', 'BIO', '["bio_cell"]',
         'text', 'Private material', 'PRIVATE_CITATION', '2026-10-28T00:00:00+00:00'))
    result = SyntheticDataGenerator(db).generate(concept_ids=['bio_cell'], per_concept=1)
    row = db.fetchone('SELECT source_refs_json FROM synthetic_teaching_episodes WHERE run_id=?', (result.run_id,))
    assert row and 'PRIVATE_SOURCE' not in row['source_refs_json']
