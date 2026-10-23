import { api, refreshCookie } from "../api";

export interface MemoryCapabilities {
  persistent_memory: boolean;
  memory_mode: string;
  graph_enabled: boolean;
  agents_enabled: boolean;
  models_configured: boolean;
}

export interface MemoryDocument {
  document_id: string;
  kind: "overview" | "gaps" | "session" | "note" | "handoff";
  title: string;
  revision: number;
  updated_at: string;
  preview?: string;
  markdown?: string;
  stale?: boolean;
}

export interface WorkStatus {
  job_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  error_code?: string;
  result: { status?: string; markdown?: string; note?: string };
}

const scopeQuery = (subject: string, course: string, query = "") =>
  new URLSearchParams({ subject_id: subject, ...(course ? { course_id: course } : {}), ...(query ? { q: query } : {}) });

function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  return api(path, method, body);
}

export const memoryApi = {
  capabilities: () => request<MemoryCapabilities>("/v1/capabilities"),
  list: (subject: string, course: string, query = "") =>
    request<MemoryDocument[]>(`/v1/memory/documents?${scopeQuery(subject, course, query)}`),
  read: (id: string) => request<MemoryDocument>(`/v1/memory/documents/${encodeURIComponent(id)}`),
  create: (subject: string, course: string, title: string, markdown: string) =>
    request<MemoryDocument>("/v1/memory/notes", "POST", { subject_id: subject, course_id: course || null, title, markdown }),
  edit: (id: string, revision: number, markdown: string) =>
    request<MemoryDocument>(`/v1/memory/notes/${encodeURIComponent(id)}`, "PUT", { expected_revision: revision, markdown }),
  remove: (id: string, revision: number) =>
    api(`/v1/memory/notes/${encodeURIComponent(id)}?expected_revision=${revision}`, "DELETE"),
  refresh: (subject: string, course: string) =>
    request<{ job_id: string }>("/v1/memory/refresh", "POST", { subject_id: subject, course_id: course || null }),
  studyAid: (subject: string, course: string, objective: string, idempotencyKey: string) =>
    request<{ job_id: string }>("/v1/agents/jobs", "POST", {
      subject_id: subject, course_id: course || null, objective, idempotency_key: idempotencyKey, role: "teaching",
    }),
  work: (id: string) => request<WorkStatus>(`/v1/work/${encodeURIComponent(id)}`),
  cancel: (id: string) => api(`/v1/work/${encodeURIComponent(id)}`, "DELETE"),
  async download(id: string) {
    const fetchFile = () => fetch(`/v1/memory/documents/${encodeURIComponent(id)}/export`, { credentials: "same-origin" });
    let response = await fetchFile();
    if (response.status === 401 && await refreshCookie()) response = await fetchFile();
    if (!response.ok) throw new Error("Could not export this memory document. Refresh and retry.");
    return response.blob();
  },
};
