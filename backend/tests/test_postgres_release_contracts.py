"""Execute existing release contracts against an isolated real PostgreSQL schema."""
from dataclasses import replace

import pytest

import test_release_core as contracts

pytest_plugins=['test_production_memory']


@pytest.mark.parametrize('contract',[
    'test_auth_register_login_and_me',
    'test_auth_recovery_rotates_key_and_revokes_sessions',
    'test_course_isolation',
    'test_streamed_document_upload_and_duplicate',
    'test_dynamic_teaching_session_not_question_bank',
    'test_learning_turn_idempotency',
    'test_mcp_context_tools_and_scopes',
    'test_uploaded_rag_is_owner_scoped',
])
def test_existing_contract_on_postgres(runtime,tmp_path,contract):
    s,_,_,_=runtime
    if s.db.dialect!='postgresql':
        pytest.skip('This additional contract specifically covers PostgreSQL')
    cfg=replace(s.settings,agent_execution_enabled=False)
    getattr(contracts,contract)(cfg,tmp_path)
