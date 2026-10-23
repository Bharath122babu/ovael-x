import { useCallback, useEffect, useRef, useState } from "react";
import { BookOpen, Download, FilePlus, RefreshCw, Save, Trash2, Upload } from "lucide-react";
import { useOvael } from "../../../context/OvaelContext";
import { memoryApi, type MemoryCapabilities, type MemoryDocument, type WorkStatus } from "../../../api/memory";
import { MarkdownBody } from "../../content/MarkdownBody";

export function MemoryScreen() {
  const { subjects, courses, memory } = useOvael();
  const [capabilities, setCapabilities] = useState<MemoryCapabilities | null>(null);
  const [subject, setSubject] = useState("");
  const [course, setCourse] = useState("");
  const [query, setQuery] = useState("");
  const [documents, setDocuments] = useState<MemoryDocument[]>([]);
  const [selected, setSelected] = useState<MemoryDocument | null>(null);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [draft, setDraft] = useState("");
  const [objective, setObjective] = useState("");
  const [job, setJob] = useState<WorkStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const generation = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const selectedSubject = subject || subjects[0]?.subject_id || "";

  useEffect(() => {
    let active = true;
    memoryApi.capabilities().then(value => { if (active) setCapabilities(value); })
      .catch(() => { if (active) setError("Saved memory is unavailable. Please retry."); });
    return () => { active = false; };
  }, [memory?.personalization_enabled, memory?.memory_mode]);

  const load = useCallback(async () => {
    if (!selectedSubject || !capabilities?.persistent_memory) return;
    const version = generation.current;
    const value = await memoryApi.list(selectedSubject, course, query);
    if (version === generation.current) setDocuments(value);
  }, [selectedSubject, course, query, capabilities?.persistent_memory]);

  useEffect(() => {
    generation.current++;
    setDocuments([]); setSelected(null); setEditing(false); setError(""); setJob(null);
    const timer = window.setTimeout(() => { void load().catch(() => setError("Could not load memory. Retry to reconnect.")); }, 200);
    return () => { window.clearTimeout(timer); };
  }, [load]);

  const jobId = job?.job_id;
  useEffect(() => {
    if (!jobId) return;
    let active = true;
    let timer = 0;
    let checks = 0;
    const poll = async () => {
      try {
        const value = await memoryApi.work(jobId);
        if (!active) return;
        setJob(value);
        if (value.status === "queued" || value.status === "running") {
          if (++checks < 90) timer = window.setTimeout(() => void poll(), 2000);
          else setNotice("This task is taking longer than expected. You can cancel it and retry.");
        } else if (value.status === "succeeded") {
          setNotice(value.result.markdown ? "Study aid ready. It does not change your recorded progress." : "Memory summary updated.");
          void load().catch(() => setError("The task finished, but memory could not refresh."));
        } else setNotice(value.status === "cancelled" ? "Task cancelled." : "The task could not complete. Your saved progress is unchanged.");
      } catch {
        if (active) setError("Could not check this task. Refresh your session and retry.");
      }
    };
    void poll();
    return () => { active = false; window.clearTimeout(timer); };
  }, [jobId, load]);

  async function perform(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "The request failed. Please retry."); }
    finally { setBusy(false); }
  }

  function newNote(markdown = "") {
    setSelected(null); setTitle(""); setDraft(markdown); setEditing(true); setError("");
  }

  const pending = job?.status === "queued" || job?.status === "running";
  const locked = busy || editing || pending;

  return <section className="memory-screen" aria-labelledby="memory-title">
    <header className="memory-heading">
      <div><span className="progress-eyebrow">YOUR LEARNING RECORD</span><h2 id="memory-title">Memory & notes</h2>
        <p>Readable summaries, practice priorities, and your own Markdown notes. Verified progress stays tied to evaluated attempts.</p></div>
      <BookOpen size={28} aria-hidden="true" />
    </header>
    {error && <div className="memory-message is-error" role="alert">{error}</div>}
    {notice && <div className="memory-message" role="status">{notice}</div>}
    {!capabilities ? <p role="status">Checking saved memory…</p> : !capabilities.persistent_memory ?
      <div className="memory-empty"><h3>Saved memory is off</h3>
        <p>{capabilities.memory_mode === "server" ? "Enable personalization in Settings to keep private summaries and notes." : "This workspace uses temporary memory. Saved notes require your administrator to enable persistent memory, followed by your personalization consent."}</p>
        <p>You can continue learning without saving personal memory.</p></div> : <>
      <div className="memory-toolbar">
        <label>Subject<select aria-label="Subject" value={selectedSubject} disabled={locked} onChange={event => { setSubject(event.target.value); setCourse(""); }}>
          {subjects.map(item => <option key={item.subject_id} value={item.subject_id}>{item.name}</option>)}
        </select></label>
        <label>Course<select aria-label="Course" value={course} disabled={locked} onChange={event => setCourse(event.target.value)}>
          <option value="">My subject overview</option>
          {courses.filter(item => item.subject_id === selectedSubject).map(item => <option key={item.course_id} value={item.course_id}>{item.name}</option>)}
        </select></label>
        <label>Search memory<input aria-label="Search memory" value={query} maxLength={300} disabled={locked} onChange={event => setQuery(event.target.value)} placeholder="Search notes and summaries" /></label>
      </div>
      <div className="memory-actions">
        <button type="button" disabled={locked || !selectedSubject} onClick={() => newNote()}><FilePlus size={16} />New note</button>
        <button type="button" disabled={locked || !selectedSubject} onClick={() => input.current?.click()}><Upload size={16} />Import .md</button>
        <input ref={input} type="file" accept=".md,text/markdown,text/plain" hidden onChange={event => {
          const file = event.target.files?.[0]; event.target.value = "";
          if (!file) return;
          void perform(async () => {
            if (file.size > 48000) throw new Error("Choose a Markdown file smaller than 48 KB.");
            const text = await file.text(); newNote(text); setTitle(file.name.replace(/\.md$/i, "").slice(0, 120));
          });
        }} />
        <button type="button" disabled={locked || !selectedSubject} onClick={() => void perform(async () => {
          const value = await memoryApi.refresh(selectedSubject, course);
          setJob({ job_id: value.job_id, status: "queued", result: {} });
        })}><RefreshCw size={16} />Update summary</button>
        <button type="button" disabled={busy || editing} onClick={() => void perform(load)}>Reload</button>
      </div>
      {pending && <div className="memory-message" role="status">{job?.status === "queued" ? "Waiting for the background worker…" : "Preparing your learning material…"}
        <button type="button" disabled={busy} onClick={() => void perform(async () => {
          await memoryApi.cancel(job!.job_id); setJob({ ...job!, status: "cancelled" }); setNotice("Cancellation requested.");
        })}>Cancel task</button></div>}
      <div className="memory-layout">
        <nav className="memory-list" aria-label="Memory documents">
          {documents.length === 0 && <p>No saved documents in this scope. Create a note or update your summary.</p>}
          {documents.map(item => <button type="button" key={item.document_id} disabled={busy || editing}
            aria-pressed={selected?.document_id === item.document_id} onClick={() => void perform(async () => {
              setSelected(await memoryApi.read(item.document_id));
            })}><strong>{item.title}</strong><span>{item.kind === "note" ? "Your note" : "Derived summary"} · Revision {item.revision}</span></button>)}
        </nav>
        <article className="memory-reader" aria-label="Selected memory document">
          {editing ? <form onSubmit={event => { event.preventDefault(); void perform(async () => {
            if (new TextEncoder().encode(draft).length > 48000) throw new Error("Keep notes under 48 KB.");
            const value = selected ? await memoryApi.edit(selected.document_id, selected.revision, draft) : await memoryApi.create(selectedSubject, course, title, draft);
            setSelected(value); setEditing(false); setNotice("Note saved."); await load();
          }); }}>
            {!selected && <label>Note title<input aria-label="Note title" required value={title} maxLength={120} onChange={event => setTitle(event.target.value)} /></label>}
            <label>Markdown<textarea aria-label="Markdown" required value={draft} maxLength={48000} onChange={event => setDraft(event.target.value)} rows={16} /></label>
            <div className="memory-actions"><button type="submit" disabled={busy}><Save size={16} />Save note</button>
              <button type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel edit</button></div>
          </form> : selected ? <>
            <div className="memory-actions"><h3>{selected.title}</h3>
              <button type="button" disabled={busy} onClick={() => void perform(async () => {
                const blob = await memoryApi.download(selected.document_id); const url = URL.createObjectURL(blob);
                const link = document.createElement("a"); link.href = url; link.download = "memory.md"; link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 1000);
              })}><Download size={16} />Export .md</button>
              {selected.kind === "note" && <><button type="button" disabled={busy} onClick={() => { setDraft(selected.markdown || ""); setEditing(true); }}>Edit</button>
                <button type="button" disabled={busy} onClick={() => void perform(async () => {
                  await memoryApi.remove(selected.document_id, selected.revision); setSelected(null); setNotice("Note deleted. Private file erasure is queued."); await load();
                })}><Trash2 size={16} />Delete note</button></>}
            </div>
            {selected.stale && <p className="memory-message">Newer evidence exists. Update the summary before relying on this version.</p>}
            <MarkdownBody markdown={selected.markdown || ""} />
          </> : <div className="memory-empty"><BookOpen size={26} aria-hidden="true" /><h3>Your memory, in plain text</h3><p>Select a document to read it, or create a private note.</p></div>}
        </article>
      </div>
      {capabilities.agents_enabled && <section className="memory-study-aid" aria-labelledby="study-aid-title">
        <h3 id="study-aid-title">Source-grounded study aid</h3><p>A teaching specialist drafts an explanation, then a separate reviewer checks it. The result is a proposal and never changes your grades.</p>
        <form onSubmit={event => { event.preventDefault(); void perform(async () => {
          const value = await memoryApi.studyAid(selectedSubject, course, objective, crypto.randomUUID());
          setJob({ job_id: value.job_id, status: "queued", result: {} });
        }); }}><label>What would you like explained?<input required value={objective} maxLength={1000} onChange={event => setObjective(event.target.value)} /></label>
          <button type="submit" disabled={locked || !capabilities.models_configured || !selectedSubject}>Prepare study aid</button></form>
        {!capabilities.models_configured && <p>No teaching provider is configured for this workspace.</p>}
        {job?.result.markdown && <div className="memory-reader"><p>{job.result.note || "No learning evidence was changed."}</p><MarkdownBody markdown={job.result.markdown} />
          {job.result.status === "reviewed_proposal" && <button type="button" disabled={locked} onClick={() => newNote(job.result.markdown)}>Use as a new note</button>}</div>}
      </section>}
    </>}
  </section>;
}
