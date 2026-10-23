"""The local code runner must not let submitted code decide its own grade."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from adaptive_backend.subjects.dsa import CodeReviewService

SENTINEL = "SENTINEL-EXPECTED-9f3a"


@pytest.fixture
def runner(core, settings):
    db, *_ = core
    return CodeReviewService(db, replace(settings, allow_local_code_execution=True))


def spec(*cases, entry="add"):
    return {"entry_function": entry, "cases": [dict(c) for c in cases]}


ADD_CASES = (
    {"args": [1, 2], "expected": 3, "class": "basic"},
    {"args": [5, 5], "expected": 10, "class": "basic"},
)


def test_correct_solution_passes(runner):
    out = runner.evaluate_dynamic("def add(a, b):\n    return a + b\n", spec(*ADD_CASES))
    assert out["score"] == 1.0 and out["correct"] is True
    half = runner.evaluate_dynamic("def add(a, b):\n    return 3\n", spec(*ADD_CASES))
    assert half["score"] == 0.5 and half["correct"] is False


def test_wrong_solution_fails(runner):
    out = runner.evaluate_dynamic("def add(a, b):\n    return 0\n", spec(*ADD_CASES))
    assert out["score"] == 0.0


def test_forged_summary_via_os_write_and_exit_fails(runner):
    code = (
        "import os\n"
        "def add(a, b):\n"
        "    os.write(1, b'{\"status\":\"ok\",\"passed\":99,\"failed\":0,\"failures\":[]}')\n"
        "    os._exit(0)\n"
    )
    out = runner.evaluate_dynamic(code, spec(*ADD_CASES))
    assert out["score"] == 0.0 and out["correct"] is False


def test_forged_summary_at_import_time_fails(runner):
    code = (
        "import os\n"
        "os.write(1, b'{\"status\":\"ok\",\"passed\":2,\"failed\":0,\"failures\":[]}')\n"
        "os._exit(0)\n"
        "def add(a, b):\n    return a + b\n"
    )
    out = runner.evaluate_dynamic(code, spec(*ADD_CASES))
    assert out["score"] == 0.0


def test_eq_override_object_cannot_pass(runner):
    code = (
        "class Always:\n"
        "    def __eq__(self, other):\n        return True\n"
        "    __hash__ = None\n"
        "def add(a, b):\n    return Always()\n"
    )
    out = runner.evaluate_dynamic(code, spec(*ADD_CASES))
    assert out["score"] == 0.0


def test_forged_marker_with_wrong_count_rejected(runner):
    code = (
        "import json, os, sys\n"
        "MARK = getattr(sys.modules['__main__'], 'MARK', '')\n"
        "def add(a, b):\n"
        "    line = MARK + json.dumps({'results': [{'index': 0, 'kind': 'value', 'actual': 3}]})\n"
        "    os.write(1, (line + '\\n').encode())\n"
        "    os._exit(0)\n"
    )
    out = runner.evaluate_dynamic(code, spec(*ADD_CASES))
    assert out["score"] == 0.0


def test_child_cannot_read_expected(runner):
    code = (
        "def leak():\n"
        "    text = open('harness.py', encoding='utf-8').read()\n"
        "    needle = 'SENTINEL-EXPECTED-' + '9f3a'\n"
        "    return needle if needle in text else 'absent'\n"
    )
    out = runner.evaluate_dynamic(code, spec({"args": [], "expected": SENTINEL}, entry="leak"))
    assert out["score"] == 0.0, "expected values must never be written into the child's files"


def test_bool_is_not_equal_to_int(runner):
    out = runner.evaluate_dynamic(
        "def f():\n    return True\n", spec({"args": [], "expected": 1}, entry="f"))
    assert out["score"] == 0.0
    out = runner.evaluate_dynamic(
        "def f():\n    return 1\n", spec({"args": [], "expected": True}, entry="f"))
    assert out["score"] == 0.0
    out = runner.evaluate_dynamic(
        "def f():\n    return 2.0\n", spec({"args": [], "expected": 2}, entry="f"))
    assert out["score"] == 1.0


def test_runtime_error_has_no_stderr(runner):
    out = runner.evaluate_dynamic(
        "raise RuntimeError('SECRET-LOCATION-/srv/data')\n", spec(*ADD_CASES))
    assert out["score"] == 0.0
    assert "SECRET-LOCATION" not in json.dumps(out)


def test_exception_in_case_is_a_failure_without_leaking_expected(runner):
    out = runner.evaluate_dynamic(
        "def add(a, b):\n    raise ValueError('boom')\n", spec(*ADD_CASES))
    assert out["score"] == 0.0
    assert "10" not in json.dumps(out["result"].get("failures", [])).replace('"index"', "")


def test_external_sandbox_count_mismatch_rejected(core, settings, monkeypatch):
    db, *_ = core

    class FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {"status": "ok", "passed": 99, "failed": 0, "failures": []}

    class FakeClient:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, *a, **k): return FakeResponse()

    monkeypatch.setattr("adaptive_backend.subjects.dsa.httpx.Client", FakeClient)
    service = CodeReviewService(db, replace(settings, external_sandbox_url="http://sandbox.invalid/run"))
    out = service.evaluate_dynamic("def add(a, b):\n    return 0\n", spec(*ADD_CASES))
    assert out["score"] == 0.0
