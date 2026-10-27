"""Versioned lesson navigation and deterministic current-session continuity.

Navigation is never mastery. Raw summaries are untrusted teaching context and
are retained only with the application's existing personalization consent.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from .teaching_context import Attachment, authorized_attachments


class LessonStep(BaseModel):
    model_config = ConfigDict(extra='forbid')
    step_id: str = Field(pattern=r'^[a-z0-9][a-z0-9_-]{0,63}$')
    concept_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=160)
    prerequisites: list[str] = Field(default_factory=list, max_length=64)
    material: Attachment | None = None


class LessonPlan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    goal: str = Field(min_length=1, max_length=1000)
    steps: list[LessonStep] = Field(min_length=1, max_length=64)
    expected_revision: int = Field(default=0, ge=0)
    skip_probe: bool = True

    @model_validator(mode='after')
    def validate_dependencies(self):
        by_id = {step.step_id: step for step in self.steps}
        if len(by_id) != len(self.steps):
            raise ValueError('Lesson step IDs must be unique')
        seen, active = set(), set()
        def visit(key):
            if key not in by_id or key in active:
                raise ValueError('Lesson has an unknown prerequisite or a cycle')
            if key in seen:
                return
            active.add(key)
            for parent in by_id[key].prerequisites:
                visit(parent)
            active.remove(key)
            seen.add(key)
        for key in by_id:
            visit(key)
        # Keep UI order and execution order identical, rather than silently
        # reordering a user-approved plan.
        before = set()
        for step in self.steps:
            if not set(step.prerequisites) <= before:
                raise ValueError('Prerequisites must appear before their dependent steps')
            before.add(step.step_id)
        return self


class LessonControl(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['finish_probe', 'practice', 'review', 'next_step', 'complete']
    expected_revision: int = Field(ge=1)
    dismiss_active_question: bool = False


def public_lesson(state):
    value = state.get('lesson')
    return dict(value) if value else None


def current_concept(state, fallback):
    lesson = state.get('lesson') or {}
    if lesson.get('phase') == 'complete':
        return fallback
    return next((step['concept_id'] for step in lesson.get('steps', [])
                 if step['step_id'] == lesson.get('current_step')), fallback)


def install(services, user_id, row, state, proposal):
    previous = state.get('lesson') or {}
    if proposal.expected_revision != previous.get('revision', 0):
        raise ValueError('Lesson changed; reload its revision')
    if row['pending_turn_id'] or state.get('active_assessment'):
        raise ValueError('Resolve or explicitly dismiss the active question before replacing the lesson')
    for step in proposal.steps:
        concept = services.db.fetchone('SELECT subject_id FROM concepts WHERE concept_id=?', (step.concept_id,))
        if not concept or concept['subject_id'] != row['subject_id']:
            raise ValueError('Lesson concept is outside this session subject')
        if step.material:
            authorized_attachments(services.db, user_id, row['course_id'], [step.material.model_dump()])
    state['lesson'] = {'revision': previous.get('revision', 0) + 1, 'goal': proposal.goal,
        'steps': [step.model_dump() for step in proposal.steps],
        'phase': 'teach' if proposal.skip_probe else 'probe', 'probe_turns': 0,
        'current_step': proposal.steps[0].step_id, 'visited': [], 'observations': [],
        'progress_meaning': 'Lesson navigation; not evidence of mastery'}
    return public_lesson(state)


def control(state, command):
    lesson = state.get('lesson')
    if not lesson or lesson['revision'] != command.expected_revision:
        raise ValueError('Lesson changed or is unavailable')
    if state.get('active_assessment'):
        if not command.dismiss_active_question:
            raise ValueError('A question is active; answer or explicitly dismiss it first')
        state.pop('active_assessment', None)
        # A dismissed question must not be rearmed from current_move.
        state['current_move'] = None
    if lesson['phase'] == 'complete':
        raise ValueError('This lesson is complete')
    if command.action == 'next_step':
        state['current_move'] = None
        ids = [step['step_id'] for step in lesson['steps']]
        index = ids.index(lesson['current_step'])
        lesson['visited'] = list(dict.fromkeys([*lesson['visited'], lesson['current_step']]))
        lesson['phase'] = 'complete' if index + 1 == len(ids) else 'teach'
        if index + 1 < len(ids):
            lesson['current_step'] = ids[index + 1]
    elif command.action == 'finish_probe':
        if lesson['phase'] != 'probe':
            raise ValueError('No baseline probe is active')
        lesson['phase'] = 'teach'
    else:
        lesson['phase'] = command.action
    lesson['revision'] += 1
    return public_lesson(state)


def observe(state, evidence):
    lesson = state.get('lesson')
    if not lesson or lesson['phase'] == 'complete':
        return
    if lesson['phase'] == 'probe':
        lesson['probe_turns'] += 1
        if lesson['probe_turns'] >= 3:
            lesson['phase'] = 'teach'
    result = evidence.get('evaluation') or {}
    if result:
        lesson['observations'] = [*lesson['observations'], {'step_id': lesson['current_step'],
            'status': result.get('status'), 'score': result.get('score'),
            'confidence': result.get('confidence'), 'source': 'server_evaluator'}][-24:]
    lesson['revision'] += 1


def update_capsule(state, turn, *, persist):
    if not persist:
        state.pop('session_capsule', None)
        return
    capsule = dict(state.get('session_capsule') or {})
    corrections = list(capsule.get('learner_clarifications_untrusted') or [])
    if re.search(r'\b(actually|correction|i mean|instead|not what|i meant)\b', turn.response, re.I):
        corrections = [*corrections, turn.response[:400]][-8:]
    capsule['learner_clarifications_untrusted'] = corrections
    state['session_capsule'] = capsule


def capsule(state, goal):
    """Never includes hidden keys, scores inferred from prose, or instructions."""
    return {'goal_untrusted': str(goal or '')[:1000],
        'learner_clarifications_untrusted': (state.get('session_capsule') or {}).get('learner_clarifications_untrusted', [])[-8:],
        'lesson': compact_lesson(state),
        'active_question': {'item_id': state['active_assessment']['item_id']}
            if state.get('active_assessment') else None}


def compact_lesson(state):
    """Only the active chapter enters a model prompt, even for long courses."""
    lesson = state.get('lesson')
    if not lesson:
        return None
    return {key: lesson[key] for key in ('goal', 'phase', 'current_step', 'progress_meaning')} | {
        'step_count': len(lesson['steps']), 'visited_count': len(lesson['visited']),
        'current': next((step for step in lesson['steps'] if step['step_id'] == lesson['current_step']), None)}


def focus_material(db, user, course_id, state):
    """Resolve the selected chapter afresh; never persist the reduced view."""
    lesson = state.get('lesson') or {}
    step = next((step for step in lesson.get('steps', []) if step['step_id'] == lesson.get('current_step')), {})
    if step.get('material'):
        return {**state, 'attachments': authorized_attachments(db, user, course_id, [step['material']]),
            'chapter_intro': not state.get('current_move')}
    return state
