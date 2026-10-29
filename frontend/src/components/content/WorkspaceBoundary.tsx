import { Component, type ReactNode } from "react";

export function WorkspaceLoading() {
  return <p role="status" aria-live="polite">Loading your workspace…</p>;
}

// A stale deployment or interrupted chunk download must leave recovery visible.
export class WorkspaceBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return <section role="alert">
      <p>This screen could not load. Check your connection and reload to try again.</p>
      <button type="button" onClick={() => window.location.reload()}>Reload workspace</button>
    </section>;
    return this.props.children;
  }
}
