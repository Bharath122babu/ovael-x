interface AccessibilityTabProps {
  reduceMotion: boolean;
  onToggleReduceMotion: (enabled: boolean) => void;
}

export function AccessibilityTab({
  reduceMotion,
  onToggleReduceMotion,
}: AccessibilityTabProps) {
  return (
    <div className="settings-section-panel">
      <div className="section-title-box">
        <span className="eyebrow blue">User Experience</span>
        <h2>Display & Accessibility</h2>
        <p>Tailor motion animations, visual contrast, and keyboard navigation.</p>
      </div>

      <div className="settings-toggle-list">
        <div className="toggle-row-card">
          <div>
            <strong>Reduce Motion</strong>
            <p>Minimize non-essential UI transitions, card entrances, and background graph animations.</p>
          </div>
          <label className="switch">
            <input
              type="checkbox"
              aria-label="Reduce motion"
              checked={reduceMotion}
              onChange={(e) => onToggleReduceMotion(e.target.checked)}
            />
            <span className="slider" />
          </label>
        </div>

        <div className="toggle-row-card">
          <div>
            <strong>Keyboard navigation</strong>
            <p>Use Tab and Enter to navigate controls. Some views also support arrow-key navigation.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
