# OVAEL-X Remediation Log

This log documents all defects identified during the full-stack audit, their root causes, the code modifications made, and the regression tests added to prevent future regression.

---

## Remediation 01: Multi-Page PDF OCR Rendering Dependency

- **ID:** REM-01
- **Severity:** P1 (High)
- **Component:** `backend/src/adaptive_backend/documents.py` & `.venv` environment
- **Symptom:** `test_120_page_book_is_rendered_in_bounded_page_chunks` failed with:
  ```
  AssertionError: assert 'failed_retryable' == 'ready_partial'
  ```
- **Root Cause:**
  `pypdfium2` is imported inside `render_pdf_page` to rasterize PDF pages for bounded OCR extraction. Although `pypdfium2>=4,<6` was declared in `pyproject.toml`, it was not present in the active python virtual environment. The resulting `ImportError` was silently swallowed by `except (ImportError, ValueError, RuntimeError, OSError): pass` in `documents.py:309`, leaving all extracted pages empty and causing document status to fall back to `failed_retryable`.
- **Action Taken:**
  Installed `pypdfium2-5.14.0` in `backend/.venv` as required by `pyproject.toml`.
- **Verification:**
  Executed `pytest tests/test_visual_learning.py`. All 5 tests passed cleanly (including 120-page chunk rendering).

---

## Remediation 02: Numeric Assessment Non-Finite Safeguard

- **ID:** REM-02
- **Severity:** P2 (Medium)
- **Component:** `backend/src/adaptive_backend/assessment_evidence.py`
- **Symptom:**
  Numeric assessment validation evaluated `expected`, `tolerance`, and `relative` with `math.isfinite()`, but did not explicitly check the learner's provided `numeric_value` (`val`). If a non-finite float (e.g. `NaN`, `Inf`) bypassed upstream parsing or was constructed programmatically, `math.isclose()` could exhibit undefined evaluation semantics.
- **Root Cause:**
  Omission of `val` in the `all(math.isfinite(v) for v in (expected, tolerance, relative))` condition in `AssessmentEvidenceEngine.evaluate`.
- **Action Taken:**
  Updated line 159 of `assessment_evidence.py`:
  ```python
  if not all(math.isfinite(v) for v in (val, expected, tolerance, relative)) or tolerance < 0 or relative < 0:
      return review("Numeric answer key or tolerance is invalid")
  ```
- **Regression Test:**
  Added `test_assessment_numeric_handles_non_finite_values` in `tests/test_audit_full_project.py`.

---

## Remediation 03: Adaptive IRT Target Difficulty Zero-Division & Math Domain Protection

- **ID:** REM-03
- **Severity:** P2 (Medium)
- **Component:** `backend/src/adaptive_backend/adaptive.py`
- **Symptom:**
  Potential unhandled `ZeroDivisionError` or `ValueError: math domain error` in `AdaptiveEngine._target_difficulty_from_theta`.
- **Root Cause:**
  When `self.policy.target_success` is set to boundary values (such as `1.0` or `0.0`), `logit = math.log(p / (1.0 - p))` evaluates `1.0 / 0.0` or `math.log(0.0)`, throwing an unhandled exception during item selection and difficulty calibration.
- **Action Taken:**
  Clamped `p` to a safe numerical range `[1e-4, 1.0 - 1e-4]`:
  ```python
  def _target_difficulty_from_theta(self, theta: float) -> float:
      p = max(1e-4, min(1.0 - 1e-4, self.policy.target_success))
      logit = math.log(p / (1.0 - p))
      return self._b_to_difficulty(theta - logit / 1.702)
  ```
- **Regression Test:**
  Added `test_adaptive_target_difficulty_handles_extreme_targets` in `tests/test_audit_full_project.py`.

---

## Remediation 04: Matplotlib Resource Leak Prevention in Causal Gap Plotting

- **ID:** REM-04
- **Severity:** P2 (Medium)
- **Component:** `backend/src/adaptive_backend/api_v1.py`
- **Symptom:**
  Process-level memory leak if matplotlib rendering or saving throws an unhandled error inside `causal_gap_plot`.
- **Root Cause:**
  `plt.subplots()` created a new figure, but `plt.close(fig)` was executed sequentially after `fig.savefig()`. If rasterization or image streaming failed, `plt.close(fig)` was never called, leaving the figure attached to matplotlib's global state.
- **Action Taken:**
  Enclosed the figure rendering and export in a `try...finally` construct:
  ```python
  fig, ax = plt.subplots(figsize=(10, 4.8), facecolor="#f7f6f1")
  try:
      # ... render plot elements ...
      out = BytesIO()
      fig.savefig(out, format="png", dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
  finally:
      plt.close(fig)
  ```
- **Regression Test:**
  Added `test_causal_gap_plot_closes_figures` in `tests/test_audit_full_project.py`.

---

## Remediation 05: Idempotency Key Generation Fallback in Frontend API Client

- **ID:** REM-05
- **Severity:** P2 (Medium)
- **Component:** `frontend/src/api.ts`
- **Symptom:**
  Runtime exception if `crypto.randomUUID()` is called in an unsupported browser, non-secure origin, or restricted embedded web view.
- **Root Cause:**
  `crypto.randomUUID()` was called unconditionally on non-GET mutations without a runtime feature detection fallback.
- **Action Taken:**
  Updated `frontend/src/api.ts` to verify `crypto.randomUUID` availability before invocation, providing a deterministic pseudo-random timestamp fallback:
  ```typescript
  headers["Idempotency-Key"] =
    idempotencyKey ||
    (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`);
  ```
- **Verification:**
  Rebuilt the frontend using `npm run build` and executed `npm run test:contracts`.
