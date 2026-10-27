from dataclasses import replace

import httpx
import pytest

from adaptive_backend.config import Settings
from adaptive_backend.models import ModelGateway, ModelUnavailable

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def _gemini(settings, **overrides):
    values = dict(
        gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_model="gemini-3.1-flash-lite",
        gemini_api_key="test-gemini-key",
        tutor_url=None, tutor_model=None, supervisor_url=None, supervisor_model=None,
        local_model_url=None, mimo_api_key=None,
    )
    values.update(overrides)
    return ModelGateway(replace(settings, **values))


def _provider(monkeypatch, statuses):
    """Answer each request with the next status; record the requests sent."""
    calls = []

    def post(self, url, **kwargs):
        calls.append((url, kwargs))
        status = statuses[len(calls) - 1]
        request = httpx.Request("POST", url)
        if status != 200:
            return httpx.Response(status, json=[{"error": {"code": status}}], request=request)
        body = {"choices": [{"message": {"content": f"reply from {kwargs['json']['model']}"}}]}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "post", post)
    return calls


def test_gemini_settings_read_from_env(monkeypatch):
    monkeypatch.setenv("OVAEL_GEMINI_API_KEY", "test-gemini-key")
    for name in ("OVAEL_GEMINI_BASE_URL", "OVAEL_GEMINI_MODEL", "OVAEL_GEMINI_FALLBACK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    configured = Settings.from_env()
    assert configured.gemini_api_key == "test-gemini-key"
    assert configured.gemini_model == "gemini-3.5-flash-lite"
    assert configured.gemini_fallback_model == "gemini-3.1-flash-lite"
    assert ModelGateway(configured).gemini_available


def test_gemini_main_model_uses_openai_compatible_endpoint(settings, monkeypatch):
    calls = _provider(monkeypatch, [200])
    gateway = _gemini(settings)
    assert gateway.tutor_available
    reply = gateway.route_chat("teaching", system="s", user="u")
    assert reply.provider == "google_gemini"
    assert reply.model == "gemini-3.5-flash-lite"
    url, kwargs = calls[0]
    assert url == ENDPOINT
    assert kwargs["headers"]["Authorization"] == "Bearer test-gemini-key"
    assert "max_tokens" in kwargs["json"] and "max_completion_tokens" not in kwargs["json"]
    assert len(calls) == 1


@pytest.mark.parametrize("status", [404, 429, 503])
def test_gemini_falls_back_once_when_main_model_is_unavailable(settings, monkeypatch, status):
    calls = _provider(monkeypatch, [status, 200])
    reply = _gemini(settings).tutor_chat(system="s", user="u")
    assert reply.model == "gemini-3.1-flash-lite"
    assert [kwargs["json"]["model"] for _, kwargs in calls] == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


@pytest.mark.parametrize("status", [400, 401, 403])
def test_gemini_does_not_fall_back_on_request_or_auth_errors(settings, monkeypatch, status):
    calls = _provider(monkeypatch, [status, 200])
    with pytest.raises(ModelUnavailable):
        _gemini(settings).route_chat("teaching", system="s", user="u")
    assert len(calls) == 1


def test_gemini_without_fallback_sends_one_request(settings, monkeypatch):
    calls = _provider(monkeypatch, [503, 200])
    with pytest.raises(ModelUnavailable):
        _gemini(settings, gemini_fallback_model=None).route_chat("teaching", system="s", user="u")
    assert len(calls) == 1


def test_gemini_is_preferred_over_mimo(settings, monkeypatch):
    calls = _provider(monkeypatch, [200])
    gateway = _gemini(settings, mimo_base_url="https://mimo.example/v1", mimo_model="mimo-v2.5", mimo_api_key="test-mimo-key")
    assert gateway.route_chat("generation", system="s", user="u").provider == "google_gemini"
    assert calls[0][0] == ENDPOINT


def test_gemini_disabled_without_key(settings):
    assert not _gemini(settings, gemini_api_key=None).gemini_available
