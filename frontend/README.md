# OVAEL-X web workspace

Version 5.1.0 · React 18, TypeScript and Vite.

The learner workspace connects course material to source-guided conversation and
practice. Home, Learn, Courses, Library, Progress, Connections and Settings share
an authenticated account context. Teacher course workspaces keep the selected class
while switching between overview, students, materials, curriculum and insights.

## Run

Start the FastAPI backend on `127.0.0.1:8000`, then:

```powershell
npm ci
npm run build
npm start
```

Open **http://127.0.0.1:5173**. Create an account and save its recovery key. Normal
registration starts an empty workspace; synthetic data is optional and separate.
The [project guide](../README.md) describes backend and provider configuration.

`npm start` serves the built app on loopback, compresses text assets, caches
content-hashed files and revalidates HTML. It streams `/v1`, `/mcp`, `/health` and
`/readyz` to the backend. Use this setup for direct/tunnel testing. After editing,
stop the server, rebuild and restart. Public hosting uses the Caddy/Docker deployment.

For hot-reload development, use `npm run dev`; Vite proxies the same API routes.
`npm run preview` is only a local build preview.

## Courses and conversation

Courses → Paste material accepts a goal and source text. Review, edit, reorder or
remove chapters before creation. A stable key/payload protects uncertain creation
retries, and Courses stays mounted after its first visit to retain that state.
Explicit reload/leave warnings protect pending in-memory drafts; they are not a
durable offline save.

Continue opens the saved text-course lesson. Learn shows chapter position, sourced
teaching, separate Ask a question and Submit answer actions, and explicit chapter
advancement. Revision conflicts reload the saved state rather than blindly applying
an action twice. Main destinations support URL navigation and browser back/forward.

The shared teaching controller owns session recovery and pending-turn identity.
Screen components load on demand. Sign-in includes an illustrative interactive
lesson preview with no background media or model calls.

## Material, privacy and tools

The Library displays document processing state and inspection controls. Markdown,
math and bounded diagrams render through the existing safe content components.
Image/audio transcription must be reviewed before use as an answer. OCR, live
teaching and speech depend on configured backend services.

Connections prepares and approves actions through the backend. The browser does
not contact remote MCP servers directly. Provider keys remain server-side; optional
MCP access credentials are request-only screen state. Learner memory and privacy
preferences are controlled in Settings.

## Checks

```powershell
npm test
npm run lint
npm run build
```

`npm test` runs local contract/server checks. Browser scripts in `tests/` are
explicitly invoked and describe their required account/data setup. The fresh-account
live browser scenario registers through the real UI and can spend provider quota;
it is not included in the ordinary suite. Its private artifacts stay in ignored
backend runtime storage.

See the [harness guide](../README_HARNESS.md) and
[text-course contract](../docs/implementation/TEXT_COURSES.md) for backend boundaries.
