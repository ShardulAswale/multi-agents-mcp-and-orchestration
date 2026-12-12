import { useEffect, useState } from "react";
import ToolPlayground from "./tools/ToolPlayground";
import UmlReplay, {type ExecutionEvent, type Run} from "./visualisations/uml/UmlReplay";
const api = "/api/v1";

export default function App() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [error, setError] = useState("");
  const [productUrl, setProductUrl] = useState("https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html");
  const [productName, setProductName] = useState("A Light in the Attic");
  const [checking, setChecking] = useState(false);

  async function request<T>(url: string, options?: RequestInit): Promise<T> {
    const res = await fetch(url, options);
    if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
    return res.json() as Promise<T>;
  }

  async function loadRuns() {
    try { setRuns(await request<Run[]>(`${api}/runs`)); }
    catch (e) { setError(String(e)); }
  }

  async function selectRun(next: Run) {
    try {
      const data = await request<ExecutionEvent[]>(`${api}/runs/${next.id}/events`);
      setRun(next); setEvents(data); setError("");
    } catch (e) { setError(String(e)); }
  }

  async function createDemo() {
    try {
      const next = await request<Run>(`${api}/runs/demo`, {method: "POST"});
      await loadRuns(); await selectRun(next);
    } catch (e) { setError(String(e)); }
  }

  async function createMcpDemo() {
    try {
      const next = await request<Run>(`${api}/runs/mcp-demo`, {method: "POST"});
      await loadRuns(); await selectRun(next);
    } catch (e) { setError(String(e)); }
  }

  async function checkProduct(event: React.FormEvent) {
    event.preventDefault(); setChecking(true);
    try {
      const next = await request<Run>(`${api}/runs/product-check`, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({url: productUrl, product: productName}),
      });
      await loadRuns(); await selectRun(next);
    } catch (e) { setError(String(e)); }
    finally { setChecking(false); }
  }

  useEffect(() => { void loadRuns(); }, []);
  return <main>
    <nav className="topnav" aria-label="Primary navigation">
      <a className="brand" href="#top"><span>AF</span><strong>AgentForge</strong></a>
      <div className="navmenus">
        <details className="navmenu">
          <summary>AI Agents <span aria-hidden="true">⌄</span></summary>
          <div className="dropdown">
            <a href="#product-check"><strong>Product Agent</strong><small>Checks an allowlisted product page</small><em>LIVE</em></a>
            <span className="disabled-item"><strong>Engineering Agent</strong><small>Read, patch and test loop</small><em>PLANNED</em></span>
            <span className="disabled-item"><strong>Agent Team</strong><small>Planner, developer, tester and reviewer</small><em>PLANNED</em></span>
          </div>
        </details>
        <details className="navmenu">
          <summary>MCP Tools <span aria-hidden="true">⌄</span></summary>
          <div className="dropdown">
            <button type="button" onClick={createMcpDemo}><strong>Filesystem MCP</strong><small>Run the restricted fixture read</small><em>LIVE</em></button>
            <a href="#product-check"><strong>Web MCP</strong><small>Retrieve an allowlisted product page</small><em>LIVE</em></a>
            <a href="#tool-playground"><strong>Raw tool playground</strong><small>Run filesystem and browser tools directly</small><em>LIVE</em></a>
            <span className="disabled-item"><strong>Test Runner MCP</strong><small>Sandboxed allowlisted test commands</small><em>PLANNED</em></span>
          </div>
        </details>
        <details className="navmenu">
          <summary>Integrations <span aria-hidden="true">⌄</span></summary>
          <div className="dropdown wide">
            <a href="#product-check"><strong>Product check</strong><small>Product Agent + Web MCP + persisted replay</small><em>LIVE</em></a>
            <a href="#tool-playground"><strong>Tool Playground</strong><small>Headless tools + structured raw results</small><em>LIVE</em></a>
            <button type="button" onClick={createMcpDemo}><strong>Fixture inspection</strong><small>Agent + Filesystem MCP + persisted replay</small><em>LIVE</em></button>
            <span className="disabled-item"><strong>Bug-fix workflow</strong><small>Engineering Agent + Filesystem + Test Runner</small><em>PLANNED</em></span>
          </div>
        </details>
      </div>
      <a className="replay-link" href="#replay">Recorded runs</a>
    </nav>
    <header id="top">
      <div><div className="eyebrow">AGENTFORGE / ENGINEERING WORKSPACE</div><h1>Execution sequence replay</h1><p>UML-style lifelines, directional tool calls, and inspectable execution history.</p></div>
      <div className="actions"><button onClick={createMcpDemo}>Run filesystem check</button><button onClick={createDemo}>Create demo run</button></div>
    </header>
    <form id="product-check" className="product-check" onSubmit={checkProduct}>
      <div><span className="integration-label">PRODUCT AGENT + WEB MCP</span><strong>Check a product page</strong><small>Read-only retrieval. Allowed host: books.toscrape.com</small></div>
      <label>Product <input value={productName} onChange={e=>setProductName(e.target.value)} maxLength={200}/></label>
      <label>Product URL <input type="url" required value={productUrl} onChange={e=>setProductUrl(e.target.value)} maxLength={2000}/></label>
      <button disabled={checking}>{checking ? "Checking…" : "Open and check"}</button>
    </form>
    <ToolPlayground/>
    <section id="replay" className="layout">
      <aside>
        <h2>Recorded runs</h2>
        {runs.length === 0 && <p className="muted">No runs yet. Create an illustrative demo.</p>}
        {runs.map(r => <button key={r.id} className={run?.id===r.id?"run selected":"run"} onClick={() => void selectRun(r)}>
          <strong>{r.task}</strong><span>{r.origin.toUpperCase()} · {r.status} · {new Date(r.created_at).toLocaleString()}</span>
        </button>)}
        <p className="note">ACTUAL runs execute a restricted MCP tool once. Product checks only retrieve allowlisted public pages; they never click or purchase. DEMO traces remain synthetic. Replay only reads persisted events.</p>
      </aside>
      <article>
        {error && <div role="alert" className="error">{error}</div>}
        {!run ? <div className="empty">Select a run or create a demo to explore the sequence diagram.</div> : <UmlReplay run={run} events={events}/>}
      </article>
    </section>
  </main>;
}
