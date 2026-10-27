import { api } from "../api";

export type RemoteTool = {
  name: string;
  description?: string;
  inputSchema: Record<string, unknown>;
  ovael: { permitted: boolean; effect: "read" | "create" | null; description: string };
};
export type ToolPlan = {
  invocation_id: string;
  endpoint: string;
  tool: string;
  arguments: Record<string, unknown>;
  effect: "read" | "create";
  description: string;
  expires_at: number;
};
export type ConfiguredServices = {
  services: Array<{ url: string; tools: Array<{ name: string; effect: "read" | "create"; description: string }> }>;
  prompt_available: boolean;
};
export type AutomaticPreparation = (ToolPlan & { kind: "action" }) | { kind: "clarification"; question: string };
const base = "/v1/connections/servers";
export const mcpApi = {
  configured: (signal: AbortSignal): Promise<ConfiguredServices> => api(`${base}/configured`, "GET", undefined, undefined, signal),
  automatic: (prompt: string, credentials: Record<string, string>, signal: AbortSignal): Promise<AutomaticPreparation> =>
    api(`${base}/automatic`, "POST", { prompt, credentials }, undefined, signal),
  discover: (url: string, token: string, signal: AbortSignal): Promise<{ tools: RemoteTool[]; prompt_available: boolean }> =>
    api(`${base}/discover`, "POST", { url, token }, undefined, signal),
  prepare: (body: { url: string; token: string; tool?: string; arguments?: Record<string, unknown>; prompt?: string }, signal: AbortSignal): Promise<ToolPlan> =>
    api(`${base}/prepare`, "POST", body, undefined, signal),
  execute: (plan: ToolPlan, token: string, signal: AbortSignal): Promise<{ text: string; structured_content: unknown; is_error: boolean }> =>
    api(`${base}/actions/${plan.invocation_id}/execute`, "POST", { token, arguments: plan.arguments, approved: true }, undefined, signal),
  status: (id: string): Promise<{ status: string }> => api(`${base}/actions/${id}`),
  cancel: (id: string) => api(`${base}/actions/${id}`, "DELETE"),
};
