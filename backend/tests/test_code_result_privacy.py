"""Hidden test expectations must never reach learners or their stored/echoed state."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from adaptive_backend.app import create_app
from adaptive_backend.subjects.dsa import CodeReviewService
from legacy_helpers import LEGACY_HEADERS, legacy_settings

LEAK = {"index": 0, "expected": 424242, "actual": 7, "class": "boundary_case", "stdout": "HIDDEN-TRACE"}


def _fake_sandbox(monkeypatch):
    class FakeResponse:
        def __init__(self, total): self.total = total
        def raise_for_status(self): pass
        def json(self): return {"status": "ok", "passed": self.total - 1, "failed": 1, "failures": [dict(LEAK)]}

    class FakeClient:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, url, json=None, **k): return FakeResponse(len(json["tests"]["cases"]))

    monkeypatch.setattr("adaptive_backend.subjects.dsa.httpx.Client", FakeClient)


def test_external_sandbox_failures_hide_expected(core, settings, monkeypatch):
    db, *_ = core
    _fake_sandbox(monkeypatch)
    service = CodeReviewService(db, replace(settings, external_sandbox_url="http://sandbox.invalid/run"))
    out = service.evaluate_dynamic("def add(a, b):\n    return a + b\n", {
        "entry_function": "add",
        "cases": [{"args": [1, 2], "expected": 3, "class": "basic"}, {"args": [2, 2], "expected": 4}],
    })
    blob = json.dumps(out["result"])
    assert "424242" not in blob and "HIDDEN-TRACE" not in blob and '"expected"' not in blob and '"actual"' not in blob
    assert out["result"]["failures"] == [{"index": 0, "class": "boundary_case", "kind": "wrong_answer"}]
    assert out["score"] == 0.5


def test_legacy_code_analyze_never_returns_or_stores_expected(settings, monkeypatch):
    _fake_sandbox(monkeypatch)
    app = create_app(legacy_settings(settings, external_sandbox_url="http://sandbox.invalid/run"))
    with TestClient(app, headers=LEGACY_HEADERS) as client:
        s = client.post("/sessions", json={"user_id": "leak-check", "subject_id": "DSA", "source": "code"}).json()
        r = client.post("/code/analyze?run_tests=true&record=true", json={
            "session_id": s["session_id"], "user_id": "leak-check", "subject_id": "DSA",
            "concept_id": "binary_search", "problem_id": "dsa_problem_binary_search",
            "code": "def binary_search(arr, target):\n    return -1\n",
        })
        assert r.status_code == 200, r.text
        body = json.dumps(r.json()["test_summary"])
        assert "424242" not in body and '"expected"' not in body and '"actual"' not in body
        db = app.state.services.db
        stored = " ".join(row["metadata_json"] for row in db.fetchall(
            "SELECT metadata_json FROM learning_events WHERE user_id='leak-check'"))
        assert "test_summary" in stored
        assert "424242" not in stored and "HIDDEN-TRACE" not in stored


def test_snapshot_state_strips_stored_expected(settings):
    app = create_app(settings)
    services = app.state.services
    session = services.memory.start_session(user_id="snap-user", subject_id="DSA", goal=None, source="code")
    legacy_metadata = {"test_summary": {"status": "ok", "passed": 0, "failed": 1, "failures": [dict(LEAK)]}, "kept": "yes"}
    services.db.execute(
        """INSERT INTO learning_events(event_id,session_id,user_id,subject_id,primary_concept_id,concept_ids_json,
           timestamp,activity_type,input_mode,correct,score,evidence_strength,metadata_json)
           VALUES('ev-leak',?,?,?,?,?,?,?,?,?,?,?,?)""",
        (session.session_id, "snap-user", "DSA", "binary_search", '["binary_search"]',
         datetime.now(timezone.utc).isoformat(), "code_submission", "code", 0, 0.0, 1.0, json.dumps(legacy_metadata)),
    )
    snapshot = services.teaching._snapshot_state("snap-user", "DSA")
    blob = json.dumps(snapshot["events"])
    assert "ev-leak" in blob and '"kept": "yes"' in blob
    assert "424242" not in blob and "HIDDEN-TRACE" not in blob and '"expected"' not in blob
