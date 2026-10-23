# On-demand education tools through MCP

Implemented 23 October 2026. The user authorized completion of the generic integration and chose **configure providers later**. No real ChatGPT/Google account, browser cookie, paid generation job or external MCP provider was configured or called during verification.

**Automatic-selection update:** the learner now describes the desired outcome without choosing a server, tool or JSON arguments. The backend chooses from operator-reviewed services. Manual discovery/selection is retained under Advanced. The supplied `harness2-main.zip` was reviewed as reference material, not installed or executed; see [the Harness² review](../reviews/2026-10-23-harness/HARNESS2_AND_AUTOMATIC_SELECTION.md).

## How it works

```mermaid
sequenceDiagram
    actor Learner
    participant UI as Connections screen
    participant API as OVAEL backend
    participant Model as Configured text model
    participant MCP as Reviewed MCP provider
    Learner->>UI: Describe the desired learning outcome
    UI->>API: Automatic preparation (request-only credential map)
    opt Multiple configured services
        API->>Model: Choose service/tool from reviewed local catalog
        Model-->>API: Permitted service/tool or clarification
    end
    API->>MCP: Open only selected service, discover schema
    MCP-->>API: Tool catalog
    Note over API,MCP: Close connection
    API->>Model: Prepare schema-bound tool arguments
    Model-->>API: Tool arguments or clarification
    API-->>UI: Single-use proposal with exact arguments
    Learner->>UI: Review and approve
    UI->>API: Execute this exact action once
    API->>MCP: Open, recheck schema, call tool once
    MCP-->>API: Text, structured result, or remote job ID
    Note over API,MCP: Close connection
    API-->>UI: Untrusted result and action status
    opt Learner explicitly saves result
        UI->>API: Import returned text as study material
    end
```

The frontend owns prompt entry, argument preview, approval, local cancellation, status checks and optional import. Service/tool selection is automatic. Optional access tokens are entered by configured endpoint under Service access; each token is forwarded only to its matching selected endpoint and bound into that action's approval digest. The frontend never connects directly to a remote MCP server. Tokens exist only in screen state and request bodies; clear credentials or leave the screen to discard them. They are not saved to localStorage, Markdown, receipts or a connection pool. Production must serve the frontend and backend over HTTPS and keep request-body logging disabled.

The backend owns authentication/CSRF, endpoint and tool policy, schema validation, bounded model planning, connection admission, cancellation, deadlines and single-use execution. A server's description or `readOnlyHint` cannot grant permissions. MCP's specification explicitly treats annotations as hints, not trustworthy authorization. [MCP schema](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-06-18/schema.mdx)

## Operator configuration

Both settings are required for execution. These are **illustrative tool names**, not preconfigured services. Replace them with an operator-reviewed server's actual endpoint and schemas. Do not put a token in either setting.

```dotenv
ADAPTIVE_MCP_ALLOWED_HOSTS=education-tools.example.com
OVAEL_MCP_TOOL_POLICY_JSON={"https://education-tools.example.com/mcp/":{"create_course":{"effect":"create","description":"Create a course draft and practice MCQs in the connected account; provider charges may apply."},"create_video":{"effect":"create","description":"Start a video draft from explicitly supplied source text; provider charges may apply."},"get_job":{"effect":"read","description":"Read the status of the supplied remote job ID."}}}
```

Exact endpoint strings, including path and trailing slash, must match. Only reviewed `read` and `create` grants are supported. Do not grant shell/file-system/code-execution tools, arbitrary URL proxies, publication, deletion or other broad administrative functions. Isolate education-specific tools at the provider if its general catalog is larger than 100 tools or requires pagination.

Production uses HTTPS endpoints that resolve to public addresses, rejects redirects, ignores environment proxies and denies another transport endpoint. DNS checks are defense in depth and do not pin the connected address: enforce destination restrictions with the deployment's network egress controls as well. Never allow cloud metadata or private infrastructure destinations through an egress proxy.

Automatic selection needs the existing text-provider configuration and `OVAEL_LIVE_MODELS_ENABLED=true`. A single configured endpoint uses at most **one** model call to choose a permitted tool and prepare arguments. Multiple endpoints use at most **two** calls sharing one durable root: choose from the trusted local catalog, then prepare arguments from the chosen service's current schema. Only the chosen MCP endpoint is contacted. The root has a 60-second deadline and is closed afterward. Ordinary learning turns retain their existing budget; this is a separate user-requested preparation operation.

When no suitable tool or required source/ID is available, the model can return a strict clarification question. No tool runs and no approval receipt is created for a clarification. Unsupported/malformed routing is rejected; there is no fallback to the first listed tool or another provider. Manual action preparation works without a model. Learner history, saved notes, source files and provider credentials are never attached automatically to the model prompt or remote call. Users explicitly supply any text or document identifiers they choose to share.

The authenticated `GET /v1/connections/servers/configured` endpoint reads only local metadata and opens no MCP connection. `POST /v1/connections/servers/automatic` accepts the objective and optional request-only credentials keyed by configured endpoint; client-supplied routing fields are rejected. The existing manual preparation and exact-action execution endpoints remain available for compatibility.

## Lifecycle and outcomes

- No outbound connection opens on application startup, page load, idle time or polling of OVAEL's local action status. Discovery, preparation and execution each open and close their own official SDK HTTP session. There are no stdio subprocesses or always-running outbound clients. [Official SDK client lifecycle](https://py.sdk.modelcontextprotocol.io/client/)
- Each network session has a 25-second total deadline, a 2 MiB wire-byte ceiling, bounded SSE events and a 100 KB returned text/structured-data limit. Catalogs and argument/schema sizes are bounded. Sampling, roots callbacks, elicitation and automatic tool-call retries are unavailable.
- The shared database admits at most four outbound connections globally and one per account. Leases expire after 90 seconds if the process crashes; normal exits remove them. Discovery/preparation/execution also share a 12-request/account/minute limit.
- The five-minute approval receipt binds account, exact endpoint, tool, per-receipt credential digest, arguments hash, current schema and operator policy. Changed arguments/credentials/schema/policy require a new preparation. Tokens, prompts, arguments and outputs are absent from receipts. Old receipts are removed opportunistically after 24 hours, and account erasure removes that account's receipts and leases.
- A database compare-and-set claims the receipt before network I/O. Repeated clicks, concurrent processes, expired approvals and replayed execute requests cannot send the same receipt again. A transport guard additionally refuses a second `tools/call` POST in that connection.
- Disconnect, cancellation or an ambiguous error closes the local connection and records an **unknown** outcome if execution had begun. Check the provider before creating a new action. This prevents local automatic replay; it cannot guarantee exactly-once behavior inside a third-party service or undo work already accepted there.
- **Closing MCP does not stop a remote video render.** A generation tool should return a job ID quickly. Later, prepare and approve a separate status/read call; that connection also closes afterward. A provider-specific cancellation tool would need its own reviewed policy and contract. Local cancellation alone is never advertised as remote cancellation.
- OVAEL's text-model budget covers the proposal, not arbitrary third-party tool billing. Operator/provider quotas and the displayed per-action approval govern those costs. Do not enable unattended paid tool chains without provider-specific metering and limits.

Returned material remains untrusted. It is displayed with the existing safe Markdown renderer, never executed. Remote image markup is omitted. Saving a result imports study material; it does not publish a course, validate MCQ correctness or change grades/mastery. Operator-controlled tool descriptions appear in the approval screen rather than relying on remote descriptions.

## Course/MCQ and NotebookLM examples

For a reviewed `create_course` server, the learner can enter “Create a beginner photosynthesis course with five practice MCQs,” inspect the proposed JSON, then approve one call. A server may implement this using an OpenAI-compatible generation API. A ChatGPT subscription is not an API credential, and OpenAI's public Docs MCP provides documentation rather than generation. ChatGPT can instead act as an MCP **client** of an application server. [OpenAI Docs MCP](https://developers.openai.com/learn/docs-mcp), [custom MCP servers in ChatGPT](https://developers.openai.com/api/docs/guides/custom-mcp-server)

Google documents video overviews in its Notebook product and preview Enterprise APIs for notebooks and sources. These sources do **not** establish that a public, supported NotebookLM video-generation MCP endpoint is available for this project. Its actual provider endpoint/authentication/API permissions must be verified before adding `create_video`; no unofficial cookie extraction or browser-session automation is included here. [Google video overviews](https://support.google.com/gemininotebook/answer/16454555?hl=en), [Enterprise notebook API](https://docs.cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/api-notebooks)

## Inbound MCP remains separate

OVAEL also exposes its existing `/mcp/` server so external clients can access eight scoped learning tools with revocable, expiring access grants. Keeping that HTTP route available does not hold an outbound connection open. The Connections screen now calls these **access grants**, not active connections. Inbound authorization, context expiry, source ownership and evidence validation remain enforced by `MCPService` and its official protocol adapter. A client-specific OAuth integration may still be required; do not assume every client accepts the displayed bearer configuration.

## Code ownership and verification

The five canonical harness modules are `harness/contracts.py`, `tools.py`, `runtime.py`, `budget.py` and `providers.py`. Eight old flat paths are explicit compatibility imports only. Application callers use the canonical owners; ContextVars and ledgers retain a single identity. Internal persisted specialists now use the registry for `materials.search`, `materials.read`, `memory.read` and `learning.read_progress`. Files are addressed through authorized source IDs rather than arbitrary paths. These read capabilities cannot invoke remote MCP writes or commit learner evidence.

The earlier trusted callback wrapper remains trusted application code, not a sandbox for arbitrary Python. Whole-project domain rearrangement, richer assessment contracts and autonomous recipe improvement are separate work; this generic MCP integration does not claim to implement those planned stages. Python 3.15 remains an isolated experiment.

Regression evidence is recorded in [integration verification](../reviews/2026-10-23-harness/INTEGRATION_VERIFICATION.json). Local synthetic tests do not certify real provider quality, costs, video generation or a public production launch.
