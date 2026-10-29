"""Current text-first fixtures, built through authenticated application routes."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import sqlite3

from fastapi.testclient import TestClient
from adaptive_backend.app import create_app
from adaptive_backend.config import Settings
from adaptive_backend.worker import Worker
from adaptive_backend.sdg import SyntheticDataGenerator

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = 'OVAEL-demo-2026!'


def seed_demo(path: Path):
    path = path.resolve()
    if path.exists():
        with closing(sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)) as conn:
            try:
                row = conn.execute("SELECT preferences_json,synthetic FROM learner_profiles p JOIN users u ON p.user_id=u.user_id WHERE u.username='Bharat'").fetchone()
            except sqlite3.DatabaseError as exc:
                raise ValueError('Unrecognized database; refusing to modify it') from exc
            if not row or not row[1] or json.loads(row[0]).get('frontend_demo_version') != 2:
                raise ValueError('Not a version-2 demo. Use a new database path; the old file is preserved.')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(path.stem + '.seed-' + secrets.token_hex(6) + '.db')
    settings = replace(Settings.from_env(), db_path=staging, database_url=None, production=False,
        storage_dir=path.parent / (path.stem + '-uploads'), auth_required=True,
        auth_secret=secrets.token_urlsafe(48), memory_mode='server', background_documents=False,
        tutor_url=None, local_model_url=None, supervisor_url=None, mimo_base_url=None, mimo_api_key=None,
        agent_execution_enabled=False, live_models_enabled=False)
    app = create_app(settings)
    services = app.state.services
    catalog = json.loads((ROOT / 'demo/current_courses.json').read_text(encoding='utf-8'))
    try:
        with TestClient(app) as client:
            response = client.post('/v1/auth/register', json={'username': 'Bharat', 'password': PASSWORD})
            response.raise_for_status()
            account = response.json()
            uid = account['user_id']
            preferences = {'synthetic_demo': True, 'frontend_demo_version': 2,
                'catalog_version': catalog['version'], 'interaction': {'voice_enabled': False,
                'teaching_preferences': ['source-grounded', 'text-first', 'worked examples', 'reviewed practice']},
                'note': 'Synthetic fixtures. Navigation is not mastery; no fabricated learner scores.'}
            services.db.execute('''INSERT INTO learner_profiles(user_id,display_name,institution,preferences_json,synthetic,updated_at)
                VALUES(?,?,?,?,1,?) ON CONFLICT(user_id) DO UPDATE SET preferences_json=excluded.preferences_json,synthetic=1''',
                (uid, 'Bharat', 'Synthetic learning studio', services.db.dumps(preferences), datetime.now(timezone.utc).isoformat()))
            services.memory.set_personalization(uid, True)
            auth = {'Authorization': 'Bearer ' + account['access_token']}
            def post(url, body=None, key=None):
                result = client.post(url, headers={**auth, 'Idempotency-Key': key or secrets.token_hex(16)}, json=body)
                result.raise_for_status()
                return result.json()
            courses = [post('/v1/study-courses', entry, f'current-demo-v2-{index}')['course_id']
                       for index, entry in enumerate(catalog['courses'])]
            for _ in range(30):
                if not Worker(services).run_once():
                    break
            for course in courses:
                ready = client.get('/v1/study-courses/' + course, headers=auth)
                ready.raise_for_status()
                if not ready.json()['ready_to_start']:
                    raise ValueError('Synthetic source ingestion did not finish')
            finished = post('/v1/study-courses/' + courses[1] + '/start')
            sid = finished['teaching_session_id']
            for _ in catalog['courses'][1]['chapters']:
                post('/v1/learning/sessions/' + sid + '/lesson/control',
                    {'action': 'next_step', 'expected_revision': finished['lesson']['revision']})
                finished = services.teaching.get(user_id=uid, session_id=sid)
            services.teaching.complete(user_id=uid, session_id=sid)
            current = post('/v1/study-courses/' + courses[0] + '/start')
            post('/v1/learning/sessions/' + current['teaching_session_id'] + '/lesson/control',
                {'action': 'next_step', 'expected_revision': current['lesson']['revision']})
            preferences.update(demo_resume_session_id=current['teaching_session_id'], demo_course_ids=courses)
            concepts = [step['concept_id'] for course in courses for step in
                client.get('/v1/study-courses/' + course, headers=auth).json()['plan']['steps']]
            run = SyntheticDataGenerator(services.db).generate(scenario='text-course-harness-v2', seed=261028,
                per_concept=6, profile_key='current-text-first-synthetic', concept_ids=concepts,
                synthetic_owner_id=uid, profile_context={'modality': 'text', 'version': 2,
                    'memory_scope': 'session', 'review_required': True, 'navigation_is_mastery': False})
            preferences['sdg_run_id'] = run.run_id
            services.db.execute('UPDATE learner_profiles SET preferences_json=? WHERE user_id=?', (services.db.dumps(preferences), uid))
    finally:
        services.db.close()
    with closing(sqlite3.connect(staging)) as conn:
        conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    if path.exists():
        raise ValueError('Demo destination appeared during seeding; refusing to replace it')
    staging.rename(path)
