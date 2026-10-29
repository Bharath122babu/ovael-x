"""Small real-provider evaluation against synthetic material; never prints credentials."""
from dataclasses import replace
from pathlib import Path
import json
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from adaptive_backend.config import Settings
from adaptive_backend.harness.providers import ModelGateway, ModelUnavailable
from adaptive_backend.app import create_app
from adaptive_backend.worker import Worker
from fastapi.testclient import TestClient


def main():
    journey_only = '--journey-only' in sys.argv
    maximum_calls = 6 if journey_only else 12
    secret_file = ROOT / 'runtime/gemini-evaluation.env'
    key = next(line.split('=', 1)[1].strip() for line in secret_file.read_text().splitlines()
               if line.startswith('GEMINI_API_KEY='))
    folder = ROOT / 'runtime/gemini-evaluation'
    folder.mkdir(parents=True, exist_ok=True)
    settings = replace(Settings.from_env(), db_path=folder / (secrets.token_hex(6) + '.db'),
        database_url=None, storage_dir=folder / 'uploads', memory_dir=folder / 'memory',
        auth_required=True, auth_secret=secrets.token_urlsafe(48), production=False,
        tutor_url='https://generativelanguage.googleapis.com/v1beta/openai/',
        tutor_api_key=key, tutor_model='gemini-3.1-flash-lite', tutor_fallback_models=(),
        mimo_api_key=None, local_model_url=None, supervisor_url=None,
        request_timeout_seconds=25, live_models_enabled=True, agent_execution_enabled=True,
        model_output_token_limit=1600, live_turn_timeout_seconds=80)
    calls = []
    original = ModelGateway._chat
    def measured(self, **kwargs):
        if len(calls) >= maximum_calls:
            raise ModelUnavailable('Evaluation maximum of 12 provider attempts reached')
        entry = {'model': kwargs['model']}
        calls.append(entry)
        started = time.monotonic()
        try:
            reply = original(self, **kwargs)
            entry.update(status='generated', usage=(reply.raw or {}).get('usage', {}), reply_text=reply.text)
            return reply
        except ModelUnavailable as exc:
            entry.update(status='unavailable', reason=str(exc))
            raise
        finally:
            entry['latency_ms'] = round((time.monotonic() - started) * 1000)
    ModelGateway._chat = measured
    report = {'maximum_provider_attempts': maximum_calls, 'models': [], 'journey': [], 'calls': calls}
    report_file = folder / ('journey-json-mode.json' if journey_only else 'report.json')
    try:
        for model in ([] if journey_only else ['gemini-3.1-flash-lite', 'gemini-3.5-flash-lite', 'gemini-3.8-flash']):
            gateway = ModelGateway(replace(settings, tutor_model=model))
            try:
                answer = gateway.route_json('teaching', system='Use only the source. Return JSON with answer and citation.',
                    payload={'source': 'S1: A primary key uniquely identifies each row and cannot be null.',
                             'question': 'Can two rows have the same primary key?'}, max_tokens=256, temperature=0)
                report['models'].append({'model': model, 'status': 'generated', 'result': answer})
            except ModelUnavailable as exc:
                report['models'].append({'model': model, 'status': 'unavailable', 'reason': str(exc)})
        working = ['gemini-3.1-flash-lite', 'gemini-3.5-flash-lite'] if journey_only else [r['model'] for r in report['models'] if r['status'] == 'generated']
        if not working:
            return
        settings = replace(settings, tutor_model=working[0], tutor_fallback_models=tuple(working[1:3]))
        report['selected_models'] = working
        app = create_app(settings)
        with TestClient(app) as web:
            account = web.post('/v1/auth/register', json={'username': 'gemini-synthetic', 'password': secrets.token_urlsafe(24)})
            account.raise_for_status()
            auth = {'Authorization': 'Bearer ' + account.json()['access_token']}
            created = web.post('/v1/study-courses', headers={**auth, 'Idempotency-Key': secrets.token_hex(16)},
                json={'title': 'Synthetic database keys', 'goal': 'Explain uniqueness and null constraints',
                      'text': '## Primary keys\nA primary key uniquely identifies each row. It cannot be null. Two rows cannot share the same primary key. A table can use several columns together as a composite primary key.'})
            created.raise_for_status()
            for _ in range(15):
                if not Worker(app.state.services).run_once():
                    break
            course = created.json()['course_id']
            started = web.post('/v1/study-courses/' + course + '/start', headers=auth)
            started.raise_for_status()
            state = started.json()
            def record(label, value):
                move = value.get('move') or {}
                report['journey'].append({'step': label, 'content_status': move.get('content_status'),
                    'content': move.get('content'), 'citations': move.get('citations'),
                    'answer_type': move.get('answer_type'), 'validation_state': move.get('validation_state')})
            record('start', state)
            sid = state['teaching_session_id']
            for intent, question in [('need_explanation', 'Explain why a primary key cannot be duplicated, using a small example.'),
                                     ('practice', 'Give me one multiple-choice question about primary key uniqueness.')]:
                result = web.post('/v1/learning/sessions/' + sid + '/turns',
                    headers={**auth, 'Idempotency-Key': secrets.token_hex(16)},
                    json={'response': question, 'learner_intent': intent})
                result.raise_for_status()
                record(intent, result.json())
    except Exception as exc:
        # Do not serialize request objects, headers or provider response bodies.
        report['failure_type'] = type(exc).__name__
    finally:
        ModelGateway._chat = original
        journey = report['journey']
        report['acceptance_passed'] = (
            len(journey) == 3 and all(step['content_status'] == 'generated' for step in journey[:2])
            and journey[-1]['answer_type'] == 'mcq'
            and journey[-1]['validation_state'] == 'generated_validated'
        )
        report_file.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report))
        if not report['acceptance_passed']:
            raise SystemExit(2)


if __name__ == '__main__':
    main()
