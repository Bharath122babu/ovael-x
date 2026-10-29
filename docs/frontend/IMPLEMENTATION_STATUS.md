# Frontend implementation status

The feature-preservation ledger is **awaiting owner review** and remains a release gate. Its static inventory records event-handler locations, but many actions still need a full API, permission, retry and test audit. The visual directions, usability study and full-app accessibility acceptance described in the supplied standard are not complete.

## Sign-in lesson preview — 28 October 2026

The decorative orbit panel is replaced by a warm paper-style, explicitly illustrative
DBMS lesson preview. Three keyboard-operable buttons switch between notes, a worked
example and a practice prompt without submitting the auth form or making model
requests. Connection text reflects backend connection state; a credential error is
not presented as a system fault. The preview uses existing icons, CSS and system
fonts, with no image/video download or pointer-animation loop. The sign-in and
registration flows remain owned by the existing form.

Validation: lint, production build and 48 existing automated checks passed. The
focused auth-preview browser flow verified switching, keyboard activation, retained
form input, no mutation requests from the preview, reduced motion, no page errors
and no horizontal overflow at 320, 390, 768, 1024, 1440 and 1920 pixels. Desktop
and mobile renders were visually inspected. This does not establish a complete
screen-reader audit. Screenshots remain in ignored runtime storage; no media was
added to tracked source.

## Implemented in this change

- A learner Home screen shows the active session when present, plus real course and document lists; its continue action reopens the session. Primary navigation labels are Home, Learn and Library alongside the existing destinations.
- Personal text courses: paste material, review and edit goal/chapter titles and content, reorder/remove chapters, create with an idempotency key, see source processing status, and start/resume an existing course lesson.
- Existing course-card Continue opens the saved text-course lesson when available. Ordinary courses and explicit topic launches keep their existing path.
- The lesson shows its current chapter and allows explicit advancement. A draft or active question requires a confirmation before it is cleared. After advancing, previous chapter messages remain in the session but are hidden until new chapter content is requested, to avoid misidentifying old excerpts as the new chapter.
- The composer labels question and answer actions separately; its mode controls are keyboard-operable toggle buttons. Teacher course header icon buttons have accessible names. A warm canvas token and scoped text-course/lesson styles use the existing CSS structure.
- Main destinations have URL paths and support refresh and browser back/forward. Teacher navigation keeps the selected class while switching its five sections. Learner Library and Progress use clearer headings, and the accessibility panel avoids claiming an unverified full keyboard audit.
- Chapter navigation reloads the current lesson on a revision conflict so a lost control response can be reconciled without silently applying the navigation twice. Browser reload/leave warnings protect in-memory answer drafts and uncertain requests where the browser supports them.

## Evidence and limitations

`frontend/tests/text-course.browser.mjs` exercises a synthetic learner with the real local backend, including a deliberately lost creation response, navigation away and retry with identical key/body, a lost chapter-control response followed by conflict recovery, labelled second-chapter excerpt, question intent, reload, browser back/forward, and course-card resume. It visits Library, Progress and Settings and checks viewport overflow at eight widths. `frontend/tests/teacher-workspace.browser.mjs` smoke-tests a synthetic teacher account's selected class across the five current tabs. Both require the local synthetic demo and Playwright; the teacher test requires a teacher account in that isolated demo database. These tests create synthetic courses and are not intended for a real account or production database.

The demo has no live model. Course planning follows source structure; teaching output quality is not validated. Completed navigation is not a mastery claim. Text-course creation retry state remains in memory across in-app navigation. The browser warns before reloading or leaving while a retry is unresolved; if the user nevertheless leaves or reloads, that in-memory retry is lost. The backend can report a changed/deleted source, but this UI does not yet provide a complete source revision/replanning workflow.

Resource-specific deep links and shareable filters, full teacher redesign, screen-reader audit, 200%/400% zoom audit, usability study, production performance measurement, and owner ledger sign-off remain open. The existing settings, materials, evidence, integrations and teacher actions remain in place; they have not all been browser-verified during this change.

## Startup loading pass — 28 October 2026

Workspaces and learner screens now load on demand. The course screen first mounts
when visited and remains mounted for that signed-in learner to retain creation
retry identity. Background video/poster downloads are removed from sign-in. An
interrupted screen download shows a recovery action. The built-app local server
(`npm run build`, then `npm start`) replaces Vite for direct/tunnel testing on port
5173, with gzip text delivery, immutable hashed assets, revalidated HTML, streamed
same-origin API forwarding, and no caching of API responses. Production Caddy also
sets asset caching without falling back to HTML for missing asset chunks. Its
configuration has not been deployed or validated with a running Caddy instance.

The original development startup exceeded the 30-second navigation timeout in a
cold Chromium test at 1.6 Mbps, 150 ms latency, and 4x CPU slowdown. The built app
made sign-in enabled in 1,992 ms in the same simulated conditions, with 6 requests,
128,218 transferred bytes, no background media, no development source modules,
and no workspace chunks before sign-in. This is a single local controlled sample,
not a measurement of the user's 10-minute tunnel report or a production Web Vitals
claim. The entry JavaScript decreased from approximately 701 KB raw / 202 KB gzip
to 221 KB raw / 70 KB gzip; large Mermaid layout engines remain separate and load
when required. Authenticated refresh still requests the shared data collections;
screen-specific data-fetch redesign is deferred to preserve session/consent behavior.

Validation: lint and build passed; 48 contract/server tests passed, including gzip,
HTML revalidation, missing assets, traversal/junction containment, cookie/CSRF and
idempotency forwarding, unbuffered MCP event delivery, and backend failure handling. The real local synthetic
learner browser flow passed creation retry, chapter conflict/reload/resume and
responsive navigation. The teacher browser flow passed class-context retention
across all five tabs. No live model/provider output was tested. No commit or push
was made for this pass.
