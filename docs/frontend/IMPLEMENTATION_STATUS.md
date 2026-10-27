# Frontend implementation status

The feature-preservation ledger is **awaiting owner review** and remains a release gate. Its static inventory records event-handler locations, but many actions still need a full API, permission, retry and test audit. The visual directions, usability study and full-app accessibility acceptance described in the supplied standard are not complete.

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
