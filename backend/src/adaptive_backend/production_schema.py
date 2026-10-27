"""Additive, dialect-neutral schema for durable work and readable memory."""

PRODUCTION_SCHEMA = """
CREATE TABLE IF NOT EXISTS text_course_plans (
    course_id TEXT PRIMARY KEY REFERENCES courses(course_id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id),
    request_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    source_text TEXT NOT NULL,
    document_id TEXT,
    UNIQUE(owner_user_id,request_key)
);
CREATE TABLE IF NOT EXISTS adaptive_posteriors (
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    model_version TEXT NOT NULL,
    log_weights_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id,subject_id,concept_id),
    FOREIGN KEY(user_id,subject_id,concept_id)
        REFERENCES adaptive_state(user_id,subject_id,concept_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS mcp_connection_leases (
    lease_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mcp_invocations (
    invocation_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    arguments_hash TEXT NOT NULL,
    credential_hash TEXT NOT NULL,
    schema_hash TEXT NOT NULL,
    policy_hash TEXT NOT NULL,
    effect TEXT NOT NULL CHECK(effect IN ('read','create')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','executing','completed','unknown','cancelled')),
    expires_at REAL NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mcp_invocations_owner ON mcp_invocations(user_id,created_at);
CREATE TABLE IF NOT EXISTS api_rate_windows (
    window_id TEXT PRIMARY KEY,
    requests INTEGER NOT NULL DEFAULT 0,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS worker_heartbeats (
    worker_id TEXT PRIMARY KEY,
    seen_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS curriculum_versions (
    subject_id TEXT PRIMARY KEY REFERENCES subjects(subject_id) ON DELETE CASCADE,
    revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS memory_scopes (
    scope_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    course_id TEXT NOT NULL DEFAULT '',
    generation INTEGER NOT NULL DEFAULT 0,
    UNIQUE(user_id,subject_id,course_id)
);
CREATE TABLE IF NOT EXISTS memory_documents (
    document_id TEXT PRIMARY KEY,
    scope_id TEXT NOT NULL REFERENCES memory_scopes(scope_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK(kind IN ('overview','gaps','session','note','handoff')),
    title TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0,
    storage_key TEXT,
    content_hash TEXT,
    evidence_watermark TEXT,
    deleted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_documents_scope ON memory_documents(scope_id,deleted,kind);
CREATE TABLE IF NOT EXISTS memory_revisions (
    document_id TEXT NOT NULL REFERENCES memory_documents(document_id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    content_hash TEXT NOT NULL,
    source_event_ids_json TEXT NOT NULL DEFAULT '[]',
    search_text TEXT NOT NULL,
    generation INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(document_id,revision)
);
CREATE TABLE IF NOT EXISTS durable_jobs (
    job_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    course_id TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','succeeded','failed','cancelled')),
    attempts INTEGER NOT NULL DEFAULT 0,
    lease_token TEXT,
    lease_until REAL,
    available_at REAL NOT NULL,
    result_json TEXT NOT NULL DEFAULT '{}',
    error_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id,kind,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_durable_jobs_claim ON durable_jobs(status,available_at,lease_until);
CREATE TABLE IF NOT EXISTS inference_roots (
    root_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    max_calls INTEGER NOT NULL,
    used_calls INTEGER NOT NULL DEFAULT 0,
    max_tokens INTEGER NOT NULL,
    reserved_tokens INTEGER NOT NULL DEFAULT 0,
    max_cost_micros INTEGER NOT NULL,
    reserved_cost_micros INTEGER NOT NULL DEFAULT 0,
    deadline REAL NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inference_reservations (
    reservation_id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL REFERENCES inference_roots(root_id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    route TEXT NOT NULL,
    tokens INTEGER NOT NULL,
    cost_micros INTEGER NOT NULL,
    actual_input_tokens INTEGER,
    actual_output_tokens INTEGER,
    status TEXT NOT NULL DEFAULT 'reserved',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS spending_windows (
    window_id TEXT PRIMARY KEY,
    reserved_cost_micros INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS agent_tasks (
    task_id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL REFERENCES inference_roots(root_id) ON DELETE CASCADE,
    parent_id TEXT REFERENCES agent_tasks(task_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    course_id TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL,
    depth INTEGER NOT NULL DEFAULT 0 CHECK(depth IN (0,1)),
    scope_generation INTEGER NOT NULL,
    curriculum_hash TEXT NOT NULL,
    objective TEXT NOT NULL,
    source_ids_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'authorized',
    artifact_json TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_owner ON agent_tasks(user_id,subject_id,created_at);
"""
