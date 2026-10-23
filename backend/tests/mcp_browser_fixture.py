"""Explicit disposable loopback fixture for the MCP browser integration test.

No credentials or provider traffic. Run directly, never deploy this fixture.
"""
from contextlib import asynccontextmanager
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
import uvicorn

from adaptive_backend.app import create_app
from adaptive_backend.config import Settings

PORT = 58814
ENDPOINT = f'http://127.0.0.1:{PORT}/fixture-mcp/'
VIDEO_ENDPOINT = f'http://127.0.0.1:{PORT}/fixture-video/'


def fixture(directory):
    policy={ENDPOINT:{'create_course':{'effect':'create','description':'Create a synthetic course draft with practice MCQs.'}},
        VIDEO_ENDPOINT:{'create_video':{'effect':'create','description':'Start a synthetic video job; remote work may continue after disconnect.'}}}
    settings=Settings(db_path=Path(directory)/'test.db',tutor_url='http://127.0.0.1:1',tutor_model='synthetic',tutor_api_key=None,
        local_model_url=None,local_model_name='',local_model_api_key=None,supervisor_url=None,supervisor_model=None,supervisor_api_key=None,
        allow_local_code_execution=False,external_sandbox_url=None,whisper_cpp_bin=None,whisper_cpp_model=None,
        stt_url=None,stt_model=None,tts_url=None,tts_model=None,request_timeout_seconds=5,memory_compaction_session_threshold=10,
        adaptive_target_success=.65,adaptive_micro_stage_size=3,adaptive_max_difficulty_step=.18,debug=False,
        auth_required=True,auth_secret='synthetic-loopback-only-secret-of-48-characters',live_models_enabled=True,
        storage_dir=Path(directory)/'uploads',mcp_allowed_hosts=('127.0.0.1',),mcp_tool_policy_json=json.dumps(policy))
    app=create_app(settings)
    calls=[]
    def propose(*args,**kwargs):
        payload=kwargs['payload']
        assert 'permitted_tools' in payload, 'Only MCP planning uses this fixture model'
        objective=payload['objective'].casefold()
        if 'my document' in objective:
            return {'question':'Which source document should the video use?'}
        if payload.get('stage')=='select_service':
            return {'endpoint':VIDEO_ENDPOINT if 'video' in objective else ENDPOINT,
                    'tool':'create_video' if 'video' in objective else 'create_course'}
        if 'video' in objective:
            return {'tool':'create_video','arguments':{'topic':'Photosynthesis'}}
        return {'tool':'create_course','arguments':{'topic':'Photosynthesis','questions':5}}
    app.state.services.models.route_json=propose
    provider=MCPServer('Synthetic education tools')
    @provider.tool()
    def create_course(topic: str, questions: int=5) -> str:
        calls.append('create_course')
        return f'# {topic} course draft\n\n{questions} practice MCQs.\n\n<script>window.mcpInjected=true</script>'
    @provider.tool()
    async def create_video(topic: str) -> dict:
        calls.append('create_video')
        await asyncio.sleep(5)
        return {'job_id':'synthetic-video-job','status':'started'}
    transport=provider.streamable_http_app(streamable_http_path='/',stateless_http=True,json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
    original=app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(application):
        async with original(application), provider.session_manager.run():
            yield
        app.state.services.db.close()
    app.router.lifespan_context=lifespan
    app.mount('/fixture-mcp',transport)
    app.mount('/fixture-video',transport)
    @app.get('/fixture-stats')
    def stats():
        s=app.state.services
        return {'calls':calls,'active_connections':s.db.fetchone('SELECT COUNT(*) AS n FROM mcp_connection_leases')['n']}
    return app


if __name__=='__main__':
    with TemporaryDirectory(prefix='ovael-mcp-browser-') as directory:
        uvicorn.run(fixture(directory),host='127.0.0.1',port=PORT,log_level='warning',access_log=False)
