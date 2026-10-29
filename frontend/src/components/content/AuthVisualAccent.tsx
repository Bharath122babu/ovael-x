import { useState } from 'react';
import { ArrowRight, BookOpen, Check, FileText, Layers3 } from 'lucide-react';

export type AuthFeatureKey = 'sources' | 'gaps' | 'memory';
export interface AuthVisualAccentProps {
  mode?: 'signin' | 'register';
  online?: boolean;
  loading?: boolean;
  hasError?: boolean;
  className?: string;
  isLogin?: boolean;
  activeFeature?: AuthFeatureKey | null;
}

const previews = {
  sources: { label: 'Your notes', icon: FileText, eyebrow: '01 / START WITH A SOURCE',
    title: 'A small rule. A useful idea.',
    description: 'A primary key identifies one row. Its value must be unique and cannot be null.',
    takeaway: 'Start with the material you want to understand.' },
  gaps: { label: 'An example', icon: Layers3, eyebrow: '02 / SEE IT IN CONTEXT',
    title: 'Give every student an identity.',
    description: 'Two students can share a name. Their Student IDs must be different so each record stays distinct.',
    takeaway: 'Connect the definition to a concrete example.' },
  memory: { label: 'Your next step', icon: BookOpen, eyebrow: '03 / TRY THE IDEA YOURSELF',
    title: 'What if two IDs were the same?',
    description: 'Explain why that would cause a problem. Then compare your reasoning with the original rule.',
    takeaway: 'Practise the idea before moving on.' },
} as const;

export function AuthVisualAccent({ mode, online = true, loading = false, className = '', isLogin,
  activeFeature }: AuthVisualAccentProps) {
  const [selected, setSelected] = useState<AuthFeatureKey>('sources');
  const current = activeFeature ?? selected;
  const preview = previews[current];
  const registering = mode === 'register' || (mode === undefined && isLogin === false);
  return <aside className={`ovael-auth-canvas ${className}`.trim()}
    aria-label="A preview of learning with OVAEL-X" data-testid="auth-visual-canvas">
    <div className="ovael-auth-canvas__top">
      <span className="ovael-auth-canvas__brand-index">OVAEL-X / LEARNING STUDIO</span>
      <span className="ovael-auth-canvas__status" role="status">
        <span aria-hidden="true" className={`ovael-auth-canvas__status-dot ${online ? 'ovael-auth-canvas__status-dot--online' : 'ovael-auth-canvas__status-dot--offline'}`} />
        {loading ? 'Connecting' : online ? 'Connected' : 'Offline'}
      </span>
    </div>

    <div className="ovael-auth-canvas__editorial">
      <p className="study-preview-kicker">FROM YOUR NOTES TO YOUR NEXT STEP.</p>
      <h2 className="ovael-auth-canvas__quote">{registering ? 'Your curiosity.\nA place to grow.' : 'Turn a little curiosity\ninto a clearer idea.'}</h2>
      <p className="ovael-auth-canvas__subquote">Bring your notes. Explore an explanation. Work through it, one idea at a time.</p>
    </div>

    <div className="study-preview-choices" role="group" aria-label="Explore the lesson preview">
      {(Object.keys(previews) as AuthFeatureKey[]).map(key => {
        const Icon = previews[key].icon;
        return <button key={key} type="button" aria-pressed={current === key}
          aria-controls="study-preview-content" onClick={() => setSelected(key)}>
          <Icon size={15} aria-hidden="true" />{previews[key].label}
        </button>;
      })}
    </div>

    <div className="study-preview-paper" id="study-preview-content" aria-live="polite" aria-atomic="true">
      <div className="study-preview-paper__meta"><span>DBMS FOUNDATIONS</span><span>Example lesson</span></div>
      <p className="study-preview-paper__index">{preview.eyebrow}</p>
      <h3>{preview.title}</h3>
      <p className="study-preview-paper__description">{preview.description}</p>
      <div className="study-preview-table" role="img" aria-label="Example: Maya has Student ID 101 and Arun has Student ID 102. Each ID is unique.">
        <div><span>STUDENT ID <span className="study-preview-key">KEY</span></span><span>NAME</span></div>
        <div><strong>101</strong><span>Maya</span></div>
        <div><strong>102</strong><span>Arun</span></div>
      </div>
      <p className="study-preview-paper__note"><Check size={15} aria-hidden="true" />Different rows. Distinct identities.</p>
    </div>
    <div className="study-preview-caption"><span aria-hidden="true">↳</span><p>{preview.takeaway}</p><ArrowRight size={17} aria-hidden="true" /></div>
    <p className="study-preview-footnote">An illustrative preview. Your lessons start with your own material.</p>
  </aside>;
}

export default AuthVisualAccent;
