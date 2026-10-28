from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adaptive_backend.app import create_app
from adaptive_backend.auth import AuthError
from adaptive_backend.mcp_server import MCPAuthError

PASSWORD = "correct horse battery staple"


def _client(settings, tmp_path: Path):
    cfg = replace(settings, storage_dir=tmp_path / "uploads", auth_secret="s" * 48)
    app = create_app(cfg)
    return app, TestClient(app)


def _register(client: TestClient, username: str = "learner01"):
    r = client.post("/v1/auth/register", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    data = r.json()
    return data, {"Authorization": f"Bearer {data['access_token']}"}


def test_password_change_revokes_mcp_connections_and_handoffs(settings, tmp_path):
    app, client = _client(settings, tmp_path)
    with client:
        data, headers = _register(client)
        con = client.post(
            "/v1/connections/mcp",
            headers=headers,
            json={"client_name": "Claude", "scopes": ["learning.context.read"]},
        ).json()
        mcp = app.state.services.mcp
        assert mcp.authenticate(con["access_token"])
        app.state.services.db.execute(
            "INSERT INTO handoff_tokens(token_hash,user_id,teaching_session_id,created_at,expires_at) VALUES(?,?,?,?,?)",
            ("h" * 64, data["user_id"], "s1", "2026-01-01T00:00:00+00:00", "2099-01-01T00:00:00+00:00"),
        )

        r = client.post(
            "/v1/auth/change-password",
            headers=headers,
            json={"current_password": PASSWORD, "new_password": "another long passphrase 42"},
        )
        assert r.status_code == 200, r.text

        with pytest.raises(MCPAuthError):
            mcp.authenticate(con["access_token"])
        left = app.state.services.db.fetchone(
            "SELECT COUNT(*) AS n FROM handoff_tokens WHERE user_id=?", (data["user_id"],)
        )
        assert left["n"] == 0
        assert client.get("/v1/auth/me", headers=headers).status_code == 200


def test_concurrent_duplicate_registration_is_a_clean_error(settings, tmp_path, monkeypatch):
    app, client = _client(settings, tmp_path)
    with client:
        _register(client, "dupe-user")
        db = app.state.services.db
        real = db.fetchone

        def blind_precheck(sql, params=()):
            if "FROM users WHERE username" in sql and "COLLATE NOCASE" in sql and not getattr(blind_precheck, "used", False):
                blind_precheck.used = True
                return None
            return real(sql, params)

        monkeypatch.setattr(db, "fetchone", blind_precheck)
        with pytest.raises(AuthError, match="already registered"):
            app.state.services.auth.register("dupe-user", PASSWORD)

        blind_precheck.used = False
        r = client.post("/v1/auth/register", json={"username": "dupe-user", "password": PASSWORD})
        assert r.status_code == 400, r.text
