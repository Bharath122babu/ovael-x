"""Numeric oracles, independence, replay, and durable posterior invariants."""
import math
from uuid import uuid4

import pytest

from adaptive_backend import irt_posterior
from adaptive_backend.adaptive import AdaptiveEngine
from adaptive_backend.evidence_math import parameters, probability, target_location
from adaptive_backend.learning import LearnerEngine
from adaptive_backend.schemas import EvidenceEvent, ResponseBehavior

pytest_plugins = ['test_production_memory']


def event(s, user, session_id, identity, *, correct=True, difficulty=.5, confidence=1., guessing=0.):
    return EvidenceEvent(session_id=session_id, user_id=user, subject_id='BIO', concept_ids=['bio_cell'],
        primary_concept_id='bio_cell', activity_type='practice', correct=correct, score=float(correct),
        metadata={'question_id': identity, 'question_difficulty': difficulty,
            'irt': {'a': 1., 'c': guessing}, 'behavior': {'evaluator_confidence': confidence}})


def test_repeated_item_does_not_inflate_either_model_and_replay_matches(runtime):
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    first = event(s, user, sid, 'same-question')
    s.curator.record(first)
    original = s.memory.get_concept_state(user, 'bio_cell')
    ability = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    for _ in range(8):
        s.curator.record(event(s, user, sid, 'same-question'))
    live = s.memory.get_concept_state(user, 'bio_cell')
    assert live == original
    assert s.adaptive.get_state(user, 'BIO', 'bio_cell').model_dump() == ability.model_dump()
    s.learner.rebuild_user_state(user)
    s.adaptive.rebuild_user_state(user)
    assert s.memory.get_concept_state(user, 'bio_cell') == original
    rebuilt = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    assert rebuilt.theta == pytest.approx(ability.theta, abs=1e-12)
    assert rebuilt.variance == pytest.approx(ability.variance, abs=1e-12)
    assert s.db.fetchone('SELECT count(*) n FROM learning_events WHERE user_id=?', (user,))['n'] == 9


def test_full_grid_is_order_invariant_and_preserves_boolean_guessing():
    grid = [-8 + index * .05 for index in range(321)]
    initial = irt_posterior.prior(grid, 0., 2.25)
    def run(items):
        logs = initial[:]
        for b, score in items:
            logs = irt_posterior.observe(grid, logs, b=b, a=1., c=0., score=score, weight=1.)
        return irt_posterior.moments(grid, logs)
    forward, reverse = run([(2.4, 1.), (-2.4, 0.)]), run([(-2.4, 0.), (2.4, 1.)])
    assert forward == pytest.approx(reverse, abs=1e-12)
    assert forward[0] == pytest.approx(0., abs=1e-12)
    assert probability(0., 0., 1., .5) == .75
    assert probability(0., 0., 1., 1/3) == pytest.approx(2/3)
    for a in [.5, 1., 2.]:
        for c in [0., .25, .5]:
            b = target_location(0., .65, a, c)
            assert probability(0., b, a, c) == pytest.approx(.65, abs=1e-12)
    with pytest.raises(ValueError):
        target_location(0., .5, 1., .5)


@pytest.mark.parametrize('a,c', [(float('nan'),0.), (1.,float('inf')), (0.,0.), (1.,1.), (1.,-.1)])
def test_invalid_parameters_cannot_become_silent_defaults(a,c):
    with pytest.raises(ValueError):
        parameters(a,c)


def test_zero_confidence_has_no_proficiency_weight(runtime):
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    submitted = event(s, user, sid, uuid4().hex, confidence=0.)
    assert LearnerEngine._mastery_evidence_weight(submitted, 1.) == 0.
    assert AdaptiveEngine._evidence_weight(submitted, ResponseBehavior(evaluator_confidence=0.)) == 0.
    s.curator.record(submitted)
    assert s.memory.get_concept_state(user, 'bio_cell') is None
    assert s.adaptive.get_state(user, 'BIO', 'bio_cell').observations == 0


def test_posterior_survives_restart_bootstraps_legacy_and_cascades(runtime):
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    for i in range(3):
        s.curator.record(event(s, user, sid, f'unique-{i}', correct=i!=1, guessing=.5))
    before = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    fresh = AdaptiveEngine(s.db, s.memory, s.learner, s.settings)
    assert fresh.get_state(user, 'BIO', 'bio_cell').posterior_log_weights == before.posterior_log_weights
    assert 'posterior_log_weights' not in before.model_dump()
    s.db.execute('DELETE FROM adaptive_posteriors WHERE user_id=?', (user,))
    last = event(s, user, sid, 'unique-3', guessing=.5)
    s.curator.record(last)
    upgraded = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    expected = irt_posterior.observe(s.adaptive._grid(), before.posterior_log_weights,
        b=0., a=1., c=.5, score=1., weight=1.)
    assert upgraded.posterior_log_weights == pytest.approx(expected, abs=1e-12)
    s.db.execute('DELETE FROM adaptive_state WHERE user_id=?', (user,))
    assert not s.db.fetchone('SELECT 1 FROM adaptive_posteriors WHERE user_id=?', (user,))


def test_near_zero_weight_does_not_shift_boundary_prior(core, settings):
    db, _, memory, learner = core
    engine = AdaptiveEngine(db, memory, learner, settings)
    assert engine._eap_update(mean=3.95, variance=.25, item_difficulty=.5, discrimination=1.,
        pseudo_guessing=0., score=1., weight=1e-6) == (3.95, .25)


def test_reissued_content_and_forged_identity_do_not_become_fresh_evidence(runtime):
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    plan = s.decision.plan(user_id=user, content_user_id=user, subject_id='BIO', concept_id='bio_cell',
        requested_mode='practice', query='cell membrane')
    item = {'stem':'What surrounds a cell?', 'answer_type':'free_text', 'answer_key':'membrane',
        'difficulty':.5, 'validation_state':'generated_validated'}
    originals = []
    for _ in range(2):
        generated = s.teaching._persist_generated_item(user, 'BIO', plan, item)
        submitted = event(s, user, sid, 'placeholder')
        submitted.metadata.pop('question_id')
        submitted.metadata.update({'generated_item_id': generated,
            '_server_item_identity': uuid4().hex, '_server_item_identity_version':1})
        s.curator.record(submitted)
        originals.append(s.memory.get_concept_state(user, 'bio_cell'))
    assert originals[0] == originals[1]
    # Persisted server lineage survives retirement of the generated-item cache.
    s.db.execute('DELETE FROM generated_items WHERE owner_user_id=?', (user,))
    s.learner.rebuild_user_state(user)
    assert s.memory.get_concept_state(user, 'bio_cell') == originals[0]


def test_posterior_and_evidence_commit_roll_back_together(runtime, monkeypatch):
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    s.curator.record(event(s, user, sid, 'first'))
    before = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    rejected = event(s, user, sid, 'second')
    def fail(**kw):
        raise RuntimeError('simulated failure after posterior insert')
    monkeypatch.setattr(s.markdown, 'schedule', fail)
    with pytest.raises(RuntimeError):
        s.curator.record(rejected)
    after = s.adaptive.get_state(user, 'BIO', 'bio_cell')
    assert before.posterior_log_weights == after.posterior_log_weights
    assert before.model_dump() == after.model_dump()
    assert not s.db.fetchone('SELECT 1 FROM learning_events WHERE event_id=?', (rejected.event_id,))


def test_operator_rebuild_is_explicit_and_preserves_evidence(runtime):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('rebuild_tool', Path(__file__).parents[1]/'scripts/rebuild_learning_state.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    s, _, user, _ = runtime
    sid = s.memory.start_session(user_id=user, subject_id='BIO', goal=None, source='system').session_id
    s.curator.record(event(s, user, sid, 'retained'))
    state = s.memory.get_concept_state(user, 'bio_cell')
    s.db.execute('UPDATE concept_state SET mastery_belief=.999 WHERE user_id=?', (user,))
    assert module.rebuild(s.db, user, s.settings)['mode'] == 'inventory'
    assert s.memory.get_concept_state(user, 'bio_cell').mastery_belief == .999
    result = module.rebuild(s.db, user, s.settings, apply=True)
    assert result['retained_events'] == 1 and not result['evidence_mutated']
    assert s.memory.get_concept_state(user, 'bio_cell') == state


def test_actual_ability_pipeline_is_order_invariant(core, settings):
    from adaptive_backend.state_control import MemoryCurator
    db, _, memory, learner = core
    adaptive = AdaptiveEngine(db, memory, learner, settings)
    curator = MemoryCurator(learner, adaptive, memory)
    results = []
    for user, items in [('forward',[(.9,True),(.1,False)]), ('reverse',[(.1,False),(.9,True)])]:
        memory.set_personalization(user, True)
        sid = memory.start_session(user_id=user, subject_id='DSA', goal=None, source='system').session_id
        for difficulty, correct in items:
            curator.record(EvidenceEvent(session_id=sid, user_id=user, subject_id='DSA',
                concept_ids=['binary_search'], primary_concept_id='binary_search', activity_type='practice',
                correct=correct, score=float(correct), metadata={'question_id':str(difficulty), 'difficulty':difficulty}))
        results.append(adaptive.get_state(user, 'DSA', 'binary_search'))
    assert results[0].theta == pytest.approx(results[1].theta, abs=1e-12)
    assert results[0].variance == pytest.approx(results[1].variance, abs=1e-12)
