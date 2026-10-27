"""The read registry cannot turn model data into authority or file paths."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest

from adaptive_backend.access import ScopeDenied
from adaptive_backend.illustrations import explain_illustration

pytest_plugins=['test_production_memory']


def task(s, user):
    root=uuid4().hex
    s.ledger.open(root_id=root,user_id=user,request_hash=root)
    runtime=s.harness.runtime
    sources=runtime._sources(user_id=user,subject_id='BIO',course_id=None,objective='cell membranes')
    assert sources
    return runtime.authorize(root_id=root,user_id=user,subject_id='BIO',course_id=None,
        role='teaching',objective='cell membranes',sources=sources)


def test_persisted_capabilities_scope_file_ids_and_role(runtime):
    s,web,user,headers=runtime
    agent=s.harness.runtime
    current=task(s,user)
    def call(name,arguments=None,**kw):
        return agent.tools.execute(task_id=current['task_id'],user_id=kw.get('user_id',user),name=name,arguments=arguments)
    sources=call('materials.search')
    assert sources and len(sources)<=4
    assert call('materials.read',{'source_id':sources[0]['id']})==sources[0]
    assert isinstance(call('learning.read_progress'),list)
    assert isinstance(call('memory.read'),str)
    for name in ['shell','read_file','mcp.execute','grade','spawn','memory.write']:
        with pytest.raises(ScopeDenied):call(name)
    for path in ['C:/Windows/System32/config/SAM','../secret.md','another-account-source']:
        with pytest.raises(ScopeDenied):call('materials.read',{'source_id':path})
    with pytest.raises(ValueError):call('materials.search',{'limit':5})
    with pytest.raises(ValueError):call('materials.read',{'source_id':sources[0]['id'],'user_id':user})
    with pytest.raises(ScopeDenied):call('memory.read',user_id='other-user')
    forged=dict(current,role='reviewer',root_id='forged-root')
    with pytest.raises(ScopeDenied):agent._check(forged)
    # Legacy internal tool interface also resolves a persisted ID.
    assert agent.tool(forged,'retrieve')==sources
    s.db.execute("UPDATE agent_tasks SET role='reviewer' WHERE task_id=?",(current['task_id'],))
    with pytest.raises(ScopeDenied):call('memory.read')


def test_registry_fences_source_changes_pause_and_completed_tasks(runtime):
    s,web,user,headers=runtime
    current=task(s,user)
    def call():return s.harness.runtime.tools.execute(task_id=current['task_id'],user_id=user,name='materials.search')
    sources=call()
    s.db.execute("UPDATE knowledge_chunks SET content=content || ' Changed.' WHERE chunk_id=?",(sources[0]['id'],))
    with pytest.raises(ScopeDenied):call()
    current=task(s,user)
    s.memory.set_personalization(user,False)
    s.memory.set_personalization(user,True)
    with pytest.raises(ScopeDenied):call()
    current=task(s,user)
    s.db.execute("UPDATE agent_tasks SET status='accepted' WHERE task_id=?",(current['task_id'],))
    with pytest.raises(ScopeDenied):call()


@pytest.mark.parametrize('live',[False,True])
def test_production_vision_cannot_bypass_budget_even_with_credentials(monkeypatch,live):
    def forbidden(*args,**kwargs):raise AssertionError('No HTTP client may be created')
    monkeypatch.setattr('adaptive_backend.illustrations.httpx.Client',forbidden)
    settings=SimpleNamespace(production=True,live_models_enabled=live,
        vision_url='https://provider.example/v1',vision_model='vision',vision_api_key='synthetic-key')
    with pytest.raises(RuntimeError,match='budgeting'):
        explain_illustration(settings,'https://upload.wikimedia.org/image.png','Cells')


def test_development_vision_missing_configuration_still_explains_unavailability(settings):
    with pytest.raises(RuntimeError,match='Configure'):
        explain_illustration(settings,'https://upload.wikimedia.org/image.png','Cells')
