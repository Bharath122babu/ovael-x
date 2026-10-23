import { useEffect, useState } from "react";
import { ArrowRight, LoaderCircle, ScanText, X } from "lucide-react";
import type { DocumentRecord, LearningLaunch } from "../../../../types";
import { bytes, launchFor } from "./materialsHelpers";

interface MaterialInspectorModalProps {
  inspectDoc: DocumentRecord | null;
  inspectPageText: string;
  inspectLoading: boolean;
  onClose: () => void;
  onLearn: (launch: LearningLaunch) => void;
  pageNumber?: number;
  canCorrect?: boolean;
  onPageChange?: (page: number) => void;
  onSavePage?: (text: string) => Promise<void>;
}

export function MaterialInspectorModal({
  inspectDoc,
  inspectPageText,
  inspectLoading,
  onClose,
  onLearn,
  pageNumber = 1, canCorrect = false, onPageChange, onSavePage,
}: MaterialInspectorModalProps) {
  const [correction, setCorrection] = useState<string | null>(null);
  useEffect(() => { setCorrection(null); }, [inspectDoc?.document_id, pageNumber, inspectPageText]);
  useEffect(() => {
    if (!inspectDoc) return;
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [inspectDoc, onClose]);

  if (!inspectDoc) return null;

  return (
    <div
      className="document-modal-backdrop"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="document-preview-modal">
        <div className="modal-header">
          <div className="modal-title-group">
            <span className="eyebrow cobalt">Material Inspection</span>
            <h3>{inspectDoc.filename}</h3>
            <span className="modal-meta">
              {bytes(inspectDoc.size_bytes)} · {inspectDoc.content_type} · {inspectDoc.status}
            </span>
          </div>
          <button
            type="button"
            className="close-inspector-btn close-modal-btn"
            onClick={onClose}
            aria-label="Close document inspection"
          >
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          {/* Properties Grid */}
          <div className="modal-props-grid">
            <div className="prop-box">
              <span className="prop-label">Domain Subject</span>
              <strong>{inspectDoc.subject_name || "Unassigned"}</strong>
            </div>
            <div className="prop-box">
              <span className="prop-label">Focus Concept</span>
              <strong>{inspectDoc.focus_concept_name || "General Notes"}</strong>
            </div>
            <div className="prop-box">
              <span className="prop-label">Pages Indexed</span>
              <strong>
                {inspectDoc.page_count
                  ? `${inspectDoc.usable_pages ?? inspectDoc.available_pages ?? 0} of ${inspectDoc.page_count} pages usable`
                  : "Single document"}
              </strong>
            </div>
            <div className="prop-box">
              <span className="prop-label">Creation Timestamp</span>
              <strong>{new Date(inspectDoc.created_at).toLocaleDateString()}</strong>
            </div>
          </div>

          {(Boolean(inspectDoc.review_pages) || Boolean(inspectDoc.pending_pages)) && (
            <p role="status">{inspectDoc.pending_pages || 0} pages pending processing; {inspectDoc.review_pages || 0} need review. Teaching uses readable passages only.</p>
          )}
          {Boolean(inspectDoc.outline?.length) && <ul aria-label="Detected headings">{inspectDoc.outline!.map((item, i) => <li key={`${item.page}:${i}`}>Page {item.page}: {item.heading}</li>)}</ul>}

          {/* Text Extract Preview */}
          <div className="modal-preview-box">
            <div className="preview-box-header">
              <ScanText size={16} />
              <strong>Page {pageNumber} extracted content</strong>
              {onPageChange && <label>Page <input aria-label="Inspect page" type="number" min={1} max={inspectDoc.page_count || 1} value={pageNumber} disabled={inspectLoading} onChange={(e) => {
                const page = Number(e.target.value); if (Number.isInteger(page) && page >= 1 && page <= (inspectDoc.page_count || 1)) onPageChange(page);
              }} /></label>}
            </div>

            <div className="preview-text-content">
              {inspectLoading ? (
                <div className="preview-loading">
                  <LoaderCircle size={20} className="spin-icon" />
                  <span>Reading indexed page data…</span>
                </div>
              ) : (
                correction === null ? <pre className="extracted-text-view">{inspectPageText || "No readable text on this page."}</pre>
                  : <textarea aria-label="Correct extracted page text" value={correction} onChange={(e) => setCorrection(e.target.value)} rows={12} maxLength={200000} />
              )}
            </div>
          </div>
        </div>

        <div className="modal-footer">
          {canCorrect && onSavePage && (correction === null
            ? <button className="btn btn-secondary" disabled={inspectLoading} onClick={() => setCorrection(inspectPageText)}>Correct page text</button>
            : <button className="btn btn-accent" disabled={inspectLoading || !correction.trim()} onClick={() => void onSavePage(correction)}>Save correction</button>)}
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onClose}
          >
            <span>Close</span>
          </button>

          {["ready", "ready_partial"].includes(inspectDoc.status) &&
            inspectDoc.subject_id && (
              <button
                type="button"
                className="btn btn-accent"
                onClick={() => {
                  const doc = inspectDoc;
                  onClose();
                  onLearn({ ...launchFor(doc), firstPage: pageNumber, lastPage: pageNumber });
                }}
              >
                <span>Learn from this page</span>
                <ArrowRight size={14} />
              </button>
            )}
        </div>
      </div>
    </div>
  );
}
