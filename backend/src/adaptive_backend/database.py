from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from threading import RLock, local
from uuid import uuid4
from typing import Any, Iterator


CORE_SCHEMA = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS subjects (
    subject_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    owner_user_id TEXT
);

CREATE TABLE IF NOT EXISTS concepts (
    concept_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    bkt_params_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_concepts_subject ON concepts(subject_id);

CREATE TABLE IF NOT EXISTS concept_edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    target_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    relation TEXT NOT NULL,
    strength REAL NOT NULL DEFAULT 1.0 CHECK(strength >= 0.0 AND strength <= 1.0),
    metadata_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(source_concept_id, target_concept_id, relation)
);
CREATE INDEX IF NOT EXISTS idx_edges_target ON concept_edges(target_concept_id, relation);
CREATE INDEX IF NOT EXISTS idx_edges_source ON concept_edges(source_concept_id, relation);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    goal TEXT,
    source TEXT NOT NULL DEFAULT 'text'
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_subject_time
ON sessions(user_id, subject_id, started_at DESC);

CREATE TABLE IF NOT EXISTS learning_events (
    event_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    primary_concept_id TEXT NOT NULL,
    concept_ids_json TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    activity_type TEXT NOT NULL,
    input_mode TEXT NOT NULL,
    correct INTEGER,
    score REAL,
    evidence_strength REAL NOT NULL DEFAULT 1.0,
    response_text TEXT,
    mistake_type TEXT,
    concept_likelihoods_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_events_user_subject_time
ON learning_events(user_id, subject_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_events_user_concept_time
ON learning_events(user_id, primary_concept_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_events_session ON learning_events(session_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_events_mistake ON learning_events(user_id, mistake_type, timestamp DESC);

CREATE TABLE IF NOT EXISTS concept_state (
    user_id TEXT NOT NULL,
    concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    mastery_belief REAL NOT NULL,
    confidence REAL NOT NULL,
    evidence_count INTEGER NOT NULL,
    last_observed_at TEXT,
    status TEXT NOT NULL,
    recurrence_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id, concept_id)
);
CREATE INDEX IF NOT EXISTS idx_state_user_status ON concept_state(user_id, status);

CREATE TABLE IF NOT EXISTS adaptive_state (
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    theta REAL NOT NULL DEFAULT 0.0,
    variance REAL NOT NULL DEFAULT 2.25 CHECK(variance > 0.0),
    target_difficulty REAL NOT NULL DEFAULT 0.5 CHECK(target_difficulty >= 0.0 AND target_difficulty <= 1.0),
    difficulty_band TEXT NOT NULL DEFAULT 'medium',
    observations INTEGER NOT NULL DEFAULT 0,
    micro_stage_position INTEGER NOT NULL DEFAULT 0,
    behavior_profile TEXT NOT NULL DEFAULT 'insufficient_evidence',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id, subject_id, concept_id)
);
CREATE INDEX IF NOT EXISTS idx_adaptive_user_subject
ON adaptive_state(user_id, subject_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS gap_hypotheses (
    user_id TEXT NOT NULL,
    target_concept_id TEXT NOT NULL,
    gap_concept_id TEXT NOT NULL,
    probability REAL NOT NULL,
    source TEXT NOT NULL,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id, target_concept_id, gap_concept_id)
);
CREATE INDEX IF NOT EXISTS idx_gap_target
ON gap_hypotheses(user_id, target_concept_id, probability DESC);

CREATE TABLE IF NOT EXISTS questions (
    question_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    primary_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    secondary_concept_ids_json TEXT NOT NULL DEFAULT '[]',
    stem TEXT NOT NULL,
    answer_type TEXT NOT NULL,
    answer_key_json TEXT NOT NULL,
    difficulty REAL NOT NULL DEFAULT 0.5,
    is_diagnostic INTEGER NOT NULL DEFAULT 0,
    diagnostic_model_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_questions_subject_concept
ON questions(subject_id, primary_concept_id, is_diagnostic);

CREATE TABLE IF NOT EXISTS interventions (
    intervention_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    action_type TEXT NOT NULL,
    content TEXT NOT NULL,
    grounded INTEGER NOT NULL DEFAULT 0,
    source_ids_json TEXT NOT NULL DEFAULT '[]',
    supervisor_used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_interventions_user_concept
ON interventions(user_id, concept_id, created_at DESC);

CREATE TABLE IF NOT EXISTS session_summaries (
    session_id TEXT PRIMARY KEY REFERENCES sessions(session_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_summaries_user_subject
ON session_summaries(user_id, subject_id, created_at DESC);

CREATE TABLE IF NOT EXISTS compacted_history (
    compact_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL,
    source_session_ids_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_compact_user_subject_time
ON compacted_history(user_id, subject_id, end_at DESC);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id TEXT PRIMARY KEY,
    owner_user_id TEXT,
    course_id TEXT,
    document_id TEXT,
    source_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    unit TEXT,
    topic TEXT,
    concept_ids_json TEXT NOT NULL DEFAULT '[]',
    prerequisite_ids_json TEXT NOT NULL DEFAULT '[]',
    difficulty REAL NOT NULL DEFAULT 0.5,
    content_type TEXT NOT NULL,
    content TEXT NOT NULL,
    citation_location TEXT,
    verified INTEGER NOT NULL DEFAULT 1,
    version TEXT NOT NULL DEFAULT '1',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_subject ON knowledge_chunks(subject_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_owner ON knowledge_chunks(owner_user_id,subject_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_course ON knowledge_chunks(course_id,subject_id);

CREATE TABLE IF NOT EXISTS privacy_settings (
    user_id TEXT PRIMARY KEY,
    personalization_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);
"""


FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    chunk_id UNINDEXED,
    content,
    topic,
    unit,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS knowledge_ai AFTER INSERT ON knowledge_chunks BEGIN
  INSERT INTO knowledge_fts(chunk_id, content, topic, unit)
  VALUES (new.chunk_id, new.content, coalesce(new.topic,''), coalesce(new.unit,''));
END;
CREATE TRIGGER IF NOT EXISTS knowledge_ad AFTER DELETE ON knowledge_chunks BEGIN
  DELETE FROM knowledge_fts WHERE chunk_id = old.chunk_id;
END;
CREATE TRIGGER IF NOT EXISTS knowledge_au AFTER UPDATE ON knowledge_chunks BEGIN
  DELETE FROM knowledge_fts WHERE chunk_id = old.chunk_id;
  INSERT INTO knowledge_fts(chunk_id, content, topic, unit)
  VALUES (new.chunk_id, new.content, coalesce(new.topic,''), coalesce(new.unit,''));
END;

"""


OVAEL_SCHEMA = r"""
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    recovery_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'learner',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    disabled INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    session_token_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    refresh_token_hash TEXT,
    refresh_expires_at TEXT,
    revoked_at TEXT,
    user_agent TEXT,
    ip_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id, expires_at DESC);

CREATE TABLE IF NOT EXISTS auth_rate_limits (
    action TEXT NOT NULL,
    key_hash TEXT NOT NULL,
    window_started_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    blocked_until TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(action, key_hash)
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id TEXT PRIMARY KEY,
    user_id TEXT,
    action TEXT NOT NULL,
    resource_type TEXT,
    resource_id TEXT,
    client_type TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_user_time ON audit_log(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS courses (
    course_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    subject_id TEXT,
    name TEXT NOT NULL,
    description TEXT,
    visibility TEXT NOT NULL DEFAULT 'private',
    course_kind TEXT NOT NULL DEFAULT 'personal',
    join_code_hash TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_courses_owner ON courses(owner_user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    course_id TEXT,
    filename TEXT NOT NULL,
    content_type TEXT,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT,
    storage_key TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'uploaded',
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(owner_user_id, course_id, sha256, version)
);
CREATE INDEX IF NOT EXISTS idx_docs_owner ON documents(owner_user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_docs_course ON documents(course_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS document_pages (
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    extracted_text TEXT,
    provenance_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(document_id, page_no)
);

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    resource_id TEXT,
    status TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 3,
    progress REAL NOT NULL DEFAULT 0.0,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    idempotency_key TEXT,
    payload_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL DEFAULT '{}',
    error_message TEXT,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(owner_user_id, kind, idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_jobs_owner_time ON jobs(owner_user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS teaching_sessions (
    teaching_session_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    course_id TEXT,
    concept_id TEXT NOT NULL,
    goal TEXT,
    mode TEXT NOT NULL,
    source_client TEXT NOT NULL DEFAULT 'web',
    status TEXT NOT NULL DEFAULT 'active',
    state_json TEXT NOT NULL DEFAULT '{}',
    version INTEGER NOT NULL DEFAULT 0,
    pending_turn_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    ended_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_teaching_owner ON teaching_sessions(owner_user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS teaching_turns (
    turn_id TEXT PRIMARY KEY,
    teaching_session_id TEXT NOT NULL REFERENCES teaching_sessions(teaching_session_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    learner_response_json TEXT NOT NULL DEFAULT '{}',
    evidence_json TEXT NOT NULL DEFAULT '{}',
    move_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'completed',
    request_hash TEXT,
    response_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE(teaching_session_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS teaching_suggestions (
    suggestion_id TEXT PRIMARY KEY,
    teaching_session_id TEXT NOT NULL REFERENCES teaching_sessions(teaching_session_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL,
    suggestion TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_teaching_suggestions_session
ON teaching_suggestions(teaching_session_id, owner_user_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS generated_items (
    generated_item_id TEXT PRIMARY KEY,
    owner_user_id TEXT,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    generation_id TEXT NOT NULL,
    generator_model TEXT,
    requested_difficulty REAL NOT NULL,
    difficulty_prior REAL NOT NULL,
    difficulty_posterior REAL NOT NULL,
    calibration_status TEXT NOT NULL DEFAULT 'provisional',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    independent_attempt_count INTEGER NOT NULL DEFAULT 0,
    correct_count REAL NOT NULL DEFAULT 0.0,
    hinted_count INTEGER NOT NULL DEFAULT 0,
    calibration_bucket_key TEXT,
    item_json TEXT NOT NULL,
    validation_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_generated_concept ON generated_items(subject_id, concept_id, created_at DESC);

CREATE TABLE IF NOT EXISTS item_calibration_buckets (
    bucket_key TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    answer_type TEXT NOT NULL,
    generator_model TEXT NOT NULL,
    requested_difficulty_center REAL NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    independent_attempt_count INTEGER NOT NULL DEFAULT 0,
    correct_sum REAL NOT NULL DEFAULT 0.0,
    hinted_or_retried_count INTEGER NOT NULL DEFAULT 0,
    difficulty_posterior REAL NOT NULL,
    calibration_status TEXT NOT NULL DEFAULT 'provisional',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_calibration_subject_concept
ON item_calibration_buckets(subject_id, concept_id, answer_type, generator_model);

CREATE TABLE IF NOT EXISTS mcp_context_relay (
    user_id TEXT PRIMARY KEY,
    capsule_json TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mcp_connections (
    connection_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    client_name TEXT NOT NULL,
    scopes_json TEXT NOT NULL DEFAULT '[]',
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_mcp_user ON mcp_connections(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS external_learning_inbox (
    inbox_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    external_session_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, external_session_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_external_inbox_user ON external_learning_inbox(user_id, status, created_at);


CREATE TABLE IF NOT EXISTS course_enrollments (
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    learner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'active',
    enrolled_at TEXT NOT NULL,
    PRIMARY KEY(course_id, learner_user_id)
);
CREATE INDEX IF NOT EXISTS idx_enrollments_learner ON course_enrollments(learner_user_id, enrolled_at DESC);

CREATE TABLE IF NOT EXISTS course_graph_revisions (
    revision_id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    source_document_ids_json TEXT NOT NULL DEFAULT '[]',
    graph_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'proposed',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    approved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_course_graph_course ON course_graph_revisions(course_id, created_at DESC);

CREATE TABLE IF NOT EXISTS progress_snapshots (
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    learner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    graph_version TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    shared_with_teacher INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(course_id, learner_user_id)
);

CREATE TABLE IF NOT EXISTS voice_calls (
    call_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    teaching_session_id TEXT NOT NULL REFERENCES teaching_sessions(teaching_session_id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'active',
    playback_rate REAL NOT NULL DEFAULT 1.0,
    language TEXT,
    voice TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    ended_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_voice_calls_owner ON voice_calls(owner_user_id, updated_at DESC);


CREATE TABLE IF NOT EXISTS learner_profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    display_name TEXT,
    institution TEXT,
    preferences_json TEXT NOT NULL DEFAULT '{}',
    synthetic INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sdg_runs (
    run_id TEXT PRIMARY KEY,
    scenario TEXT NOT NULL,
    seed INTEGER NOT NULL,
    generator TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS synthetic_teaching_episodes (
    episode_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES sdg_runs(run_id) ON DELETE CASCADE,
    profile_key TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    learner_state_json TEXT NOT NULL,
    gap_json TEXT NOT NULL,
    teaching_action TEXT NOT NULL,
    synthetic_response_json TEXT NOT NULL,
    evaluation_json TEXT NOT NULL,
    source_refs_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sdg_episode_run ON synthetic_teaching_episodes(run_id, subject_id, concept_id);

CREATE TABLE IF NOT EXISTS causal_gap_cases (
    case_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    subject_id TEXT NOT NULL,
    target_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'open',
    cause_type TEXT NOT NULL,
    normalized_support REAL NOT NULL CHECK(normalized_support >= 0.0 AND normalized_support <= 1.0),
    confidence REAL NOT NULL CHECK(confidence >= 0.0 AND confidence <= 1.0),
    severity TEXT NOT NULL,
    focus_priority REAL NOT NULL CHECK(focus_priority >= 0.0 AND focus_priority <= 1.0),
    current_revision_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, target_concept_id)
);
CREATE INDEX IF NOT EXISTS idx_causal_gap_user_priority
ON causal_gap_cases(user_id, subject_id, focus_priority DESC, updated_at DESC);

CREATE TABLE IF NOT EXISTS causal_gap_revisions (
    revision_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES causal_gap_cases(case_id) ON DELETE CASCADE,
    revision_no INTEGER NOT NULL,
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(case_id, revision_no)
);
CREATE INDEX IF NOT EXISTS idx_causal_gap_revision
ON causal_gap_revisions(case_id, revision_no DESC);


CREATE TABLE IF NOT EXISTS source_constitutions (
    course_id TEXT PRIMARY KEY REFERENCES courses(course_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    policy_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_source_roles (
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    authority TEXT NOT NULL DEFAULT 'supplementary',
    explanation_weight REAL NOT NULL DEFAULT 0.5 CHECK(explanation_weight >= 0.0 AND explanation_weight <= 1.0),
    notes TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(course_id, document_id)
);
CREATE INDEX IF NOT EXISTS idx_source_roles_course ON document_source_roles(course_id, authority);

CREATE TABLE IF NOT EXISTS course_personal_sources (
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    learner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    usage_role TEXT NOT NULL DEFAULT 'preferred_explanation',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(course_id, learner_user_id, document_id)
);
CREATE INDEX IF NOT EXISTS idx_personal_sources_course_learner ON course_personal_sources(course_id, learner_user_id, active);

CREATE TABLE IF NOT EXISTS pedagogy_events (
    pedagogy_event_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    teaching_session_id TEXT NOT NULL,
    program_id TEXT NOT NULL,
    teaching_program_json TEXT NOT NULL,
    outcome_score REAL,
    independent INTEGER NOT NULL DEFAULT 0,
    context_json TEXT NOT NULL DEFAULT '{}',
    state_before_json TEXT NOT NULL DEFAULT '{}',
    state_after_json TEXT NOT NULL DEFAULT '{}',
    outcome_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pedagogy_events_user_subject ON pedagogy_events(user_id, subject_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_pedagogy_events_program ON pedagogy_events(user_id, program_id, created_at DESC);

CREATE TABLE IF NOT EXISTS learning_ir_objects (
    ir_object_id TEXT PRIMARY KEY,
    course_id TEXT REFERENCES courses(course_id) ON DELETE CASCADE,
    document_id TEXT REFERENCES documents(document_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL,
    subject_id TEXT,
    object_type TEXT NOT NULL,
    object_key TEXT,
    content TEXT NOT NULL,
    source_location TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_learning_ir_course ON learning_ir_objects(course_id, object_type);
CREATE INDEX IF NOT EXISTS idx_learning_ir_doc ON learning_ir_objects(document_id);

CREATE TABLE IF NOT EXISTS learning_ir_edges (
    edge_id TEXT PRIMARY KEY,
    course_id TEXT REFERENCES courses(course_id) ON DELETE CASCADE,
    source_object_id TEXT NOT NULL REFERENCES learning_ir_objects(ir_object_id) ON DELETE CASCADE,
    target_object_id TEXT NOT NULL REFERENCES learning_ir_objects(ir_object_id) ON DELETE CASCADE,
    relation TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 0.5 CHECK(weight >= 0.0 AND weight <= 1.0),
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_learning_ir_edges_course ON learning_ir_edges(course_id, relation);
CREATE INDEX IF NOT EXISTS idx_learning_ir_edges_source ON learning_ir_edges(source_object_id);
CREATE INDEX IF NOT EXISTS idx_learning_ir_edges_target ON learning_ir_edges(target_object_id);

CREATE TABLE IF NOT EXISTS proof_learning_state (
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    acquisition REAL NOT NULL DEFAULT 0.0 CHECK(acquisition >= 0.0 AND acquisition <= 1.0),
    independent REAL NOT NULL DEFAULT 0.0 CHECK(independent >= 0.0 AND independent <= 1.0),
    transfer REAL NOT NULL DEFAULT 0.0 CHECK(transfer >= 0.0 AND transfer <= 1.0),
    retention REAL NOT NULL DEFAULT 0.0 CHECK(retention >= 0.0 AND retention <= 1.0),
    evidence_quality REAL NOT NULL DEFAULT 0.0 CHECK(evidence_quality >= 0.0 AND evidence_quality <= 1.0),
    uncertainty REAL NOT NULL DEFAULT 1.0 CHECK(uncertainty >= 0.0 AND uncertainty <= 1.0),
    assistance_gap REAL,
    acquisition_sum REAL NOT NULL DEFAULT 0.0,
    acquisition_mass REAL NOT NULL DEFAULT 0.0,
    independent_sum REAL NOT NULL DEFAULT 0.0,
    independent_mass REAL NOT NULL DEFAULT 0.0,
    transfer_sum REAL NOT NULL DEFAULT 0.0,
    transfer_mass REAL NOT NULL DEFAULT 0.0,
    retention_sum REAL NOT NULL DEFAULT 0.0,
    retention_mass REAL NOT NULL DEFAULT 0.0,
    assisted_sum REAL NOT NULL DEFAULT 0.0,
    assisted_mass REAL NOT NULL DEFAULT 0.0,
    last_evidence_at TEXT,
    next_retention_check_at TEXT,
    retention_interval_days INTEGER NOT NULL DEFAULT 3,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id, subject_id, concept_id)
);
CREATE INDEX IF NOT EXISTS idx_proof_user_subject
ON proof_learning_state(user_id, subject_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_proof_retention_due
ON proof_learning_state(user_id, next_retention_check_at);

CREATE TABLE IF NOT EXISTS proof_learning_events (
    proof_event_id TEXT PRIMARY KEY,
    source_event_id TEXT,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    dimension TEXT NOT NULL,
    score REAL,
    quality REAL NOT NULL DEFAULT 0.0,
    independent INTEGER NOT NULL DEFAULT 0,
    assistance_level INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE(user_id, source_event_id, concept_id)
);
CREATE INDEX IF NOT EXISTS idx_proof_events_user_concept
ON proof_learning_events(user_id, subject_id, concept_id, created_at DESC);

CREATE TABLE IF NOT EXISTS handoff_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    teaching_session_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    consumed_at TEXT
);
"""


HARNESS_SCHEMA = """
-- Additive v1.0 harness projections. Existing assessment/learning tables own truth.
CREATE TABLE IF NOT EXISTS subject_workspaces (
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    language TEXT NOT NULL DEFAULT 'en' CHECK(language IN ('en','hi','hi-en')),
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id,subject_id)
);
CREATE TABLE IF NOT EXISTS harness_graph_proposals (
    proposal_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    course_id TEXT,
    source_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    target_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    relation TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_harness_proposal_owner ON harness_graph_proposals(owner_user_id,subject_id,status);
CREATE TABLE IF NOT EXISTS harness_course_edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    source_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    target_concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    relation TEXT NOT NULL,
    strength REAL NOT NULL DEFAULT 0.5,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(course_id,source_concept_id,target_concept_id,relation)
);
CREATE INDEX IF NOT EXISTS idx_harness_course_edges ON harness_course_edges(course_id,source_concept_id,relation);
CREATE TABLE IF NOT EXISTS harness_drill_runs (
    run_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    concept_id TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    question_id TEXT REFERENCES questions(question_id) ON DELETE SET NULL,
    status TEXT NOT NULL,
    idempotency_key TEXT,
    evaluated_event_id TEXT UNIQUE,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_harness_drills_user ON harness_drill_runs(user_id,subject_id,concept_id,created_at);
CREATE TABLE IF NOT EXISTS harness_concept_proposals (
    proposal_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    course_id TEXT,
    chunk_id TEXT NOT NULL REFERENCES knowledge_chunks(chunk_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    source_quote TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    reviewed_at TEXT,
    approved_concept_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_harness_concept_proposals ON harness_concept_proposals(owner_user_id,subject_id,status);
CREATE TABLE IF NOT EXISTS harness_worker_runs (
    worker_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    parent_decision_id TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL,
    model_calls INTEGER NOT NULL DEFAULT 0,
    duration_ms REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_harness_worker_history ON harness_worker_runs(user_id,subject_id,created_at DESC);



"""


class Database:
    """Small SQLite persistence layer.

    The class intentionally keeps persistence in one module. Business rules stay in
    the learner-state, diagnosis, retrieval, and memory modules.
    """

    dialect = "sqlite"

    def __new__(cls, path):
        if isinstance(path, str) and path.startswith(("postgresql://", "postgres://")):
            from .postgres_database import PostgresDatabase
            return PostgresDatabase(path)
        return super().__new__(cls)

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self.writer_lock = RLock()
        self._transaction_state = local()
        self.fts_available = False

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.path,
            timeout=30,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        active = getattr(self._transaction_state, "connection", None)
        if active is not None:
            yield active
            return
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        active = getattr(self._transaction_state, "connection", None)
        if active is not None:
            # Service-level writers participate in the enclosing transaction.
            # Savepoints preserve inner rollback when a recoverable error is caught.
            name = "nested_" + uuid4().hex
            active.execute(f"SAVEPOINT {name}")
            try:
                yield active
                active.execute(f"RELEASE SAVEPOINT {name}")
            except BaseException:
                active.execute(f"ROLLBACK TO SAVEPOINT {name}")
                active.execute(f"RELEASE SAVEPOINT {name}")
                raise
            return
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                self._transaction_state.connection = conn
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
            finally:
                self._transaction_state.connection = None
                conn.close()

    def initialize(self) -> None:
        with self._lock, closing(self._connect()) as conn, conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > 10:
                raise ValueError("Database schema is newer than this backend; use a compatible release")
            existing = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='teaching_sessions'").fetchone()
            if existing and version < 10:
                # SQLite's backup API includes committed WAL contents. Keep a
                # distinct snapshot for each migration attempt, never overwrite.
                backup_path = self.path.with_name(f"{self.path.name}.pre-v10-{uuid4().hex}.bak")
                with closing(sqlite3.connect(backup_path)) as backup:
                    conn.backup(backup)
            conn.execute("BEGIN IMMEDIATE")
            self._execute_schema(conn, CORE_SCHEMA, skip_pragmas=True)
            self._execute_schema(conn, OVAEL_SCHEMA)
            self._execute_schema(conn, HARNESS_SCHEMA)
            from .production_schema import PRODUCTION_SCHEMA
            self._execute_schema(conn, PRODUCTION_SCHEMA)
            from .curriculum_versions import install
            install(conn)
            subject_columns = {row[1] for row in conn.execute("PRAGMA table_info(subjects)")}
            if "owner_user_id" not in subject_columns:
                conn.execute("ALTER TABLE subjects ADD COLUMN owner_user_id TEXT")
            # Legacy private subjects inherit the original creator, never the
            # owner of a subsequently grafted course. Built-ins remain shared.
            conn.execute("""UPDATE subjects SET owner_user_id=(
                SELECT c.owner_user_id FROM courses c WHERE c.subject_id=subjects.subject_id
                ORDER BY c.created_at,c.course_id LIMIT 1)
                WHERE subject_id LIKE 'USR:%' AND owner_user_id IS NULL""")
            # Forward-compatible local migration for databases created before the current OVAEL schema.
            columns = {row[1] for row in conn.execute("PRAGMA table_info(knowledge_chunks)").fetchall()}
            for name in ("owner_user_id", "course_id", "document_id"):
                if name not in columns:
                    conn.execute(f"ALTER TABLE knowledge_chunks ADD COLUMN {name} TEXT")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_owner ON knowledge_chunks(owner_user_id,subject_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_course ON knowledge_chunks(course_id,subject_id)")
            auth_columns = {row[1] for row in conn.execute("PRAGMA table_info(auth_sessions)").fetchall()}
            if "refresh_token_hash" not in auth_columns:
                conn.execute("ALTER TABLE auth_sessions ADD COLUMN refresh_token_hash TEXT")
            if "refresh_expires_at" not in auth_columns:
                conn.execute("ALTER TABLE auth_sessions ADD COLUMN refresh_expires_at TEXT")
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_auth_refresh_hash ON auth_sessions(refresh_token_hash) WHERE refresh_token_hash IS NOT NULL")
            teaching_columns = {row[1] for row in conn.execute("PRAGMA table_info(teaching_sessions)").fetchall()}
            if "course_id" not in teaching_columns:
                conn.execute("ALTER TABLE teaching_sessions ADD COLUMN course_id TEXT")
            if "version" not in teaching_columns:
                conn.execute("ALTER TABLE teaching_sessions ADD COLUMN version INTEGER NOT NULL DEFAULT 0")
            if "pending_turn_id" not in teaching_columns:
                conn.execute("ALTER TABLE teaching_sessions ADD COLUMN pending_turn_id TEXT")
            turn_columns = {row[1] for row in conn.execute("PRAGMA table_info(teaching_turns)").fetchall()}
            for name, definition in (
                ("status", "TEXT NOT NULL DEFAULT 'completed'"),
                ("request_hash", "TEXT"),
                ("response_json", "TEXT NOT NULL DEFAULT '{}'"),
            ):
                if name not in turn_columns:
                    conn.execute(f"ALTER TABLE teaching_turns ADD COLUMN {name} {definition}")
            generated_columns = {row[1] for row in conn.execute("PRAGMA table_info(generated_items)").fetchall()}
            if "calibration_bucket_key" not in generated_columns:
                conn.execute("ALTER TABLE generated_items ADD COLUMN calibration_bucket_key TEXT")
            user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
            if "role" not in user_columns:
                conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'learner'")
            course_columns = {row[1] for row in conn.execute("PRAGMA table_info(courses)").fetchall()}
            if "course_kind" not in course_columns:
                conn.execute("ALTER TABLE courses ADD COLUMN course_kind TEXT NOT NULL DEFAULT 'personal'")
            if "join_code_hash" not in course_columns:
                conn.execute("ALTER TABLE courses ADD COLUMN join_code_hash TEXT")
            pedagogy_columns = {row[1] for row in conn.execute("PRAGMA table_info(pedagogy_events)").fetchall()}
            for name in ("state_before_json", "state_after_json", "outcome_json"):
                if name not in pedagogy_columns:
                    conn.execute(f"ALTER TABLE pedagogy_events ADD COLUMN {name} TEXT NOT NULL DEFAULT '{{}}'")
            self.fts_available = False
            try:
                self._execute_schema(conn, FTS_SCHEMA)
                self.fts_available = True
                # Backfill any chunks missing from FTS. Checking only for an
                # entirely empty FTS table is insufficient after a runtime moves
                # from an SQLite build without FTS5 to one with FTS5 and then adds
                # newer indexed chunks: older rows would otherwise remain silently
                # invisible whenever FTS returns some candidates.
                conn.execute(
                    """
                    INSERT INTO knowledge_fts(chunk_id, content, topic, unit)
                    SELECT k.chunk_id, k.content, coalesce(k.topic,''), coalesce(k.unit,'')
                    FROM knowledge_chunks k
                    WHERE NOT EXISTS (
                      SELECT 1 FROM knowledge_fts f WHERE f.chunk_id=k.chunk_id
                    )
                    """
                )
            except sqlite3.OperationalError as exc:
                # FTS5 is optional in some embedded SQLite builds. Core persistence
                # must still initialize; retrieval will fall back to LIKE ranking.
                if "fts5" not in str(exc).lower() and "no such module" not in str(exc).lower():
                    raise
                self.fts_available = False
            conn.execute("PRAGMA user_version = 10")

    @staticmethod
    def _execute_schema(conn: sqlite3.Connection, script: str, *, skip_pragmas: bool = False) -> None:
        # executescript implicitly commits, which would split a migration into
        # partial schema changes. complete_statement also handles trigger bodies.
        statement = ""
        for line in script.splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                if not (skip_pragmas and statement.strip().upper().startswith("PRAGMA")):
                    conn.execute(statement)
                statement = ""
        if statement.strip():
            conn.execute(statement)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        with self.transaction() as conn:
            cur = conn.execute(sql, params)
            return cur.rowcount

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        with self.connection() as conn:
            return conn.execute(sql, params).fetchone()

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self.connection() as conn:
            return list(conn.execute(sql, params).fetchall())

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with self.transaction() as conn:
            conn.executemany(sql, rows)

    @contextmanager
    def coordination_lock(self, key):
        yield

    def close(self):
        pass

    @staticmethod
    def dumps(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def loads(value: str | None, default: Any) -> Any:
        if value is None or value == "":
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default
