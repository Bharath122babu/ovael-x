# Single-operator local evaluation only; never expose this unauthenticated port.
$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path $PSScriptRoot -Parent
$workspace = Join-Path $backendRoot 'runtime/notebooklm-files'
New-Item -ItemType Directory -Path $workspace -Force | Out-Null
$env:NLM_PROFILE = 'ovael-study'
$env:NOTEBOOKLM_ALLOWED_FILE_DIRS = $workspace
$env:NOTEBOOKLM_DOWNLOAD_DIR = $workspace
$env:NOTEBOOKLM_RATE_LIMIT_MAX_RETRIES = '0'
$env:NOTEBOOKLM_DISABLED_GROUPS = 'notebooks_read,notebooks_manage,sources_read,sources_manage,chat,query_multi,organization,automation,notes,aliases,auth,server,usage,sharing,research,studio'
$env:NOTEBOOKLM_ENABLED_TOOLS = 'server_info,notebook_create,notebook_get,source_add,source_get_content,notebook_query_start,notebook_query_status,studio_create,studio_status'
& notebooklm-mcp --transport http --host 127.0.0.1 --port 8766 --path /mcp
