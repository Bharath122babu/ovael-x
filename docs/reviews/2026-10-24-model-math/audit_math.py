"""Reproduce math audit findings in temporary SQLite; no provider calls."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'backend/src'), str(ROOT / 'backend/tests')]
import conftest
from adaptive_backend.adaptive import AdaptiveEngine
from adaptive_backend.harness.budget import SemanticBudget
from adaptive_backend.learning import BKTParams
from adaptive_backend.rlm import HybridKnowledgeEngine
from adaptive_backend.schemas import EvidenceEvent, QuestionRecord, ResponseBehavior


def main():
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    changed = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'backend/src'], cwd=ROOT, check=False).returncode
    if revision != '09bb4d280713f88d9228d10f75b01dc5151eca97' or changed:
        raise SystemExit('Historical probe: use a clean backend at 09bb4d2 in a separate checkout; current repairs are verified by test_model_math_repairs.py.')
    out = {}
    with TemporaryDirectory(prefix='ovael-math-audit-') as temp:
        settings = conftest.settings.__wrapped__(Path(temp))
        db, _retrieval, memory, learner = conftest.core.__wrapped__(settings)
        adaptive = AdaptiveEngine(db, memory, learner, settings)
        for identity_key in ['question_id', 'generated_item_id']:
            user = 'audit-' + identity_key
            memory.set_personalization(user, True)
            session = memory.start_session(user_id=user, subject_id='DSA', goal=None, source='text')
            for _ in range(9):
                event = EvidenceEvent(session_id=session.session_id, user_id=user, subject_id='DSA',
                    concept_ids=['binary_search'], primary_concept_id='binary_search',
                    activity_type='practice', correct=True, score=1.0,
                    metadata={identity_key: 'same-item', 'question_difficulty': .5})
                learner.process_event(event)
                adaptive.update_from_event(event)
            live = memory.get_concept_state(user, 'binary_search').model_dump(mode='json')
            ability = adaptive.get_state(user, 'DSA', 'binary_search').model_dump(mode='json')
            learner.rebuild_user_state(user)
            replayed = memory.get_concept_state(user, 'binary_search').model_dump(mode='json')
            out[identity_key + '_repeat_and_replay'] = {'live': live, 'replayed': replayed, 'ability': ability}
        params = BKTParams()
        post = learner._posterior(.2, True, params)
        out['standard_bkt_equation'] = {'posterior': post, 'after_learning': learner._learning_transition(post, .15)}
        event = EvidenceEvent(session_id=session.session_id, user_id=user, subject_id='DSA',
            concept_ids=['binary_search'], primary_concept_id='binary_search', activity_type='practice',
            correct=True, score=1., metadata={'behavior': {'evaluator_confidence': 0.}})
        out['zero_evaluator_confidence_weight'] = {
            'bkt': learner._mastery_evidence_weight(event, 1.),
            'irt': adaptive._evidence_weight(event, ResponseBehavior(evaluator_confidence=0.))}
        q = QuestionRecord(question_id='audit_boolean', subject_id='DSA', primary_concept_id='binary_search',
            stem='True or false?', answer_type='boolean', answer_key=True, difficulty=.5,
            metadata={'irt': {'a': 1., 'c': .5}})
        out['boolean_guessing_clip'] = {'configured_c': .5, 'effective_c': adaptive._question_guessing(q),
            'implemented_probability_at_theta_b_zero': adaptive._expected_success(0., q),
            'correct_3pl_probability_at_theta_b_zero': .75}
        info = adaptive._fisher_information(.3, q)
        eps = 1e-5
        p = adaptive._expected_success(.3, q)
        derivative = (adaptive._expected_success(.3 + eps, q) - adaptive._expected_success(.3 - eps, q)) / (2 * eps)
        out['fisher_formula_check'] = {'implemented': info, 'finite_difference': derivative ** 2 / (p * (1-p))}
        mean, variance = adaptive._eap_update(mean=3.95, variance=.25, item_difficulty=.5,
            discrimination=1., pseudo_guessing=0., score=1., weight=1e-6)
        out['near_zero_weight_grid_boundary'] = {'before': {'mean':3.95, 'variance':.25},
            'after': {'mean':mean, 'variance':variance}}
        theta = 0.
        target = adaptive._target_difficulty_from_theta(theta)
        q = q.model_copy(update={'difficulty': target})
        out['target_solver_ignores_guessing'] = {'desired_success': adaptive.policy.target_success,
            'target_difficulty': target, 'actual_success_with_effective_c': adaptive._expected_success(theta, q)}
        observations = [(d, y) for d in [.1,.5,.9] for y in [0.,1.]]
        def sequence(items):
            mu, var = 0., 2.25
            for d, y in items:
                mu, var = adaptive._eap_update(mean=mu, variance=var, item_difficulty=d,
                    discrimination=1., pseudo_guessing=0., score=y, weight=1.)
            return mu, var
        examples = [(abs(sequence([a,b])[0]-sequence([b,a])[0]), a, b) for a in observations for b in observations]
        difference, a, b = max(examples)
        out['gaussian_projection_order_effect'] = {'items': [a,b], 'forward': sequence([a,b]),
            'reverse': sequence([b,a]), 'mean_difference': difference}
        db.close()

    class Hit:
        def __init__(self, identity):
            self.identity = identity
        def model_dump(self, **kwargs):
            return {'chunk_id': self.identity, 'source_id': self.identity, 'content': 'test evidence'}
    queries = []
    def search(**kwargs):
        queries.append(kwargs['query'])
        return [Hit(kwargs['query'] + '-' + str(i)) for i in range(5)]
    models = SimpleNamespace(local_available=False, tutor_available=True,
        route_json=lambda *a, **kw: {'subqueries':['branch1','branch2','branch3']})
    engine = HybridKnowledgeEngine(SimpleNamespace(search=search), models, max_depth=1)
    base = [Hit('base-' + str(i)).model_dump() for i in range(8)]
    bundle = engine.deep_research(user_id='audit', subject_id='DSA', concept_id='binary_search',
        query='Compare sources', base_hits=base, budget=SemanticBudget(3))
    out['rlm_merge_coverage'] = {'queried':queries[:], 'retained':[h['chunk_id'] for h in bundle.hits],
        'first_four_teaching_excerpts':[h['chunk_id'] for h in bundle.hits[:4]], 'degraded':bundle.degraded}
    engine.max_depth = 2
    budget = SemanticBudget(3)
    engine.deep_research(user_id='audit', subject_id='DSA', concept_id='binary_search',
        query='Compare sources', base_hits=base, budget=budget)
    out['depth_two_shared_budget'] = {'calls_used':budget.used, 'remaining':budget.remaining,
        'minimum_needed_for_draft_and_review':2}
    models.tutor_available = False
    models.supervisor_available = True
    budget = SemanticBudget(3)
    bundle = engine.deep_research(user_id='audit', subject_id='DSA', concept_id='binary_search',
        query='Compare sources', base_hits=base, budget=budget)
    out['supervisor_only_research'] = {'calls_used':budget.used, 'mode':bundle.mode, 'degraded':bundle.degraded}
    path = Path(__file__).with_name('MATH_PROBES.json')
    path.write_text(json.dumps(out, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
