import { useOvael } from "../../../context/OvaelContext";
import { useTeaching } from "../../../context/TeachingContext";
import type { LearnerScreen } from "../../../types";

export function HomeScreen({ onNavigate }: { onNavigate: (screen: LearnerScreen) => void }) {
  const { courses, documents, loading } = useOvael();
  const teaching = useTeaching();
  const session = teaching.session;
  const canContinue = Boolean(session && session.lesson?.phase !== "complete");
  const currentCourse = courses.find(course => course.course_id === session?.course_id);
  const currentStep = session?.lesson?.steps.find(step => step.step_id === session.lesson?.current_step);
  return <div className="page home-page">
    <header className="page-heading"><p className="eyebrow">YOUR LEARNING STUDIO</p><h1>Home</h1><p className="page-lead">Pick up where you left off, or choose something new to study.</p></header>
    <section className="home-continue" aria-labelledby="home-next-title">
      <p className="eyebrow">YOUR NEXT STEP</p>
      <h2 id="home-next-title">{canContinue ? "Continue your lesson" : "Choose a course"}</h2>
      <p>{canContinue ? [currentCourse?.name, currentStep?.title || session?.goal].filter(Boolean).join(" · ") || "Your current lesson is ready." : "Start with a course or create one from your own material."}</p>
      <button type="button" className="primary-button" onClick={() => onNavigate(canContinue ? "learn" : "courses")}>{canContinue ? "Continue lesson" : "Explore courses"}</button>
    </section>
    <div className="home-sections">
      <section aria-labelledby="home-courses-title"><div className="home-section-header"><h2 id="home-courses-title">Your courses</h2><button type="button" className="quiet-button" onClick={() => onNavigate("courses")}>View courses</button></div>
        {loading && !courses.length ? <p role="status">Loading courses…</p> : courses.length ? <ul className="home-list">{courses.slice(0, 4).map(course => <li key={course.course_id}><strong>{course.name}</strong><span>{course.course_kind === "class" ? "Class" : "Personal course"}</span></li>)}</ul> : <p>No courses yet. Create one when you are ready.</p>}
      </section>
      <section aria-labelledby="home-materials-title"><div className="home-section-header"><h2 id="home-materials-title">Study materials</h2><button type="button" className="quiet-button" onClick={() => onNavigate("materials")}>Open library</button></div>
        {loading && !documents.length ? <p role="status">Loading materials…</p> : documents.length ? <ul className="home-list">{documents.slice(0, 4).map(document => <li key={document.document_id}><strong>{document.filename}</strong><span>{document.status.replaceAll("_", " ")}</span></li>)}</ul> : <p>No materials yet. Add notes or a textbook in your library.</p>}
      </section>
    </div>
  </div>;
}
