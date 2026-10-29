# Runs an isolated synthetic account/database, never the real learner database.
$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path $PSScriptRoot -Parent
foreach ($name in @('gemini-evaluation.env')) {
    $configPath = Join-Path $backendRoot "runtime/$name"
    if (-not (Test-Path -LiteralPath $configPath)) { throw "Missing local evaluation configuration: $name" }
    foreach ($line in [IO.File]::ReadAllLines($configPath)) {
        if ($line -match '^([A-Z_][A-Z0-9_]*)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') }
    }
}
# Prepared NotebookLM policy is activated separately after Google login and
# operator access isolation; public synthetic demo credentials must not reach it.
$env:ADAPTIVE_MCP_ALLOWED_HOSTS = ''
$env:OVAEL_MCP_TOOL_POLICY_JSON = '{}'
$env:ADAPTIVE_TUTOR_API_KEY = $env:GEMINI_API_KEY
$env:ADAPTIVE_TUTOR_URL = 'https://generativelanguage.googleapis.com/v1beta/openai/'
$env:ADAPTIVE_TUTOR_MODEL = 'gemini-3.1-flash-lite'
$env:OVAEL_TUTOR_FALLBACK_MODELS = 'gemini-3.5-flash-lite'
$env:OVAEL_MIMO_API_KEY = ''
$env:ADAPTIVE_LOCAL_MODEL_URL = ''
$env:ADAPTIVE_SUPERVISOR_URL = ''
$env:OVAEL_LIVE_MODELS_ENABLED = 'true'
$env:OVAEL_AGENT_EXECUTION_ENABLED = 'true'
$env:OVAEL_ACCOUNT_DAILY_COST_MICROS = '1000000'
$env:OVAEL_GLOBAL_DAILY_COST_MICROS = '1000000'
$env:OVAEL_MODEL_OUTPUT_TOKEN_LIMIT = '1600'
Push-Location $backendRoot
try { & ./.venv/Scripts/python.exe scripts/run_frontend_demo.py --db runtime/frontend-current-v2.db --live-models }
finally { Pop-Location }
