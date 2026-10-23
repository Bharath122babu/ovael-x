from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from adaptive_backend.app import create_app
from legacy_helpers import LEGACY_ADMIN_KEY, LEGACY_API_KEY, LEGACY_HEADERS, legacy_settings

LEGACY_PATHS = [("get", "/subjects"), ("post", "/sessions"), ("post", "/events"), ("get", "/memory/map")]


def _register(client: TestClient, name: str = "real-account") -> str:
    r = client.post("/v1/auth/register", json={"username": name, "password": "correct-horse-battery"})
    assert r.status_code == 200, r.text
    return r.json()["user_id"]


def test_legacy_routes_absent_by_default(settings):
    app = create_app(settings)  # debug=True in the fixture must not matter
    with TestClient(app) as client:
        for method, path in LEGACY_PATHS:
            assert getattr(client, method)(path).status_code == 404, path
        assert client.get("/health").status_code == 200
        assert client.get("/v1/health").status_code == 200


def test_legacy_enabled_requires_key_even_in_debug(settings):
    app = create_app(legacy_settings(settings, debug=True))
    with TestClient(app) as client:
        assert client.get("/subjects").status_code == 401
        assert client.get("/subjects", headers={"Authorization": "Bearer wrong-key-0000000000"}).status_code == 401
        ok = client.get("/subjects", headers={"Authorization": f"Bearer {LEGACY_API_KEY}"})
        assert ok.status_code == 200


def test_legacy_enable_without_key_fails_fast(settings):
    with pytest.raises(ValueError, match="ADAPTIVE_API_KEY"):
        create_app(replace(settings, enable_legacy_api=True))


def test_loopback_client_not_trusted(settings):
    app = create_app(legacy_settings(settings, debug=False))
    with TestClient(app, client=("127.0.0.1", 5000)) as client:
        assert client.get("/subjects").status_code == 401


def test_debug_does_not_bypass_admin(settings):
    app = create_app(legacy_settings(settings, debug=True, admin_api_key=None))
    with TestClient(app, headers={"Authorization": f"Bearer {LEGACY_API_KEY}"}) as client:
        r = client.post("/subjects/packs", json={
            "subject_id": "AUTHX", "name": "Auth X",
            "concepts": [{"concept_id": "authx_c1", "name": "Concept"}], "edges": [], "questions": [],
        })
        assert r.status_code == 403


def test_legacy_rejects_real_account_ids(settings):
    app = create_app(legacy_settings(settings))
    with TestClient(app, headers=LEGACY_HEADERS) as client:
        uid = _register(client)
        for victim in (uid, "lf:someone:session"):
            assert client.post("/sessions", json={"user_id": victim, "subject_id": "DSA", "source": "text"}).status_code == 403
            assert client.get("/memory/map", params={"user_id": victim}).status_code == 403
            assert client.request("DELETE", "/memory", json={"user_id": victim, "delete_all": True}).status_code == 403
            assert client.get(f"/diagnosis/{victim}/binary_search").status_code == 403
            assert client.post("/events", json={
                "session_id": "s", "user_id": victim, "subject_id": "DSA", "concept_ids": ["binary_search"],
                "primary_concept_id": "binary_search", "activity_type": "answer", "correct": True,
            }).status_code == 403
        assert client.post("/sessions", json={"user_id": "api-user", "subject_id": "DSA", "source": "text"}).status_code == 200


def test_docs_hidden_without_debug_or_key(settings):
    app = create_app(replace(settings, debug=False))
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    keyed = create_app(legacy_settings(settings, debug=False))
    with TestClient(keyed) as client:
        assert client.get("/openapi.json").status_code == 401
        assert client.get("/openapi.json", headers=LEGACY_HEADERS).status_code == 200
