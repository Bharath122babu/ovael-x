# Current text-first demo and SDG

28 October 2026. Version 2 replaces the active frontend demo's old voice-first
persona, generic course shells, fixed mastery overlays and retained fake answers.
The legacy SDG account helper remains for historical CLI/regression compatibility;
the current frontend launcher no longer calls it.

`backend/demo/current_courses.json` is an authored synthetic fixture catalog, not
a supplied new external dataset or a verified complete curriculum. It defines:

| Course | Chapters | Initial state |
|---|---:|---|
| DBMS foundations | 3 | Active session at chapter 2: Primary and foreign keys |
| Python foundations | 3 | Completed navigation; no assessed mastery |
| Algebra foundations | 3 | Ready to start |
| Responsible AI study | 2 | Ready to start |

`backend/scripts/seed_current_demo.py` registers an explicitly synthetic learner,
creates private text courses through authenticated application routes, processes
their material, and sets chapter positions through revision-checked lesson controls.
Seeding disables providers and specialist execution, so it incurs no model calls.
No answer submissions, learner evidence, fabricated grades or mastery are inserted.
The completed Python lesson records navigation only. The DBMS course-card Continue
action resumes its server session without requiring a seeded browser-storage key.

The 11 chapter concepts each receive six simulation records in the separate SDG
tables: grounded explanation, reviewed MCQ, same-chat correction, cross-chat
isolation, repeated-item practice, and chapter resume. Their expected contracts
describe what to evaluate; observed_live_result is null. Simulated improvement
flags remain labelled synthetic and are not empirical evaluation results.
Generation defaults to public concepts/public verified sources; private source
references require an explicitly synthetic owner and stay scoped to that owner.

The new default database is `backend/runtime/frontend-current-v2.db`. Existing
recognized version-2 databases are not refilled repeatedly, preserving learner
edits and request identities. Other databases are refused. Old demo databases are
retained as local backups and are no longer used by the current launcher. Failed
staging seeds remain in ignored runtime storage for diagnosis; only a completed
seed is published. Do not point historical destructive demo tools at real data.

The Gemini evaluation launcher now uses this dataset. NotebookLM remains separate
and inactive pending authenticated, isolated operator access. No video generator
is added by this data refresh. Live-provider quality limitations still apply.

Verification: six focused seed/SDG tests passed, covering source ingestion, chapter
state, zero fabricated evidence, no provider calls, rerun preservation, refusal of
unrecognized databases and exclusion of another owner's source references. Ruff
passed. A real local browser signed in, selected DBMS Continue and displayed
chapter 2 of 3 with the correct heading and no page errors. Browser verification
used the existing session and made no generation request. No production migration,
commit, push or merge was performed.
