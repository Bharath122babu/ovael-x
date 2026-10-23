import { useEffect, useRef, useState } from "react";
import { Server } from "lucide-react";
import { mcpApi, type ConfiguredServices, type RemoteTool, type ToolPlan } from "../../../api/mcp";
import { ovaelApi } from "../../../api/client";
import { RichText } from "../../content/RichText";

export function ExternalMcpPanel({ onImport }: { onImport: () => Promise<void> }) {
  const [url, setUrl] = useState("");
  const [token, setToken] = useState("");
  const [tools, setTools] = useState<RemoteTool[]>([]);
  const [tool, setTool] = useState("");
  const [args, setArgs] = useState("{}");
  const [prompt, setPrompt] = useState("");
  const [promptAvailable, setPromptAvailable] = useState(false);
  const [services, setServices] = useState<ConfiguredServices["services"]>([]);
  const [loadingServices, setLoadingServices] = useState(true);
  const [credentials, setCredentials] = useState<Record<string, string>>({});
  const [executeToken, setExecuteToken] = useState("");
  const [question, setQuestion] = useState("");
  const [plan, setPlan] = useState<ToolPlan | null>(null);
  const [receiptId, setReceiptId] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("No active connection.");
  const [result, setResult] = useState("");
  const [resultError, setResultError] = useState(false);
  const [saved, setSaved] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    const setup = new AbortController();
    void mcpApi.configured(setup.signal).then((data) => {
      if (setup.signal.aborted) return;
      setServices(data.services); setPromptAvailable(data.prompt_available);
    }).catch((e: unknown) => {
      if (!setup.signal.aborted) setError(e instanceof Error ? e.message : "Could not load education services.");
    }).finally(() => { if (!setup.signal.aborted) setLoadingServices(false); });
    return () => { mounted.current = false; setup.abort(); controller.current?.abort(); };
  }, []);

  async function perform(label: string, operation: (signal: AbortSignal) => Promise<void>) {
    if (controller.current) return;
    const active = new AbortController();
    controller.current = active;
    setBusy(label); setError(""); setNotice(label === "Saving material…" ? "Saving returned content. No MCP connection is open." : "Connection active for this request.");
    try {
      await operation(active.signal);
      if (mounted.current && !active.signal.aborted) setNotice("Request finished. Connection closed.");
    } catch (e) {
      if (mounted.current) {
        setError(e instanceof Error ? e.message : "MCP request failed.");
        setNotice("Connection closed. A remote operation may continue; check its status before starting another.");
      }
    } finally {
      if (controller.current === active) controller.current = null;
      if (mounted.current) setBusy("");
    }
  }
  const reset = () => { setPlan(null); setReceiptId(""); setExecuteToken(""); setQuestion(""); setResult(""); setSaved(false); };
  const discover = () => perform("Discovering tools…", async (signal) => {
    reset(); setTools([]); setTool("");
    const data = await mcpApi.discover(url, token, signal);
    if (signal.aborted) return;
    setTools(data.tools); setPromptAvailable(data.prompt_available);
    // Manual inspection is optional; never pick the first tool as a substitute
    // for understanding the learner's request.
  });
  const prepareAutomatic = () => perform("Choosing an education tool…", async (signal) => {
    reset();
    const supplied = Object.fromEntries(Object.entries(credentials).filter(([, value]) => value));
    const data = await mcpApi.automatic(prompt, supplied, signal);
    if (signal.aborted) return;
    if (data.kind === "clarification") { setQuestion(data.question); return; }
    setPlan(data); setReceiptId(data.invocation_id); setExecuteToken(credentials[data.endpoint] || "");
  });
  const prepareManual = () => perform("Preparing action…", async (signal) => {
    reset();
    const value: unknown = JSON.parse(args);
    if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Arguments must be a JSON object.");
    const data = await mcpApi.prepare({ url, token, tool, arguments: value as Record<string, unknown> }, signal);
    if (signal.aborted) return;
    setPlan(data); setReceiptId(data.invocation_id); setExecuteToken(token);
  });
  const execute = () => {
    if (!plan) return;
    const approvedPlan = plan;
    setPlan(null); // A lost response never re-enables this single-use action.
    void perform("Running approved tool…", async (signal) => {
      const data = await mcpApi.execute(approvedPlan, executeToken, signal);
      if (signal.aborted) return;
      setResult(data.text || JSON.stringify(data.structured_content, null, 2) || "Tool completed without text.");
      setResultError(data.is_error);
    });
  };
  const stop = () => {
    controller.current?.abort();
    if (receiptId) void mcpApi.cancel(receiptId).catch(() => undefined);
    setPlan(null);
    setNotice("Stopped locally. A remote job may continue; check the service before starting another.");
  };
  const clear = () => {
    if (plan) void mcpApi.cancel(plan.invocation_id).catch(() => undefined);
    reset(); setTools([]); setTool(""); setToken(""); setCredentials({}); setPrompt(""); setArgs("{}");
    setNotice("Credentials cleared. No active connection.");
  };

  return <section className="mcp-card-box" aria-label="External MCP Server">
    <div className="mcp-card-header"><Server size={20} /><div>
      <h3>Education tools through MCP</h3>
      <p>Describe what you want to learn or create. The harness chooses a permitted service and tool, then shows the action for your approval.</p>
    </div></div>
    <p role="status" aria-live="polite">{notice}</p>
    <form onSubmit={(e) => { e.preventDefault(); void prepareAutomatic(); }} className="mcp-server-form">
      <label className="mcp-field-label">Your education request
        <textarea aria-label="Your education request" className="mcp-textarea" rows={3} value={prompt} maxLength={1000} disabled={!!busy}
          placeholder="Create a beginner course outline with five practice MCQs about photosynthesis."
          onChange={(e) => { setPrompt(e.target.value); setPlan(null); setQuestion(""); }} />
      </label>
      <button type="submit" className="primary-button" disabled={!!busy || loadingServices || !prompt.trim() || !promptAvailable || services.length === 0}>
        Find the right tool
      </button>
      {loadingServices ? <p>Loading configured services…</p> : services.length === 0
        ? <p>No education providers are configured yet. Your operator can enable a course, quiz or video service.</p>
        : !promptAvailable && <p>Automatic selection needs an enabled text model. Advanced manual preparation is available below.</p>}
      {question && <p role="status">{question} Add this detail to your request and try again.</p>}
      {services.length > 0 && <details className="schema-details"><summary>Service access (optional)</summary>
        <p>Services are selected automatically. Enter a token only if a service requires it. Tokens stay on this screen and are sent only to their matching service.</p>
        {services.map((service) => <label key={service.url} className="mcp-field-label">{service.url}
          <input aria-label={`Access token for ${service.url}`} type="password" autoComplete="off" className="mcp-input" disabled={!!busy}
            value={credentials[service.url] || ""} onChange={(e) => { setCredentials((previous) => ({ ...previous, [service.url]: e.target.value })); setPlan(null); }} />
        </label>)}
      </details>}
    </form>
    <p>Only backend-permitted tools can run. Provider charges and limits apply. No learning history or notes are sent automatically.</p>
    <details className="schema-details"><summary>Advanced: inspect or run a specific tool</summary>
    <form className="mcp-server-form" onSubmit={(e) => { e.preventDefault(); void discover(); }}>
      <div className="mcp-inputs-row">
        <label className="mcp-field-label">Server HTTP endpoint
          <input type="url" value={url} required disabled={!!busy} className="mcp-input" placeholder="https://education-tools.example/mcp/"
            onChange={(e) => { setUrl(e.target.value); setTools([]); reset(); }} />
        </label>
        <label className="mcp-field-label">Bearer token (optional, kept only on this screen)
          <input type="password" autoComplete="off" value={token} disabled={!!busy} className="mcp-input"
            onChange={(e) => { setToken(e.target.value); setTools([]); reset(); }} />
        </label>
      </div>
      <div className="mcp-action-row"><button className="primary-button" disabled={!!busy || !url.trim()}>Discover tools</button>
      </div>
    </form>
    {tools.length > 0 && <div className="remote-tools-studio">
      <label className="mcp-field-label">Tool
        <select aria-label="Tool" className="mcp-select" value={tool} disabled={!!busy} onChange={(e) => { setTool(e.target.value); setArgs("{}"); setPlan(null); }}>
          <option value="">Select a tool</option>
          {tools.map((item) => <option key={item.name} value={item.name} disabled={!item.ovael.permitted}>
            {item.name}{item.ovael.permitted ? ` (${item.ovael.effect})` : " (not enabled)"}
          </option>)}
        </select>
      </label>
      {tool && <>
        <p>{tools.find((item) => item.name === tool)?.ovael.description}</p>
        <details className="schema-details"><summary>Input schema</summary><pre className="schema-view">{JSON.stringify(tools.find((item) => item.name === tool)?.inputSchema, null, 2)}</pre></details>
        <label className="mcp-field-label">Exact JSON arguments
          <textarea aria-label="Exact JSON arguments" className="mcp-textarea" rows={4} value={args} maxLength={16000} disabled={!!busy}
            onChange={(e) => { setArgs(e.target.value); setPlan(null); }} />
        </label>
        <button type="button" className="secondary-button" disabled={!!busy} onClick={() => void prepareManual()}>Prepare action</button>
      </>}
    </div>}
    </details>
    <div className="mcp-action-row">
      <button type="button" className="quiet-button" disabled={!!busy} onClick={clear}>Clear credentials</button>
      {busy && busy !== "Saving material…" && <button type="button" className="secondary-button" onClick={stop}>Stop call</button>}
    </div>
    {busy && <p role="status">{busy}</p>}
    {error && <aside className="chat-error-banner" role="alert">{error}</aside>}
      {plan && <div className="tool-result-box" aria-label="Review tool action">
        <h4>Review before sending</h4><p>{plan.description}</p>
        <p>Server: {plan.endpoint}<br />Tool: {plan.tool}<br />Effect: {plan.effect === "create" ? "Creates content; the provider may charge for this action." : "Reads remote data."}</p>
        <pre className="schema-view">{JSON.stringify(plan.arguments, null, 2)}</pre>
        <p>Only these arguments are sent to this tool. Approval expires in five minutes.</p>
        <button type="button" className="primary-button" disabled={!!busy} onClick={execute}>Approve and run once</button>
        <button type="button" className="quiet-button" onClick={stop}>Discard action</button>
      </div>}
      {receiptId && !plan && <button type="button" className="quiet-button" disabled={!!busy} onClick={() => {
        void mcpApi.status(receiptId).then((data) => setNotice(`Action status: ${data.status}. No active connection. Remote jobs may continue independently.`)).catch((e: Error) => setError(e.message));
      }}>Check last action status</button>}
      {result && <div className={`tool-result-box ${resultError ? "is-error" : ""}`}>
        <h4>{resultError ? "Tool reported an error" : "Tool output"}</h4><RichText markdown={result} />
        {!resultError && <button type="button" className="secondary-button" disabled={!!busy || saved} onClick={() => {
          void perform("Saving material…", async () => {
            await ovaelApi.uploadDocument(new File([result], "mcp-education-result.md", { type: "text/markdown" }), undefined, true);
            await onImport(); if (mounted.current) setSaved(true);
          });
        }}>{saved ? "Added to Materials" : "Save as material"}</button>}
      </div>}
  </section>;
}
