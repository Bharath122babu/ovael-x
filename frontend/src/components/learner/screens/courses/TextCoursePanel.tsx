import { useEffect, useRef, useState } from "react";
import { api } from "../../../../api";
import { useOvael } from "../../../../context/OvaelContext";
import { useTeaching } from "../../../../context/TeachingContext";

type Chapter = { title: string; text: string };
type Preview = { title: string; goal: string; goal_needs_review: boolean; scope: string; chapters: Chapter[] };
type CoursePlan = { course_id: string; status: string; ready_to_start: boolean; plan: { goal: string; steps: Array<{ step_id: string; title: string }> } };
type CreateAttempt = { key: string; payload: { title: string; goal: string; chapters: Chapter[] } };

export function TextCoursePanel({ selectedCourseId, onCreated, onOpened }: {
  selectedCourseId: string; onCreated: (id: string) => void; onOpened: () => void;
}) {
  const { refresh } = useOvael();
  const teaching = useTeaching();
  const [expanded, setExpanded] = useState(false);
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [course, setCourse] = useState<CoursePlan | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmFinish, setConfirmFinish] = useState(false);
  const attempt = useRef<CreateAttempt | null>(null);
  const locked = Boolean(attempt.current);

  useEffect(() => {
    if (!locked) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [locked]);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    setCourse(null);
    if (!selectedCourseId) return;
    const check = async () => {
      try {
        const next: CoursePlan = await api(`/v1/study-courses/${encodeURIComponent(selectedCourseId)}`);
        if (!active) return;
        setCourse(next);
        if (["uploaded", "processing", "awaiting_ingestion"].includes(next.status)) timer = setTimeout(check, 3000);
      } catch (e) {
        // Most existing courses have no text-course plan. Keep their normal controls.
        if (active && (e as { status?: number }).status !== 404) setError(e instanceof Error ? e.message : "Could not load course status.");
      }
    };
    void check();
    return () => { active = false; if (timer) clearTimeout(timer); };
  }, [selectedCourseId]);

  async function prepare(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setError("");
    try {
      const result: Preview = await api("/v1/study-courses/preview", "POST", { title: title.trim(), ...(goal.trim() ? { goal: goal.trim() } : {}), text });
      setPreview(result);
      setGoal(result.goal);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not prepare chapters."); }
    finally { setBusy(false); }
  }
  async function create() {
    if (!preview || busy) return;
    if (!attempt.current) attempt.current = { key: crypto.randomUUID(), payload: { title: preview.title, goal: goal.trim(), chapters: preview.chapters } };
    setBusy(true); setError("");
    try {
      const result: CoursePlan = await api("/v1/study-courses", "POST", attempt.current.payload, attempt.current.key);
      attempt.current = null;
      setCourse(result); setPreview(null); setExpanded(false); setText(""); setTitle(""); setGoal("");
      onCreated(result.course_id);
      await refresh();
    } catch (e) {
      // Validation errors are rejected before creation and can safely be edited.
      if ([400, 422].includes((e as { status?: number }).status || 0)) attempt.current = null;
      setError(e instanceof Error ? e.message : "Course creation failed. Retry the same request.");
    }
    finally { setBusy(false); }
  }
  async function open(finishCurrent = false) {
    if (!course?.ready_to_start || busy) return;
    setBusy(true); setError(""); setConfirmFinish(false);
    try { if (await teaching.openTextCourse(course.course_id, { finishCurrent })) onOpened(); }
    finally { setBusy(false); }
  }
  const otherLesson = Boolean(course && teaching.session?.status === "active" && teaching.session.course_id !== course.course_id);
  function moveChapter(index: number, direction: number) {
    if (!preview || busy || attempt.current) return;
    const target = index + direction;
    if (target < 0 || target >= preview.chapters.length) return;
    const chapters = [...preview.chapters];
    [chapters[index], chapters[target]] = [chapters[target], chapters[index]];
    setPreview({ ...preview, chapters });
  }
  return <section className="text-course-panel" aria-label="Course from pasted text">
    <div className="text-course-heading"><div><p className="eyebrow">PERSONAL STUDY</p><h2>Make a course from text</h2><p>Paste a syllabus or notes, review the chapters, and study them in order.</p></div>
      <button type="button" className="secondary-button" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>{expanded ? "Close" : "Paste material"}</button></div>
    {error && <p role="alert" className="text-course-error">{error}</p>}
    {expanded && !preview && <form onSubmit={(e) => void prepare(e)} className="text-course-form">
      <label>Course title<input value={title} onChange={e => setTitle(e.target.value)} maxLength={160} required /></label>
      <label>Learning goal <span>(optional)</span><input value={goal} onChange={e => setGoal(e.target.value)} maxLength={1000} /></label>
      <label>Learning material<textarea value={text} onChange={e => setText(e.target.value)} maxLength={200000} rows={9} required placeholder="Paste the course outline or notes you want to study." /></label>
      <p>Up to 200,000 characters and 64 chapters. Material is not independently fact-checked.</p>
      <button className="primary-button" disabled={busy}>{busy ? "Preparing…" : "Review chapters"}</button>
    </form>}
    {expanded && preview && <div className="text-course-review">
      <h3>Review your course</h3><p>Chapters follow the structure of your text. Review the goal, order, and material before creating the course.</p>
      {preview.goal_needs_review && <p role="status">A goal was suggested from the title; please review it.</p>}
      <label>Learning goal<input value={goal} maxLength={1000} disabled={busy || locked} onChange={e => setGoal(e.target.value)} /></label>
      <ol>{preview.chapters.map((chapter, index) => <li key={index}>
        <label>Chapter {index + 1}<input aria-label={`Chapter ${index + 1} title`} value={chapter.title} maxLength={160} disabled={busy || locked} onChange={e => setPreview({ ...preview, chapters: preview.chapters.map((c, i) => i === index ? { ...c, title: e.target.value } : c) })} /></label>
        <details><summary>Review material</summary><textarea aria-label={`Chapter ${index + 1} material`} rows={5} value={chapter.text} disabled={busy || locked} onChange={e => setPreview({ ...preview, chapters: preview.chapters.map((c, i) => i === index ? { ...c, text: e.target.value } : c) })} /></details>
        <button type="button" className="quiet-button" disabled={busy || locked || index === 0} onClick={() => moveChapter(index, -1)} aria-label={`Move ${chapter.title} earlier`}>Move up</button>
        <button type="button" className="quiet-button" disabled={busy || locked || index === preview.chapters.length - 1} onClick={() => moveChapter(index, 1)} aria-label={`Move ${chapter.title} later`}>Move down</button>
        <button type="button" className="quiet-button" disabled={busy || locked || preview.chapters.length === 1} onClick={() => setPreview({ ...preview, chapters: preview.chapters.filter((_, i) => i !== index) })}>Remove chapter</button>
      </li>)}</ol>
      {locked && <p role="status">A request may have reached the server. Retry the same request to avoid creating a duplicate.</p>}
      <div className="text-course-actions"><button type="button" className="primary-button" disabled={busy || !goal.trim() || preview.chapters.some(c => !c.title.trim() || !c.text.trim())} onClick={() => void create()}>{busy ? "Creating…" : locked ? "Retry creation" : "Create course"}</button>
        <button type="button" className="quiet-button" disabled={busy || locked} onClick={() => setPreview(null)}>Back to material</button></div>
    </div>}
    {course && <div className="text-course-status" role="status"><div><h3>Course chapters</h3><p>{course.ready_to_start ? "Ready to study" : `Material status: ${course.status.replaceAll("_", " ")}`}</p><ol>{course.plan.steps.map(step => <li key={step.step_id}>{step.title}</li>)}</ol></div>
      {otherLesson ? <div role="status" className="text-course-actions" style={{ flexWrap: "wrap" }}><p>You have a lesson in progress. Finish it to start this course, or go back to it.</p>
        <button type="button" className="secondary-button" disabled={busy || teaching.busy} onClick={onOpened}>Go to current lesson</button>
        {confirmFinish
          ? <><button type="button" className="primary-button" disabled={!course.ready_to_start || busy || teaching.busy} onClick={() => void open(true)}>Confirm finish and start</button>
            <button type="button" className="quiet-button" disabled={busy} onClick={() => setConfirmFinish(false)}>Cancel</button></>
          : <button type="button" className="primary-button" disabled={!course.ready_to_start || busy || teaching.busy} onClick={() => setConfirmFinish(true)}>Finish it and start this course</button>}
      </div>
        : <button type="button" className="primary-button" disabled={!course.ready_to_start || busy || teaching.busy} onClick={() => void open()}>Start or resume course</button>}
      {!course.ready_to_start && <p>When processing has finished, this course will be ready. Check Materials if processing failed or the source changed.</p>}
    </div>}
  </section>;
}
