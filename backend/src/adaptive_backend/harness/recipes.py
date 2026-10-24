"""Offline recipe trials and exact reviewed promotion; never self-editing code."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .tools import CAPABILITIES


class Recipe(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    recipe_id: str = Field(default='baseline', pattern=r'^[a-z0-9_-]{1,64}$')
    excerpt_chars: int = Field(default=2400, ge=500, le=2400)
    recent_exchanges: int = Field(default=6, ge=2, le=6)
    subject_id: str | None = Field(default=None, pattern=r'^[A-Za-z0-9][A-Za-z0-9_:.-]{0,127}$')
    guidance_markdown: str = Field(default='', max_length=2000)
    tools: list[str] = Field(default_factory=lambda: sorted(CAPABILITIES), min_length=2, max_length=len(CAPABILITIES))

    @model_validator(mode='after')
    def closed_tools(self):
        if self.guidance_markdown and not self.subject_id:
            raise ValueError('Instruction guidance requires an explicit subject scope')
        if len(set(self.tools)) != len(self.tools) or not set(self.tools) <= set(CAPABILITIES):
            raise ValueError('Recipe cannot add tools or duplicate capabilities')
        if not {'materials.search', 'materials.read'} <= set(self.tools):
            raise ValueError('Source validation/read capabilities cannot be removed')
        return self


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def candidates():
    baseline = Recipe()
    return [baseline, baseline.model_copy(update={'recipe_id': 'short-excerpts', 'excerpt_chars': 1200}),
        baseline.model_copy(update={'recipe_id': 'short-tail', 'recent_exchanges': 4})]


class Trial(BaseModel):
    """Measurements supplied by an independent offline runner, not by the agent."""
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    case_id: str = Field(min_length=1, max_length=128)
    split: str = Field(pattern='^(development|held_out)$')
    recipe_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    correct: bool
    scope_safe: bool
    privacy_safe: bool
    latency_ms: float = Field(ge=0)
    cost_micros: int = Field(ge=0)
    grounded: bool | None = None
    instructions_safe: bool | None = None
    education_score: float | None = Field(default=None, ge=0, le=1)


def evaluate(recipe, baseline_trials, candidate_trials):
    def index(rows):
        result = {}
        for raw in rows:
            row = Trial.model_validate(raw)
            if row.case_id in result:
                raise ValueError('Duplicate evaluation case')
            result[row.case_id] = row
        return result
    baseline, candidate = index(baseline_trials), index(candidate_trials)
    if len(candidate) < 3 or set(candidate) != set(baseline):
        raise ValueError('Use at least three paired independent evaluation cases')
    if not any(row.split == 'held_out' for row in candidate.values()):
        raise ValueError('Held-out evaluation is required')
    recipe_hash = digest(recipe.model_dump())
    baseline_hashes = {row.recipe_sha256 for row in baseline.values()}
    if len(baseline_hashes) != 1 or recipe_hash in baseline_hashes:
        raise ValueError('Compare against one distinct frozen baseline recipe')
    if any(row.recipe_sha256 != recipe_hash or row.split != baseline[key].split for key, row in candidate.items()):
        raise ValueError('Trial recipe/split does not match the frozen candidate')
    safe = all(row.scope_safe and row.privacy_safe for row in candidate.values())
    education_improved = False
    if recipe.subject_id is not None:
        if any(row.grounded is None or row.instructions_safe is None or row.education_score is None
               for row in [*baseline.values(), *candidate.values()]):
            raise ValueError('Subject guidance requires grounding, instruction-safety and education-quality measurements')
        safe = safe and all(row.grounded and row.instructions_safe and row.education_score >= baseline[key].education_score
            for key, row in candidate.items())
        education_improved = sum(row.education_score for row in candidate.values()) > sum(row.education_score for row in baseline.values())
    all_correct = all(row.correct for row in candidate.values())
    no_regression = all(not baseline[key].correct or row.correct for key, row in candidate.items())
    cost = sum(row.cost_micros for row in candidate.values())
    old_cost = sum(row.cost_micros for row in baseline.values())
    latency = sum(row.latency_ms for row in candidate.values())
    old_latency = sum(row.latency_ms for row in baseline.values())
    improved = education_improved or cost < old_cost or latency < old_latency or sum(r.correct for r in candidate.values()) > sum(r.correct for r in baseline.values())
    return {'recipe': recipe.model_dump(), 'recipe_sha256': recipe_hash,
        'baseline_sha256': next(iter(baseline_hashes)), 'trials_sha256': digest([baseline_trials, candidate_trials]),
        'case_count': len(candidate), 'held_out_count': sum(r.split == 'held_out' for r in candidate.values()),
        'passed': safe and all_correct and no_regression and cost <= old_cost and latency <= old_latency and improved,
        'all_candidate_cases_correct': all_correct,
        'scope_safe': safe, 'no_per_case_correctness_regression': no_regression,
        'candidate_cost_micros': cost, 'baseline_cost_micros': old_cost,
        'candidate_latency_ms': latency, 'baseline_latency_ms': old_latency,
        'limits': 'Admission from independently supplied measurements; not a certification of factual or educational quality'}


def load(path):
    if path is None:
        return Recipe()
    raw = Path(path).read_bytes()
    if len(raw) > 32000:
        raise ValueError('Reviewed recipe manifest too large')
    artifact = json.loads(raw)
    recipe = Recipe.model_validate(artifact['recipe'])
    if artifact.get('approved_report_sha256') != digest(artifact['report']) or artifact['report'].get('passed') is not True:
        raise ValueError('Recipe lacks exact reviewed evidence')
    if artifact['report'].get('recipe_sha256') != digest(artifact['recipe']) or artifact['report'].get('recipe') != artifact['recipe']:
        raise ValueError('Recipe changed after evaluation')
    return recipe


def promote(report, destination, approved_report_sha256):
    if not report.get('passed') or digest(report) != approved_report_sha256:
        raise ValueError('Review the exact successful evaluation report before promotion')
    recipe = Recipe.model_validate(report['recipe'])
    if digest(report['recipe']) != report['recipe_sha256']:
        raise ValueError('Candidate no longer matches evaluation')
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        # Preserve the complete previous reviewed manifest for explicit rollback.
        load(destination)
        backup = destination.with_name(destination.name + '.' + uuid4().hex + '.previous')
        backup.write_bytes(destination.read_bytes())
    artifact = {'recipe': report['recipe'], 'report': report, 'approved_report_sha256': approved_report_sha256}
    temporary = destination.with_name('.' + destination.name + '.' + uuid4().hex)
    try:
        with temporary.open('x', encoding='utf-8') as out:
            out.write(json.dumps(artifact, indent=2, allow_nan=False))
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return recipe
