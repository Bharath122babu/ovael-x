from adaptive_backend.harness.providers import ModelGateway
from adaptive_backend.harness.providers import ModelUnavailable, ModelReply
from dataclasses import replace
import httpx
import pytest


def test_gemini_compatible_endpoint_keeps_its_version_path():
    assert ModelGateway._endpoint(
        'https://generativelanguage.googleapis.com/v1beta/openai/', 'chat/completions'
    ) == 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'


def test_existing_provider_endpoint_conventions_remain_supported():
    for base, expected in [
        ('https://example.test', 'https://example.test/v1/chat/completions'),
        ('https://example.test/v1', 'https://example.test/v1/chat/completions'),
        ('https://example.test/api/v1/', 'https://example.test/api/v1/chat/completions'),
        ('https://example.test/chat/completions', 'https://example.test/chat/completions'),
    ]:
        assert ModelGateway._endpoint(base, 'chat/completions') == expected


@pytest.mark.parametrize('status,expected', [(404, 2), (429, 2), (503, 2), (401, 1), (403, 1)])
def test_fallback_is_bounded_and_does_not_mask_auth_errors(settings, monkeypatch, status, expected):
    gateway = ModelGateway(replace(settings, tutor_url='https://example.test/v1', tutor_model='primary',
                                   tutor_fallback_models=('secondary', 'secondary')))
    attempts = []
    def call(**kwargs):
        attempts.append(kwargs['model'])
        if len(attempts) == 1:
            response = httpx.Response(status, request=httpx.Request('POST', 'https://example.test/v1'))
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as cause:
                raise ModelUnavailable('provider failure') from cause
        return ModelReply(text='ok', model=kwargs['model'], provider='test')
    monkeypatch.setattr(gateway, '_chat', call)
    if expected == 1:
        with pytest.raises(ModelUnavailable):
            gateway.tutor_chat(system='test', user='test')
    else:
        assert gateway.tutor_chat(system='test', user='test').model == 'secondary'
    assert len(attempts) == expected


def test_budget_failure_does_not_try_fallback(settings, monkeypatch):
    gateway = ModelGateway(replace(settings, tutor_url='https://example.test/v1', tutor_model='primary',
                                   tutor_fallback_models=('secondary',)))
    attempts = []
    def denied(**kwargs):
        attempts.append(kwargs['model'])
        raise ModelUnavailable('budget exhausted')
    monkeypatch.setattr(gateway, '_chat', denied)
    with pytest.raises(ModelUnavailable):
        gateway.tutor_chat(system='test', user='test')
    assert attempts == ['primary']


def test_json_requests_use_provider_json_mode_without_affecting_plain_chat(settings, monkeypatch):
    import json
    original_client = httpx.Client
    bodies = []
    def respond(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={'choices': [{'message': {'content': '{"answer":"ok"}'}}]})
    monkeypatch.setattr(httpx, 'Client', lambda **kwargs: original_client(transport=httpx.MockTransport(respond)))
    gateway = ModelGateway(replace(settings, tutor_url='https://example.test/v1', tutor_model='primary'))
    assert gateway.route_json('teaching', system='test', payload={}) == {'answer': 'ok'}
    gateway.route_chat('teaching', system='test', user='plain')
    assert bodies[0]['response_format'] == {'type': 'json_object'}
    assert 'response_format' not in bodies[1]


def test_citation_labels_resolve_only_to_unique_authorized_identifiers():
    from adaptive_backend.harness.actions import canonical_citations
    sources = [{'id': 'allowed-one', 'citation': 'Source page 1'}]
    assert canonical_citations(['Source page 1', 'allowed-one'], sources) == ['allowed-one', 'allowed-one']
    with pytest.raises(ValueError):
        canonical_citations(['Source page'], sources)
    with pytest.raises(ValueError):
        canonical_citations(['Source page 1'], sources + [{'id': 'allowed-two', 'citation': 'Source page 1'}])


def test_fallback_reserves_its_own_call_and_review_reuses_the_working_model(core, settings, monkeypatch):
    from adaptive_backend.harness.budget import ACTIVE_ROOT, ACTIVE_BUDGET, BudgetLedger, SemanticBudget
    import adaptive_backend.harness.providers as providers
    ledger = BudgetLedger(core[0], settings)
    ledger.open(root_id='fallback-proof', user_id='test', request_hash='proof', calls=3)
    budget = SemanticBudget(3, ledger=ledger, root_id='fallback-proof')
    gateway = ModelGateway(replace(settings, tutor_url='https://example.test/v1', tutor_model='missing',
                                   tutor_fallback_models=('working',)))
    models = []
    def send(endpoint, headers, body, seconds):
        models.append(body['model'])
        if body['model'] == 'missing':
            httpx.Response(404, request=httpx.Request('POST', endpoint)).raise_for_status()
        return {'choices': [{'message': {'content': '{"supported":true}'}}]}
    monkeypatch.setattr(providers, 'bounded_request', send)
    root_token = ACTIVE_ROOT.set((ledger, 'fallback-proof'))
    budget_token = ACTIVE_BUDGET.set(None)
    try:
        assert budget.take('draft', route='generation')
        gateway.route_json('generation', system='draft', payload={})
        assert budget.take('review', route='validation')
        gateway.route_json('validation', system='review', payload={})
        assert models == ['missing', 'working', 'working']
        assert budget.used == ledger.snapshot('fallback-proof')['used_calls'] == 3
        assert not budget.take('extra', route='generation')
    finally:
        ACTIVE_ROOT.reset(root_token)
        ACTIVE_BUDGET.reset(budget_token)
