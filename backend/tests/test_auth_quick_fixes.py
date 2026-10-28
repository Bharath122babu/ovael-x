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


def _teacher_with_course(settings, tmp_path: Path, **overrides):
    cfg = replace(settings, storage_dir=tmp_path / "uploads", auth_secret="s" * 48, max_upload_bytes=1024 * 1024, **overrides)
    client = TestClient(create_app(cfg))
    r = client.post("/v1/auth/register", json={"username": "up_teacher", "password": PASSWORD, "role": "teacher"})
    assert r.status_code == 200, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    course = client.post(
        "/v1/courses", headers=headers,
        json={"name": "Neuro", "subject_name": "Anatomy", "course_kind": "class"},
    ).json()
    return client, headers, course["course_id"]


def _zip(entries: dict[str, bytes], compress: bool = False) -> bytes:
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buf.getvalue()


def test_oversized_document_is_413_with_the_configured_limit(settings, tmp_path):
    client, headers, cid = _teacher_with_course(settings, tmp_path)
    with client:
        big = b"a" * int(1.1 * 1024 * 1024)
        r = client.post(
            f"/v1/documents/upload?course_id={cid}", headers=headers,
            files={"file": ("big.txt", big, "text/plain")},
        )
        assert r.status_code == 413, r.text
        assert "1 MiB" in r.text
        assert "100 MiB" not in r.text


def test_oversized_package_is_413(settings, tmp_path):
    client, headers, cid = _teacher_with_course(settings, tmp_path)
    with client:
        package = _zip({"notes.txt": b"x" * int(1.1 * 1024 * 1024)})
        r = client.post(
            f"/v1/courses/{cid}/package", headers=headers,
            files={"file": ("big.zip", package, "application/zip")},
        )
        assert r.status_code == 413, r.text
        assert "1 MiB" in r.text


def test_package_entry_over_entry_limit_is_413(settings, tmp_path, monkeypatch):
    from adaptive_backend.course_runtime import CourseIntelligenceService

    monkeypatch.setattr(CourseIntelligenceService, "MAX_SINGLE_ENTRY", 100)
    client, headers, cid = _teacher_with_course(settings, tmp_path)
    with client:
        package = _zip({"notes.txt": b"x" * 500}, compress=True)
        r = client.post(
            f"/v1/courses/{cid}/package", headers=headers,
            files={"file": ("small.zip", package, "application/zip")},
        )
        assert r.status_code == 413, r.text


def test_invalid_zip_package_is_400(settings, tmp_path):
    client, headers, cid = _teacher_with_course(settings, tmp_path)
    with client:
        r = client.post(
            f"/v1/courses/{cid}/package", headers=headers,
            files={"file": ("bad.zip", b"not a zip", "application/zip")},
        )
        assert r.status_code == 400, r.text


def _mcp_headers(client: TestClient, headers):
    con = client.post(
        "/v1/connections/mcp",
        headers=headers,
        json={"client_name": "Claude", "scopes": sorted([
            "learning.context.read",
            "learning.map.read",
            "learning.materials.search",
            "learning.session.create",
            "learning.session.interact",
        ])},
    ).json()
    return {"Authorization": f"Bearer {con['access_token']}"}


def _rpc_error(client, mh, body, code):
    r = client.post("/mcp-legacy", headers=mh, json=body)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["jsonrpc"] == "2.0"
    assert payload["error"]["code"] == code, payload
    return payload


@pytest.mark.parametrize(
    "body,code",
    [
        ([], -32600),
        ({"jsonrpc": "2.0", "id": 1, "method": 5}, -32600),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": "oops"}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_learning_context", "arguments": []}}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "begin_teaching_session", "arguments": {}}}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_learning_material", "arguments": {"query": "x", "limit": "many"}}}, -32602),
    ],
)
def test_malformed_mcp_legacy_requests_get_jsonrpc_errors(settings, tmp_path, body, code):
    app, client = _client(settings, tmp_path)
    with client:
        _, headers = _register(client)
        mh = _mcp_headers(client, headers)
        payload = _rpc_error(client, mh, body, code)
        if isinstance(body, list) or not isinstance(body.get("method"), str):
            assert payload["id"] is None
