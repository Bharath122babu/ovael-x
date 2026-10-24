"""Finite-grid Bayesian IRT posterior; retain shape between observations."""
import json
import math

from .evidence_math import finite, probability


def normalize(values):
    if not values or not all(math.isfinite(v) for v in values):
        raise ValueError('Invalid IRT posterior weights')
    peak = max(values)
    total = sum(math.exp(value - peak) for value in values)
    normalizer = peak + math.log(total)
    return [value - normalizer for value in values]


def prior(grid, mean, variance):
    mean, variance = finite(mean, 'IRT prior mean'), finite(variance, 'IRT prior variance')
    if variance <= 0:
        raise ValueError('IRT prior variance must be positive')
    return normalize([-.5 * (point - mean) ** 2 / variance for point in grid])


def observe(grid, logs, *, b, a, c, score, weight):
    score, weight = finite(score, 'IRT score'), finite(weight, 'IRT evidence weight')
    if not 0 <= score <= 1 or not 0 <= weight <= 1 or len(logs) != len(grid):
        raise ValueError('Invalid IRT observation or posterior shape')
    if weight <= 1e-6:
        return logs[:]
    result = []
    for theta, old in zip(grid, logs, strict=True):
        p = max(1e-12, min(1 - 1e-12, probability(theta, b, a, c)))
        result.append(old + weight * (score * math.log(p) + (1 - score) * math.log1p(-p)))
    return normalize(result)


def moments(grid, logs):
    weights = [math.exp(value) for value in normalize(logs)]
    mean = sum(theta * weight for theta, weight in zip(grid, weights, strict=True))
    variance = sum((theta - mean) ** 2 * weight for theta, weight in zip(grid, weights, strict=True))
    return mean, max(variance, 1e-9)


def persist(conn, state, now):
    if state.posterior_log_weights is None:
        return
    conn.execute('''INSERT INTO adaptive_posteriors(user_id,subject_id,concept_id,model_version,log_weights_json,updated_at)
        VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,subject_id,concept_id) DO UPDATE SET
        model_version=excluded.model_version,log_weights_json=excluded.log_weights_json,updated_at=excluded.updated_at''',
        (state.user_id, state.subject_id, state.concept_id, state.posterior_model_version,
         json.dumps(state.posterior_log_weights, allow_nan=False, separators=(',', ':')), now))
