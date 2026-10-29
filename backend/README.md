# OVAEL-X backend

The FastAPI backend for OVAEL-X (package `ovael-backend`, version 5.1.0). It serves personal courses, teaching sessions, assessment, learner evidence, private material, account access and MCP integrations.

For the product journey and diagrams, see the [project README](../README.md). The [architecture reference](../docs/harness/ARCHITECTURE_REFERENCE.md) describes module boundaries, and the [harness guide](../README_HARNESS.md) explains execution authority.

The API and durable worker share PostgreSQL in production. SQLite supports local use. Chat context inspection, the graded learner model and reviewed subject-harness profiles have separate ownership and memory boundaries. Operational migration, library promotion and restore procedures are in [OPERATIONS.md](../docs/implementation/OPERATIONS.md).

For pasted material → reviewed chapters → sequential text teaching, use the backend [text course API](../docs/implementation/TEXT_COURSES.md). It creates personal courses without a teacher account and resumes chapter progress through the existing lesson session.

## Install and run

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -c constraints-tested.txt -e '.[test]'
uvicorn adaptive_backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

Run `python -m adaptive_backend.worker` from a second terminal using the same environment and database configuration.

Optional extras:

| Extra | Installs | Purpose |
| --- | --- | --- |
| `ocr` | `pytesseract` | Local OCR. The Tesseract program must also be installed on the system. |
| `local-model` | `torch`, `transformers` | Offline model training utilities (`training.py`) |
| `test` | `pytest` | Test suite |

Audio and video material also need `ffmpeg` and `ffprobe` on the `PATH`.

`constraints-tested.txt` pins the FastAPI, Starlette, MCP, and SSE versions used for the published checks.

## Test

```bash
pytest -q
python -m compileall -q src scripts
```

## Demo

The normal API startup above creates no SDG learner account. Register through the frontend to start with an empty personal workspace; `ADAPTIVE_SEED_DEMO_DOMAINS=false` also disables built-in subject-pack initialization. `scripts/run_frontend_demo.py` is the separate version-2 populated demonstration, using `runtime/frontend-current-v2.db`. It is offline by default, creates source-backed courses and refuses unrecognized existing databases. See [demo fixtures](../docs/implementation/CURRENT_SDG.md).

## Configuration reference

All settings are read from environment variables by `Settings.from_env` in `src/adaptive_backend/config.py`. Invalid values are rejected at start-up. Boolean variables accept `1`, `true`, `yes`, or `on`.

### Storage and limits

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADAPTIVE_DB_PATH` | `./data/adaptive_learning.db` | SQLite database file |
| `OVAEL_DATABASE_URL` | unset | PostgreSQL connection URL; required for production |
| `OVAEL_PRODUCTION` | `false` | Enforce production authentication, transport and storage configuration |
| `OVAEL_LIVE_MODELS_ENABLED` | `false` | Separate production provider-spending gate |
| `OVAEL_AGENT_EXECUTION_ENABLED` | `false` | Enable the specialist/reviewer execution path |
| `OVAEL_HARNESS_LIBRARY_DIR` | unset | Reviewed subject-scoped guidance manifests and Markdown index |
| `OVAEL_HARNESS_RECIPE_PATH` | unset | Reviewed fallback context/tool recipe |
| `OVAEL_STORAGE_DIR` | `./data/uploads` | Uploaded material |
| `OVAEL_MAX_UPLOAD_BYTES` | `104857600` (100 MiB) | Largest accepted upload; minimum 1 MiB |
| `OVAEL_MAX_DOCUMENT_PAGES` | `4000` | Page, slide, or section limit per document (1 to 20000) |
| `OVAEL_MAX_EXTRACTED_CHARS` | `20000000` | Extracted-text limit per document |
| `ADAPTIVE_MEMORY_COMPACTION_SESSION_THRESHOLD` | `40` | Completed sessions before history is compacted (minimum 10) |
| `ADAPTIVE_SEED_DEMO_DOMAINS` | `true` | Seed the built-in subjects at start-up |

### Privacy, authentication, and access

| Variable | Default | Purpose |
| --- | --- | --- |
| `OVAEL_MEMORY_MODE` | `local_first` | `local_first` (temporary per-session learner state) or `server` (persistent) |
| `OVAEL_AUTH_REQUIRED` | `false` | When `true`, start-up requires `OVAEL_AUTH_SECRET` of at least 32 characters |
| `OVAEL_AUTH_SECRET` | random per process | Token signing secret. If unset, sessions end when the process restarts. |
| `OVAEL_ACCESS_TOKEN_MINUTES` | `60` | Access-token lifetime (minimum 5) |
| `OVAEL_SESSION_DAYS` | `14` | Refresh-session lifetime |
| `OVAEL_COOKIE_SECURE` | `false` | Mark cookies `Secure`; set to `true` behind HTTPS |
| `OVAEL_TRUSTED_HOSTS` | `localhost,127.0.0.1,::1,testserver` | Accepted `Host` headers |
| `OVAEL_ALLOWED_ORIGINS` | none | CORS allow-list; not needed when the frontend is served from the same origin |
| `OVAEL_PUBLIC_BASE_URL` | `http://localhost:8000` | Base URL used in MCP connection and hand-off links |
| `OVAEL_MCP_CONTEXT_TTL_SECONDS` | `900` | Lifetime of the MCP context capsule (minimum 60) |
| `OVAEL_ALLOW_TEACHER_SELF_REGISTRATION` | `false` | Allow teacher accounts without an invite |
| `OVAEL_TEACHER_INVITE_CODE` | unset | Invite code for teacher registration (at least 16 characters) |
| `ADAPTIVE_ENABLE_LEGACY_API` | `false` | Mount the legacy (non-`/v1`) API. Requires `ADAPTIVE_API_KEY` or `ADAPTIVE_ADMIN_API_KEY` |
| `ADAPTIVE_API_KEY` | unset | Bearer key for the legacy (non-`/v1`) API (at least 16 characters) |
| `ADAPTIVE_ADMIN_API_KEY` | unset | Bearer key for legacy curriculum mutation (at least 16 characters); also accepted as a general legacy key |
| `ADAPTIVE_ALLOW_REMOTE_WITHOUT_API_KEY` | `false` | Deprecated and ignored: the legacy API never trusts loopback origins |
| `ADAPTIVE_DEBUG` | `false` | Development only: exposes API docs and allows teacher self-registration. It no longer bypasses any access check |

### Language models

| Variable | Default | Purpose |
| --- | --- | --- |
| `OVAEL_GEMINI_API_KEY` | unset (falls back to `GEMINI_API_KEY`) | Google Gemini key. When set, Gemini is used instead of MiMo. |
| `OVAEL_GEMINI_MODEL` | `gemini-3.5-flash-lite` | Main Gemini model |
| `OVAEL_GEMINI_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Tried once when the main model returns 404, 408, 429 or 5xx, times out, or replies empty. Needs its own budget slot. Empty disables it. |
| `OVAEL_GEMINI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` | Gemini OpenAI-compatible endpoint |
| `OVAEL_MIMO_BASE_URL` | `https://token-plan-sgp.xiaomimimo.com/v1` | Default OpenAI-compatible provider endpoint |
| `OVAEL_MIMO_MODEL` | `mimo-v2.5` | Default provider model |
| `OVAEL_MIMO_API_KEY` | unset | Provider key. The default provider stays inactive until this is set. |
| `ADAPTIVE_TUTOR_URL`, `ADAPTIVE_TUTOR_MODEL`, `ADAPTIVE_TUTOR_API_KEY` | unset | Alternative OpenAI-compatible endpoint |
| `OVAEL_TUTOR_FALLBACK_MODELS` | unset | Up to two comma-separated alternate tutor models on the same endpoint; each attempt shares the root budget |
| `ADAPTIVE_LOCAL_MODEL_URL`, `ADAPTIVE_LOCAL_MODEL_API_KEY` | unset | Local model endpoint; preferred for bounded calls when set |
| `ADAPTIVE_LOCAL_MODEL_NAME` | `Qwen3-1.7B` | Local model name |
| `ADAPTIVE_SUPERVISOR_URL`, `ADAPTIVE_SUPERVISOR_MODEL`, `ADAPTIVE_SUPERVISOR_API_KEY` | unset | Separate model for validation and planning calls |
| `ADAPTIVE_REQUEST_TIMEOUT_SECONDS` | `90` | Timeout for provider and adapter requests |

The learner demo is offline by default. To use OpenRouter, set `OPENROUTER_API_KEY` and an explicit `OPENROUTER_MODEL` on the backend, then start `scripts/run_frontend_demo.py --live-models`. `OPENROUTER_VISION_MODEL` optionally selects a vision-capable model for image text extraction. Explicit `ADAPTIVE_TUTOR_*` and `ADAPTIVE_VISION_*` values override the aliases; generic vision uses `ADAPTIVE_VISION_URL`, `ADAPTIVE_VISION_MODEL`, and `ADAPTIVE_VISION_API_KEY`. Provider credentials belong on the backend, never in a `VITE_*` variable or browser storage. A configured flag is not proof that a key or model is valid; verify a live request after setup.

### MCP server and client

The official SDK's Streamable HTTP endpoint is `/mcp/`; `/mcp` redirects to it. `/mcp-legacy` is the separate limited compatibility RPC endpoint. The frontend dev proxy forwards `/mcp`, including subpaths, to the backend. For the local learner demo, `OVAEL_PUBLIC_BASE_URL` defaults to `http://127.0.0.1:5173`, so generated connection URLs and conversation handoffs use the frontend origin. In production set it to the externally reachable origin, proxy `/mcp/` to the backend, and configure `OVAEL_TRUSTED_HOSTS` and `OVAEL_ALLOWED_ORIGINS` for that deployment.

The learner uses Settings → Integrations and the backend MCP workflow. Configure exact permitted hosts and a reviewed tool policy; remote servers require HTTPS. A prompt can select a permitted service/tool automatically, while side effects require approval of the exact prepared action. Server annotations do not grant permissions. Credentials are supplied for the request, calls use single-use receipts, and connections close between operations. Unknown remote outcomes are not blindly retried. Provider configuration and protocol details are in [MCP_INTEGRATION.md](../docs/implementation/MCP_INTEGRATION.md).

### Session context and source research

| Variable | Default | Purpose |
| --- | --- | --- |
| `OVAEL_RLM_ENABLED` | `true` | Enable extended current-chat inspection; also retained by the legacy non-chat research adapter |
| `OVAEL_RLM_MAX_DEPTH` | `1` | Non-chat source-research planning depth (0 to 2) |
| `OVAEL_RLM_MAX_CALLS` | `4` | Call ceiling for stand-alone research outside a learner turn (1 to 12) |
| `OVAEL_RLM_CONTEXT_CHARS` | `14000` | Context size for research synthesis (2000 to 100000) |

`rlm.py` supplies current-session context, bounded search/read capabilities and answering preferences. Completed turns are retained/recalled only in server-memory mode with consent; local-first uses client-supplied context. `source_research.py` owns separate factual expansion. Both remain within their host capability and call limits. Neither changes model weights or grants new tool permissions.

### Adaptivity

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADAPTIVE_TARGET_SUCCESS` | `0.65` | Target probability of a correct answer (0.50 to 0.85) |
| `ADAPTIVE_MICRO_STAGE_SIZE` | `3` | Observations per difficulty micro-stage |
| `ADAPTIVE_MAX_DIFFICULTY_STEP` | `0.08` | Largest difficulty change per update (0.01 to 0.50) |

### Code execution

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADAPTIVE_EXTERNAL_SANDBOX_URL` | unset | External sandbox for running code answers; recommended for any shared deployment |
| `ADAPTIVE_ALLOW_LOCAL_CODE_EXECUTION` | `false` | Development only: run code in a resource-limited local process. This is not a complete security boundary. |

### Speech and media

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADAPTIVE_WHISPER_CPP_BIN`, `ADAPTIVE_WHISPER_CPP_MODEL` | unset | Local whisper.cpp speech-to-text |
| `ADAPTIVE_STT_URL`, `ADAPTIVE_STT_MODEL` | unset | OpenAI-compatible speech-to-text endpoint |
| `ADAPTIVE_STT_API_KEY` | unset | Optional bearer credential for the configured transcription endpoint |
| `ADAPTIVE_TTS_URL`, `ADAPTIVE_TTS_MODEL` | unset | Text-to-speech endpoint |
| `ADAPTIVE_TTS_API_KEY` | unset | Optional bearer credential for the configured synthesis endpoint |
| `OVAEL_VOICE_MAX_CALL_MINUTES` | `90` | Maximum voice-call duration (5 to 240) |

FFmpeg must be on PATH for audio/video material extraction. Image text extraction requires local Tesseract or a configured vision provider; recorded answers and media transcription require a configured speech adapter. These are runtime dependencies, not frontend capabilities that can be enabled by showing a button. Materials accepts documents, images, audio, and video in one upload flow, and failed extraction can be retried with `POST /v1/documents/{document_id}/retry` after setup is corrected. The retry preserves the original file and document ID and enforces ownership.

The learner UI accepts material up to 50 MB. Scanned PDFs render one bounded page at a time and attempt up to 30 new pages per pass. Successful page text is reused; `ready_partial` documents expose continuation and available/total page counts. The durable worker processes queued continuations. Speech answer clips retain their separate 25 MB service limit. PDF rendering uses pypdfium2 under a process-wide lock; OCR still requires a working recognition engine. Remote model-backed media also obeys production capability/spending gates; an endpoint setting alone does not establish availability.

`GET /v1/learning/sessions/{id}/review` returns an owner-scoped activity receipt; `POST` to that path optionally requests one bounded model summary. Neither operation creates learning evidence. `PATCH /v1/profile/study-preferences` stores format, pacing, and plain-language preferences for future explanations. Public illustration search and explicit vision explanation use `/v1/learning/illustrations` and `/v1/learning/illustrations/explain`; upstream availability is independent of endpoint implementation.
