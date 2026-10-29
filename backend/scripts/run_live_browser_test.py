"""Run a bounded live-provider sandbox with no demo users or SDG data."""
from dataclasses import replace
from pathlib import Path
import json
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from adaptive_backend.app import create_app
from adaptive_backend.config import Settings
from adaptive_backend.harness.providers import ModelGateway, ModelUnavailable


def main():
    folder = ROOT / 'runtime/live-browser-20261029'
    folder.mkdir(parents=True, exist_ok=True)
    signing_key = folder / 'private-signing-key.txt'
    if not signing_key.exists():
        signing_key.write_text(secrets.token_urlsafe(48))
    key = next(line.split('=', 1)[1].strip() for line in
        (ROOT / 'runtime/gemini-evaluation.env').read_text().splitlines() if line.startswith('GEMINI_API_KEY='))
    settings = replace(Settings.from_env(), db_path=folder / 'fresh.db', database_url=None,
        production=False, storage_dir=folder / 'uploads', memory_dir=folder / 'memory',
        seed_demo_domains=False, auth_required=True, auth_secret=signing_key.read_text().strip(),
        memory_mode='server', background_documents=False, agent_execution_enabled=True,
        live_models_enabled=True, tutor_url='https://generativelanguage.googleapis.com/v1beta/openai/',
        tutor_api_key=key, tutor_model='gemini-3.1-flash-lite',
        tutor_fallback_models=('gemini-3.5-flash-lite',), local_model_url=None,
        supervisor_url=None, mimo_api_key=None, stt_url=None, tts_url=None, vision_url=None,
        request_timeout_seconds=25, live_turn_timeout_seconds=70, model_output_token_limit=1600,
        account_daily_cost_micros=3000000, global_daily_cost_micros=3000000,
        mcp_allowed_hosts=(), mcp_tool_policy_json='{}')
    trace_path = folder / 'provider-trace.json'
    trace = json.loads(trace_path.read_text()) if trace_path.exists() else []
    original = ModelGateway._chat
    def measured(self, **kwargs):
        if len(trace) >= 18:
            raise ModelUnavailable('Browser-test batch limit reached')
        # Operator-only fault case: exercise real 404 -> configured fallback.
        if (folder / 'force-missing-primary').exists() and kwargs['model'] == 'gemini-3.1-flash-lite':
            kwargs['model'] = 'gemini-unavailable-test-model'
        record = {'model': kwargs['model'], 'system': kwargs['system'][:500], 'status': 'pending'}
        trace.append(record)
        started = time.monotonic()
        try:
            reply = original(self, **kwargs)
            record.update(status='generated', text=reply.text, usage=(reply.raw or {}).get('usage', {}))
            return reply
        except ModelUnavailable as exc:
            record.update(status='unavailable', reason=str(exc))
            raise
        finally:
            record['latency_ms'] = round((time.monotonic() - started) * 1000)
            (folder / 'provider-trace.json').write_text(json.dumps(trace, indent=2), encoding='utf-8')
    ModelGateway._chat = measured
    app = create_app(settings)
    print('Fresh-account browser sandbox on 127.0.0.1:8000; maximum 18 provider attempts.')
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000)


if __name__ == '__main__':
    main()
