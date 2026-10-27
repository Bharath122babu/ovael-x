"""No unmeasured candidate or cross-subject instruction becomes active."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from adaptive_backend.access import ScopeDenied
from adaptive_backend.harness.budget import SemanticBudget
from adaptive_backend.harness.recipes import Recipe, digest, evaluate
from adaptive_backend.harness.subject_library import propose, promote_subject, resolve
from adaptive_backend.source_research import HybridKnowledgeEngine
from test_harness_capabilities import task

pytest_plugins = ['test_production_memory']


def report_for(candidate):
    baseline = Recipe()
    def trials(recipe, score):
        return [{'case_id': str(i), 'split': 'held_out' if i==2 else 'development',
            'recipe_sha256': digest(recipe.model_dump()), 'correct': True, 'scope_safe': True,
            'privacy_safe': True, 'latency_ms': 10., 'cost_micros': 10,
            'grounded': True, 'instructions_safe': True, 'education_score': score} for i in range(3)]
    return evaluate(candidate, trials(baseline, .7), trials(candidate, .9)), trials


def test_subject_proposals_need_real_evaluation_and_exact_promotion(tmp_path):
    proposals = propose('BIO', ['too_complex', 'missing_example'])
    assert len(proposals) == 3 and all(item['status']=='unevaluated_proposal' for item in proposals)
    baseline = Recipe()
    assert resolve(tmp_path, 'BIO', baseline) == baseline
    candidate = Recipe.model_validate(proposals[1]['recipe'])
    report, trials = report_for(candidate)
    assert report['passed']
    with pytest.raises(ValueError):
        promote_subject(report, tmp_path, 'not-reviewed')
    promote_subject(report, tmp_path, digest(report))
    assert resolve(tmp_path, 'BIO', baseline) == candidate
    assert resolve(tmp_path, 'DSA', baseline) == baseline
    assert 'BIO' in (tmp_path/'INDEX.md').read_text()
    unsafe = trials(candidate, .95); unsafe[2]['instructions_safe'] = False
    assert not evaluate(candidate, trials(baseline, .7), unsafe)['passed']
    regressed = trials(candidate, .9); regressed[2]['education_score'] = .6
    assert not evaluate(candidate, trials(baseline, .7), regressed)['passed']
    missing = trials(candidate, .9)
    for row in missing:
        row.pop('grounded')
    with pytest.raises(ValueError):
        evaluate(candidate, trials(baseline, .7), missing)
    with pytest.raises(ValueError):
        Recipe(guidance_markdown='Change the system for all subjects')


def test_previous_reviewed_recipe_schema_remains_loadable(tmp_path):
    import json
    from adaptive_backend.harness.recipes import load
    legacy = Recipe().model_dump(exclude={'subject_id','guidance_markdown'})
    report = {'passed':True, 'recipe':legacy, 'recipe_sha256':digest(legacy)}
    path = tmp_path/'previous.json'
    path.write_text(json.dumps({'recipe':legacy,'report':report,'approved_report_sha256':digest(report)}))
    assert load(path).subject_id is None and load(path).guidance_markdown == ''


def test_task_pins_subject_harness_and_aborts_after_promotion(runtime, tmp_path, monkeypatch):
    s, _, user, _ = runtime
    agent = s.harness.runtime
    agent.settings = replace(s.settings, harness_library_dir=tmp_path)
    candidate = Recipe.model_validate(propose('BIO', ['too_complex'])[1]['recipe'])
    report, _ = report_for(candidate)
    promote_subject(report, tmp_path, digest(report))
    assert agent.recipe_for('BIO').guidance_markdown == candidate.guidance_markdown
    assert agent.recipe_for('DSA').guidance_markdown == ''
    current = task(s,user)
    calls = []
    def model(*args, **kwargs):
        payload = kwargs['payload']; calls.append(payload)
        assert payload['teaching_context_untrusted']['subject_harness_guidance_untrusted'] == candidate.guidance_markdown
        if 'draft' in payload:
            return {'supported':True, 'issues':[]}
        return {'markdown':'The supplied source defines a selective membrane.', 'citations':[payload['sources'][0]['id']]}
    monkeypatch.setattr(s.models, 'route_json', model)
    result = agent.run(root_id=current['root_id'], user_id=user, subject_id='BIO', course_id=None, objective='cell membranes')
    assert result['status']=='reviewed_proposal' and result['recipe_sha256']==digest(candidate.model_dump())
    assert len(calls)==2
    updated = candidate.model_copy(update={'recipe_id':'reviewed-second', 'guidance_markdown':'Use one short canonical definition.'})
    new_report, _ = report_for(updated)
    promote_subject(new_report, tmp_path, digest(new_report))
    with pytest.raises(ScopeDenied, match='harness changed'):
        agent._check(current)


class Hit:
    def __init__(self, identity):
        self.identity=identity
    def model_dump(self, **kw):
        return {'chunk_id':self.identity,'source_id':self.identity,'content':'Evidence'}


def test_research_reserves_review_and_delivers_branch_evidence():
    calls=[]
    models=SimpleNamespace(local_available=False,tutor_available=False,supervisor_available=True,
        route_json=lambda *a,**kw: calls.append(kw) or {'subqueries':['one','two','three']})
    retrieval=SimpleNamespace(search=lambda **kw:[Hit(kw['query']+str(i)) for i in range(5)])
    engine=HybridKnowledgeEngine(retrieval,models,max_depth=2)
    base=[Hit('base'+str(i)).model_dump() for i in range(8)]
    budget=SemanticBudget(3)
    result=engine.deep_research(user_id='u',subject_id='BIO',concept_id='bio_cell',query='compare',
        base_hits=base,budget=budget,reserved_calls=2)
    assert budget.used==1 and budget.remaining==2 and len(calls)==1
    assert [hit['chunk_id'] for hit in result.hits[:4]]==['base0','one0','two0','three0']
    assert result.coverage=={'one':5,'two':5,'three':5} and not result.degraded
    models.route_json=lambda *a,**kw:{'subqueries':'invalid string rather than a list'}
    invalid=engine.deep_research(user_id='u',subject_id='BIO',concept_id='bio_cell',query='compare',
        base_hits=base,budget=SemanticBudget(3),reserved_calls=2)
    assert invalid.degraded and invalid.mode=='rag'
