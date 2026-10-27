import math
from io import BytesIO
import pytest
from starlette.testclient import TestClient

from adaptive_backend.app import create_app
from adaptive_backend.adaptive import AdaptiveEngine, AdaptivePolicy
from adaptive_backend.assessment_evidence import (
    AssessmentEvidenceEngine,
    AnswerSubmission,
    EvidencePart,
)

def register_user(client, username="learner1", password="TestPassword123!", role="learner"):
    resp = client.post("/v1/auth/register", json={
        "username": username,
        "password": password,
        "role": role,
    })
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}


def test_adaptive_target_difficulty_handles_extreme_targets(settings):
    app = create_app(settings)
    engine = app.state.services.adaptive
    
    # Test boundary and extreme values of target_success
    for extreme_p in [0.0, 1.0, 0.00000001, 0.99999999]:
        engine.policy = AdaptivePolicy(target_success=extreme_p)
        if extreme_p in {0., 1.}:
            with pytest.raises(ValueError):
                engine._target_difficulty_from_theta(0.0)
            continue
        diff = engine._target_difficulty_from_theta(0.0)
        assert math.isfinite(diff)
        assert 0.0 <= diff <= 1.0


def test_assessment_numeric_handles_non_finite_values():
    engine = AssessmentEvidenceEngine(semantic=None)
    item = {
        "answer_type": "numeric",
        "answer_key": 42.0,
        "absolute_tolerance": 0.01,
        "relative_tolerance": 0.001,
    }
    
    # 1. Finite correct value
    sub_valid = AnswerSubmission(parts=[
        EvidencePart(modality="numeric", numeric_value=42.0)
    ])
    res_valid = engine.evaluate(item, sub_valid)
    assert res_valid.status == "graded"
    assert res_valid.score == 1.0
    assert res_valid.correct is True

    # 2. Non-finite values in key or tolerance
    item_bad_key = dict(item, answer_key="NaN")
    res_bad_key = engine.evaluate(item_bad_key, sub_valid)
    assert res_bad_key.status == "needs_review"
    assert "invalid" in res_bad_key.needs_review_reason.lower()

    item_inf_tol = dict(item, absolute_tolerance=float("inf"))
    res_inf_tol = engine.evaluate(item_inf_tol, sub_valid)
    assert res_inf_tol.status == "needs_review"
    assert "invalid" in res_inf_tol.needs_review_reason.lower()


def test_assessment_boolean_rejects_string_keys():
    engine = AssessmentEvidenceEngine(semantic=None)
    # Correct boolean key
    item_bool = {"answer_type": "boolean", "answer_key": False}
    sub = AnswerSubmission(parts=[EvidencePart(modality="text", text="false")])
    res = engine.evaluate(item_bool, sub)
    assert res.status == "graded"
    assert res.score == 1.0
    assert res.correct is True

    # Invalid string key "false"
    item_str_key = {"answer_type": "boolean", "answer_key": "false"}
    res_str = engine.evaluate(item_str_key, sub)
    assert res_str.status == "needs_review"
    assert "ambiguous" in res_str.needs_review_reason.lower()


def test_tenant_isolation_on_courses_and_documents(settings):
    app = create_app(settings)
    with TestClient(app) as client:
        # User 1 registers and creates a course
        h1 = register_user(client, "user_alpha_1", "SecretPass123!", "learner")
        course_resp = client.post("/v1/courses", headers=h1, json={
            "name": "Alpha Private Course",
            "course_kind": "personal",
        })
        assert course_resp.status_code == 200, course_resp.text
        course_id = course_resp.json()["course_id"]

        # User 2 registers
        h2 = register_user(client, "user_beta_2", "SecretPass123!", "learner")

        # User 2 cannot access user 1's course
        get_resp = client.get(f"/v1/courses/{course_id}", headers=h2)
        assert get_resp.status_code == 404

        # User 2 cannot patch user 1's course
        patch_resp = client.patch(f"/v1/courses/{course_id}", headers=h2, json={
            "name": "Hacked Title",
        })
        assert patch_resp.status_code == 404

        # User 2 cannot delete user 1's course
        del_resp = client.delete(f"/v1/courses/{course_id}", headers=h2)
        assert del_resp.status_code == 404

        # User 2 cannot access teacher endpoints without teacher role
        teacher_resp = client.get(f"/v1/teacher/courses/{course_id}/gaps", headers=h2)
        assert teacher_resp.status_code == 403


def test_causal_gap_plot_closes_figures(settings):
    import matplotlib.pyplot as plt
    app = create_app(settings)
    with TestClient(app) as client:
        h = register_user(client, "causal_tester", "SecretPass123!", "learner")
        
        # Request plot for non-existent case -> 404
        resp = client.get("/v1/gaps/causal/non_existent_case_123/plot.png", headers=h)
        assert resp.status_code == 404
        # Verify no open figures remain in matplotlib
        assert len(plt.get_fignums()) == 0
