from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc


def _csv(name: str, default: tuple[str, ...] = ()) -> tuple[str, ...]:
    value = os.getenv(name)
    if value is None:
        return default
    return tuple(part.strip() for part in value.split(",") if part.strip())


@dataclass(slots=True, frozen=True)
class Settings:
    db_path: Path
    tutor_url: str | None
    tutor_model: str | None
    tutor_api_key: str | None
    local_model_url: str | None
    local_model_name: str
    local_model_api_key: str | None
    supervisor_url: str | None
    supervisor_model: str | None
    supervisor_api_key: str | None
    allow_local_code_execution: bool
    external_sandbox_url: str | None
    whisper_cpp_bin: str | None
    whisper_cpp_model: str | None
    stt_url: str | None
    stt_model: str | None
    tts_url: str | None
    tts_model: str | None
    request_timeout_seconds: int
    memory_compaction_session_threshold: int
    adaptive_target_success: float
    adaptive_micro_stage_size: int
    adaptive_max_difficulty_step: float
    debug: bool
    # Access control is optional only for a loopback-only local deployment.
    api_key: str | None = None
    admin_api_key: str | None = None
    # Deprecated no-op: remote access to the legacy API is never granted without a key.
    allow_remote_without_api_key: bool = False
    # The non-/v1 compatibility API is off unless explicitly enabled, and always needs a key.
    enable_legacy_api: bool = False
    seed_demo_domains: bool = True
    # OVAEL application configuration. Cloud/model secrets remain runtime-only.
    auth_required: bool = False
    auth_secret: str | None = None
    access_token_minutes: int = 60
    session_days: int = 14
    mimo_base_url: str | None = None
    mimo_model: str | None = None
    mimo_api_key: str | None = None
    gemini_base_url: str | None = None
    gemini_model: str | None = None
    gemini_fallback_model: str | None = None
    gemini_api_key: str | None = None
    mcp_context_ttl_seconds: int = 900
    storage_dir: Path = Path("./data/uploads")
    max_upload_bytes: int = 100 * 1024 * 1024
    public_base_url: str = "http://localhost:8000"
    allowed_origins: tuple[str, ...] = ()
    trusted_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "::1", "testserver")
    cookie_secure: bool = False
    max_document_pages: int = 4000
    max_extracted_chars: int = 20_000_000
    memory_mode: str = "local_first"
    rlm_enabled: bool = True
    rlm_max_depth: int = 1
    rlm_max_calls: int = 4
    rlm_context_chars: int = 14000
    voice_max_call_minutes: int = 90
    # Privileged roles are not public self-service in production.  Local debug
    # builds may opt in explicitly; production can instead use a secret invite.
    allow_teacher_self_registration: bool = False
    teacher_invite_code: str | None = None
    mcp_allowed_hosts: tuple[str, ...] = ()
    # Exact endpoint -> reviewed tool policy, not credentials or remote hints.
    mcp_tool_policy_json: str = field(default="{}", repr=False)
    vision_url: str | None = None
    vision_model: str | None = None
    vision_api_key: str | None = None
    stt_api_key: str | None = None
    tts_api_key: str | None = None

    database_url: str | None = field(default=None, repr=False)
    production: bool = False
    background_documents: bool = False
    live_models_enabled: bool = False
    tutor_fallback_models: tuple[str, ...] = ()
    markdown_memory_enabled: bool = True
    graph_memory_enabled: bool = False
    agent_execution_enabled: bool = False
    memory_dir: Path | None = None
    model_input_token_limit: int = 16000
    model_output_token_limit: int = 2048
    model_token_cost_micros: int = 10
    request_cost_limit_micros: int = 600000
    account_daily_cost_micros: int = 10000000
    global_daily_cost_micros: int = 100000000
    live_turn_timeout_seconds: int = 45
    background_timeout_seconds: int = 120
    harness_recipe_path: Path | None = None
    harness_library_dir: Path | None = None

    def __post_init__(self) -> None:
        if self.database_url and not self.database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("database_url must be a PostgreSQL URL")
        if self.production:
            if not self.database_url or not self.auth_required or not self.cookie_secure or self.debug:
                raise ValueError("Production requires PostgreSQL, authentication, secure cookies, and debug disabled")
            if not self.auth_secret or len(self.auth_secret) < 32:
                raise ValueError("Production requires an auth_secret of at least 32 characters")
            if not self.allowed_origins or any(not v.startswith("https://") for v in self.allowed_origins):
                raise ValueError("Production requires explicit HTTPS origins")
            if self.allow_remote_without_api_key or self.allow_teacher_self_registration or self.allow_local_code_execution:
                raise ValueError("Unsafe production configuration")
        for name in ("model_input_token_limit", "model_output_token_limit", "model_token_cost_micros",
                     "request_cost_limit_micros", "account_daily_cost_micros", "global_daily_cost_micros",
                     "live_turn_timeout_seconds", "background_timeout_seconds"):
            if getattr(self, name) <= 0:
                raise ValueError(name + " must be positive")
        if self.request_timeout_seconds < 1:
            raise ValueError("request_timeout_seconds must be >= 1")
        if self.memory_compaction_session_threshold < 10:
            raise ValueError("memory_compaction_session_threshold must be >= 10")
        if not 0.50 <= self.adaptive_target_success <= 0.85:
            raise ValueError("adaptive_target_success must be in [0.50, 0.85]")
        if self.adaptive_micro_stage_size < 1:
            raise ValueError("adaptive_micro_stage_size must be >= 1")
        if not 0.01 <= self.adaptive_max_difficulty_step <= 0.50:
            raise ValueError("adaptive_max_difficulty_step must be in [0.01, 0.50]")
        if self.access_token_minutes < 5:
            raise ValueError("access_token_minutes must be >= 5")
        if self.session_days < 1:
            raise ValueError("session_days must be >= 1")
        if self.mcp_context_ttl_seconds < 60:
            raise ValueError("mcp_context_ttl_seconds must be >= 60")
        if self.max_upload_bytes < 1024 * 1024:
            raise ValueError("max_upload_bytes must be >= 1 MiB")
        if self.max_document_pages < 1 or self.max_document_pages > 20_000:
            raise ValueError("max_document_pages must be in [1, 20000]")
        if self.max_extracted_chars < 100_000:
            raise ValueError("max_extracted_chars must be >= 100000")
        if self.memory_mode not in {"local_first", "server"}:
            raise ValueError("memory_mode must be 'local_first' or 'server'")
        if not 0 <= self.rlm_max_depth <= 2:
            raise ValueError("rlm_max_depth must be in [0,2]")
        if not 1 <= self.rlm_max_calls <= 12:
            raise ValueError("rlm_max_calls must be in [1,12]")
        if not 2000 <= self.rlm_context_chars <= 100000:
            raise ValueError("rlm_context_chars must be in [2000,100000]")
        if not 5 <= self.voice_max_call_minutes <= 240:
            raise ValueError("voice_max_call_minutes must be in [5,240]")
        if self.teacher_invite_code is not None and len(self.teacher_invite_code) < 16:
            raise ValueError("teacher_invite_code must be at least 16 characters when configured")
        for name, value in (("api_key", self.api_key), ("admin_api_key", self.admin_api_key)):
            if value is not None and len(value) < 16:
                raise ValueError(f"{name} must be at least 16 characters when configured")

    @classmethod
    def from_env(cls) -> "Settings":
        db = Path(os.getenv("ADAPTIVE_DB_PATH", "./data/adaptive_learning.db")).expanduser()
        return cls(
            db_path=db,
            harness_recipe_path=Path(os.environ['OVAEL_HARNESS_RECIPE_PATH']) if os.getenv('OVAEL_HARNESS_RECIPE_PATH') else None,
            harness_library_dir=Path(os.environ['OVAEL_HARNESS_LIBRARY_DIR']) if os.getenv('OVAEL_HARNESS_LIBRARY_DIR') else None,
            database_url=os.getenv("OVAEL_DATABASE_URL") or None,
            production=_bool("OVAEL_PRODUCTION", False),
            background_documents=_bool("OVAEL_BACKGROUND_DOCUMENTS", False),
            live_models_enabled=_bool("OVAEL_LIVE_MODELS_ENABLED", False),
            tutor_fallback_models=_csv("OVAEL_TUTOR_FALLBACK_MODELS")[:2],
            markdown_memory_enabled=_bool("OVAEL_MARKDOWN_MEMORY_ENABLED", True),
            graph_memory_enabled=_bool("OVAEL_GRAPH_MEMORY_ENABLED", False),
            agent_execution_enabled=_bool("OVAEL_AGENT_EXECUTION_ENABLED", False),
            memory_dir=Path(os.environ["OVAEL_MEMORY_DIR"]).expanduser() if os.getenv("OVAEL_MEMORY_DIR") else None,
            model_input_token_limit=_int("OVAEL_MODEL_INPUT_TOKEN_LIMIT", 16000),
            model_output_token_limit=_int("OVAEL_MODEL_OUTPUT_TOKEN_LIMIT", 2048),
            model_token_cost_micros=_int("OVAEL_MODEL_TOKEN_COST_MICROS", 10),
            request_cost_limit_micros=_int("OVAEL_REQUEST_COST_LIMIT_MICROS", 600000),
            account_daily_cost_micros=_int("OVAEL_ACCOUNT_DAILY_COST_MICROS", 10000000),
            global_daily_cost_micros=_int("OVAEL_GLOBAL_DAILY_COST_MICROS", 100000000),
            live_turn_timeout_seconds=_int("OVAEL_LIVE_TURN_TIMEOUT_SECONDS", 45),
            background_timeout_seconds=_int("OVAEL_BACKGROUND_TIMEOUT_SECONDS", 120),
            vision_url=os.getenv("ADAPTIVE_VISION_URL") or ("https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_VISION_MODEL") and os.getenv("OPENROUTER_API_KEY") else None),
            vision_model=os.getenv("ADAPTIVE_VISION_MODEL") or os.getenv("OPENROUTER_VISION_MODEL") or None,
            vision_api_key=os.getenv("ADAPTIVE_VISION_API_KEY") or os.getenv("OPENROUTER_API_KEY") or None,
            mcp_allowed_hosts=_csv("ADAPTIVE_MCP_ALLOWED_HOSTS"),
            mcp_tool_policy_json=os.getenv("OVAEL_MCP_TOOL_POLICY_JSON", "{}"),
            tutor_url=os.getenv("ADAPTIVE_TUTOR_URL") or ("https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else None),
            tutor_model=os.getenv("ADAPTIVE_TUTOR_MODEL") or os.getenv("OPENROUTER_MODEL") or None,
            tutor_api_key=os.getenv("ADAPTIVE_TUTOR_API_KEY") or os.getenv("OPENROUTER_API_KEY") or None,
            local_model_url=os.getenv("ADAPTIVE_LOCAL_MODEL_URL") or None,
            local_model_name=os.getenv("ADAPTIVE_LOCAL_MODEL_NAME", "Qwen3-1.7B"),
            local_model_api_key=os.getenv("ADAPTIVE_LOCAL_MODEL_API_KEY") or None,
            supervisor_url=os.getenv("ADAPTIVE_SUPERVISOR_URL") or None,
            supervisor_model=os.getenv("ADAPTIVE_SUPERVISOR_MODEL") or None,
            supervisor_api_key=os.getenv("ADAPTIVE_SUPERVISOR_API_KEY") or None,
            allow_local_code_execution=_bool("ADAPTIVE_ALLOW_LOCAL_CODE_EXECUTION", False),
            external_sandbox_url=os.getenv("ADAPTIVE_EXTERNAL_SANDBOX_URL") or None,
            whisper_cpp_bin=os.getenv("ADAPTIVE_WHISPER_CPP_BIN") or None,
            whisper_cpp_model=os.getenv("ADAPTIVE_WHISPER_CPP_MODEL") or None,
            stt_url=os.getenv("ADAPTIVE_STT_URL") or None,
            stt_model=os.getenv("ADAPTIVE_STT_MODEL") or None,
            stt_api_key=os.getenv("ADAPTIVE_STT_API_KEY") or None,
            tts_url=os.getenv("ADAPTIVE_TTS_URL") or None,
            tts_model=os.getenv("ADAPTIVE_TTS_MODEL") or None,
            tts_api_key=os.getenv("ADAPTIVE_TTS_API_KEY") or None,
            request_timeout_seconds=_int("ADAPTIVE_REQUEST_TIMEOUT_SECONDS", 90),
            memory_compaction_session_threshold=_int(
                "ADAPTIVE_MEMORY_COMPACTION_SESSION_THRESHOLD", 40
            ),
            adaptive_target_success=_float("ADAPTIVE_TARGET_SUCCESS", 0.65),
            adaptive_micro_stage_size=_int("ADAPTIVE_MICRO_STAGE_SIZE", 3),
            adaptive_max_difficulty_step=_float("ADAPTIVE_MAX_DIFFICULTY_STEP", 0.08),
            debug=_bool("ADAPTIVE_DEBUG", False),
            api_key=os.getenv("ADAPTIVE_API_KEY") or None,
            admin_api_key=os.getenv("ADAPTIVE_ADMIN_API_KEY") or None,
            allow_remote_without_api_key=_bool("ADAPTIVE_ALLOW_REMOTE_WITHOUT_API_KEY", False),
            enable_legacy_api=_bool("ADAPTIVE_ENABLE_LEGACY_API", False),
            seed_demo_domains=_bool("ADAPTIVE_SEED_DEMO_DOMAINS", True),
            auth_required=_bool("OVAEL_AUTH_REQUIRED", False),
            auth_secret=os.getenv("OVAEL_AUTH_SECRET") or None,
            access_token_minutes=_int("OVAEL_ACCESS_TOKEN_MINUTES", 60),
            session_days=_int("OVAEL_SESSION_DAYS", 14),
            # Hackathon default: the operator-selected Singapore Token Plan
            # endpoint. The API key remains runtime-only and is never defaulted
            # or read from a repository file. If Xiaomi shows a different Token
            # Plan base URL for the account, that operator-provided URL wins.
            mimo_base_url=os.getenv(
                "OVAEL_MIMO_BASE_URL", "https://token-plan-sgp.xiaomimimo.com/v1"
            ).strip() or None,
            mimo_model=os.getenv("OVAEL_MIMO_MODEL", "mimo-v2.5").strip() or None,
            mimo_api_key=os.getenv("OVAEL_MIMO_API_KEY") or None,
            # Google Gemini through its OpenAI-compatible endpoint. Inactive
            # until a key is supplied at runtime; the fallback model is tried
            # once when the main model is unavailable.
            gemini_base_url=os.getenv(
                "OVAEL_GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"
            ).strip() or None,
            gemini_model=os.getenv("OVAEL_GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or None,
            gemini_fallback_model=os.getenv("OVAEL_GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite").strip() or None,
            gemini_api_key=os.getenv("OVAEL_GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or None,
            mcp_context_ttl_seconds=_int("OVAEL_MCP_CONTEXT_TTL_SECONDS", 900),
            storage_dir=Path(os.getenv("OVAEL_STORAGE_DIR", "./data/uploads")).expanduser(),
            max_upload_bytes=_int("OVAEL_MAX_UPLOAD_BYTES", 100 * 1024 * 1024),
            public_base_url=os.getenv("OVAEL_PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/"),
            allowed_origins=_csv("OVAEL_ALLOWED_ORIGINS", ()),
            trusted_hosts=_csv("OVAEL_TRUSTED_HOSTS", ("localhost", "127.0.0.1", "::1", "testserver")),
            cookie_secure=_bool("OVAEL_COOKIE_SECURE", False),
            max_document_pages=_int("OVAEL_MAX_DOCUMENT_PAGES", 4000),
            max_extracted_chars=_int("OVAEL_MAX_EXTRACTED_CHARS", 20_000_000),
            memory_mode=(os.getenv("OVAEL_MEMORY_MODE", "local_first").strip().lower()),
            rlm_enabled=_bool("OVAEL_RLM_ENABLED", True),
            rlm_max_depth=_int("OVAEL_RLM_MAX_DEPTH", 1),
            rlm_max_calls=_int("OVAEL_RLM_MAX_CALLS", 4),
            rlm_context_chars=_int("OVAEL_RLM_CONTEXT_CHARS", 14000),
            voice_max_call_minutes=_int("OVAEL_VOICE_MAX_CALL_MINUTES", 90),
            allow_teacher_self_registration=_bool("OVAEL_ALLOW_TEACHER_SELF_REGISTRATION", False),
            teacher_invite_code=os.getenv("OVAEL_TEACHER_INVITE_CODE") or None,
        )
