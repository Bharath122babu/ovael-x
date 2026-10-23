import { useMemo, useState } from "react";
import {
  Copy,
  Check,
  Trash2,
  ShieldCheck,
} from "lucide-react";
import { api } from "../../../api";
import { ExternalMcpPanel } from "./ExternalMcpPanel";
import { ovaelApi } from "../../../api/client";
import { useOvael } from "../../../context/OvaelContext";
import type { MCPConnection } from "../../../types";

function publicMcpUrl(serverUrl?: string): string {
  if (typeof window !== "undefined" && ovaelApi.baseUrl.startsWith("/")) {
    return `${window.location.origin}/mcp/`;
  }
  return serverUrl || "http://127.0.0.1:8000/mcp/";
}

export function ConnectionsScreen() {
  const { connections, map, memory, refresh, setError } = useOvael();
  const [clientName, setClientName] = useState("");
  const [issued, setIssued] = useState<MCPConnection | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");

  const active = useMemo(
    () => connections.filter((connection) => !connection.revoked),
    [connections]
  );

  const endpoint = publicMcpUrl(issued?.mcp_url);
  const clientConfig = issued?.access_token
    ? JSON.stringify(
        {
          mcpServers: {
            ovael: {
              type: "http",
              url: endpoint,
              headers: { Authorization: `Bearer ${issued.access_token}` },
            },
          },
        },
        null,
        2
      )
    : "";

  const copy = async (value: string, label: string) => {
    await navigator.clipboard.writeText(value);
    setCopied(label);
    window.setTimeout(() => setCopied(""), 1800);
  };

  const create = async () => {
    if (!clientName.trim()) return;
    setBusy(true);
    setError("");
    try {
      if (memory?.personalization_enabled) {
        const capsule = {
          concept_states: map.nodes
            .slice(0, 100)
            .map((node) => ({ concept_id: node.id, status: node.status })),
        };
        await api("/v1/mcp/context-relay", "POST", { capsule });
      }
      const res = await ovaelApi.createMcpConnection(clientName.trim());
      setIssued(res);
      setClientName("");
      await refresh();
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Connection could not be created."
      );
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (connection: MCPConnection) => {
    if (
      !window.confirm(
        `Revoke access for ${connection.client_name}? That client will immediately lose access.`
      )
    )
      return;
    setBusy(true);
    try {
      await ovaelApi.revokeMcpConnection(connection.connection_id);
      if (issued?.connection_id === connection.connection_id) setIssued(null);
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="integrations-panel-workspace">
      <ExternalMcpPanel onImport={refresh} />

      {/* Section 2: Host OVAEL-X as an MCP Server */}
      <section className="mcp-card-box" aria-label="Host OVAEL-X MCP Server">
        <div className="mcp-card-header">
          <ShieldCheck size={20} className="header-icon" />
          <div>
            <h3>Grant External App Access (MCP Host)</h3>
            <p>Connect Claude Desktop, Cursor, or another MCP client to query your OVAEL-X learning topics.</p>
          </div>
        </div>

        <div className="mcp-token-creator">
          <label className="mcp-field-label">
            Client / Application Name
            <input
              value={clientName}
              disabled={busy}
              onChange={(e) => setClientName(e.target.value)}
              placeholder="e.g. Claude Desktop, Cursor AI"
              className="mcp-input"
            />
          </label>
          <button
            type="button"
            className="secondary-button"
            disabled={busy || !clientName.trim()}
            onClick={() => void create()}
          >
            {busy ? "Generating…" : "Generate Access Token"}
          </button>
        </div>

        {issued?.access_token && (
          <div className="mcp-issued-token-card">
            <div className="issued-header">
              <span className="eyebrow coral">Configuration Generated</span>
              <h4>Add to your MCP Client Configuration</h4>
              <p>Use this endpoint and token with a compatible HTTP MCP client. Client authentication support varies; follow that client’s setup guide.</p>
            </div>

            <pre className="mcp-config-snippet">{clientConfig}</pre>

            <button
              type="button"
              className="primary-button copy-config-btn"
              onClick={() =>
                void copy(clientConfig, "config").catch(() =>
                  setError("Could not copy. Select and copy manually.")
                )
              }
            >
              {copied === "config" ? <Check size={14} /> : <Copy size={14} />}
              <span>{copied === "config" ? "Copied to Clipboard" : "Copy Configuration"}</span>
            </button>
          </div>
        )}

        {/* Active Connected Clients List */}
        <div className="mcp-active-clients">
          <h4 className="active-clients-title">Active Access Grants ({active.length})</h4>
          <ul className="connected-clients-list">
            {active.map((connection) => (
              <li key={connection.connection_id} className="client-item-row">
                <div className="client-info">
                  <strong>{connection.client_name}</strong>
                  <small>Expires {new Date(connection.expires_at).toLocaleDateString()}</small>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  className="quiet-button revoke-client-btn"
                  onClick={() =>
                    void revoke(connection).catch((e) => setError(e.message))
                  }
                >
                  <Trash2 size={13} />
                  <span>Revoke Access</span>
                </button>
              </li>
            ))}

            {active.length === 0 && (
              <li className="empty-clients-notice">
                <span>No active client tokens issued yet.</span>
              </li>
            )}
          </ul>
        </div>
      </section>
    </div>
  );
}
