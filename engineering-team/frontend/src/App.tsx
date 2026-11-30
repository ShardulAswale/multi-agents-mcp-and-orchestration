import { useEffect, useState } from "react";

type Run = { id: string; task: string; status: string; origin: "demo" | "actual" };
type Event = {
  event_id: string; sequence: number; source: string; target: string;
  operation: string; purpose: string; status: string; duration_ms: number | null;
  input_summary: string; output_summary: string; origin: "demo" | "actual";
};
const api = "/api/v1";

export default function App() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [cursor, setCursor] = useState(0);
  const [error, setError] = useState("");
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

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
      const data = await request<Event[]>(`${api}/runs/${next.id}/events`);
      setRun(next); setEvents(data); setCursor(0); setPlaying(false); setError("");
    } catch (e) { setError(String(e)); }
  }

  async function createDemo() {
    try {
      const next = await request<Run>(`${api}/runs/demo`, {method: "POST"});
      await loadRuns(); await selectRun(next);
    } catch (e) { setError(String(e)); }
  }

  useEffect(() => { void loadRuns(); }, []);
  useEffect(() => {
    if (!playing || cursor >= events.length) {
      if (playing && cursor >= events.length) setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setCursor(n => n + 1), 900 / speed);
    return () => window.clearTimeout(timer);
  }, [playing, cursor, speed, events.length]);

  const visible = events.slice(0, cursor);
  const selected = visible.at(-1);
  const lanes = [...new Set(events.flatMap(e => [e.source, e.target]))];

  return <main>
    <header>
      <div><div className="eyebrow">AGENTFORGE / ENGINEERING WORKSPACE</div><h1>Execution sequence replay</h1><p>UML-style lifelines, directional tool calls, and inspectable execution history.</p></div>
      <button onClick={createDemo}>Create demo run</button>
    </header>
    <section className="layout">
      <aside>
        <h2>Recorded runs</h2>
        {runs.length === 0 && <p className="muted">No runs yet. Create an illustrative demo.</p>}
        {runs.map(r => <button key={r.id} className={run?.id===r.id?"run selected":"run"} onClick={() => void selectRun(r)}>
          <strong>{r.task}</strong><span>{r.origin.toUpperCase()} · {r.status}</span>
        </button>)}
        <p className="note">DEMO traces are synthetic. No MCP tool or LLM is called by this foundation.</p>
      </aside>
      <article>
        {error && <div role="alert" className="error">{error}</div>}
        {!run ? <div className="empty">Select a run or create a demo to explore the sequence diagram.</div> : <>
          <div className="toolbar">
            <div><strong>{run.task}</strong><small> {run.origin === "demo" ? "SIMULATED TRACE" : "RECORDED RUN"}</small></div>
            <div className="controls">
              <button onClick={() => {setCursor(0);setPlaying(false)}}>↺</button>
              <button onClick={() => {setPlaying(false);setCursor(c=>Math.max(0,c-1))}}>←</button>
              <button onClick={() => setPlaying(v=>!v)}>{playing?"Pause":"Play"}</button>
              <button onClick={() => {setPlaying(false);setCursor(c=>Math.min(events.length,c+1))}}>→</button>
              <select aria-label="Playback speed" value={speed} onChange={e=>setSpeed(Number(e.target.value))}>
                <option value={0.5}>0.5×</option><option value={1}>1×</option><option value={2}>2×</option><option value={4}>4×</option>
              </select>
              <span>{cursor}/{events.length}</span>
            </div>
          </div>
          <input aria-label="Replay position" type="range" min="0" max={events.length} value={cursor} onChange={e=>{setPlaying(false);setCursor(Number(e.target.value))}}/>
          <div className="sequence" style={{minWidth: Math.max(580, lanes.length*116)}}>
            <div className="lanes" style={{gridTemplateColumns:`repeat(${lanes.length},minmax(100px,1fr))`}}>
              {lanes.map(lane=><div key={lane} className="lane"><div className="lifeline-label">{lane}</div><div className="lifeline"/></div>)}
            </div>
            <div className="messages">
              {visible.map((evt,i) => {
                const start=lanes.indexOf(evt.source), end=lanes.indexOf(evt.target);
                const left=(Math.min(start,end)+.5)*100/lanes.length;
                const width=Math.max(3,Math.abs(end-start)*100/lanes.length);
                return <button className="message" key={evt.event_id} style={{top:84+i*62,left:`${left}%`,width:`${width}%`}} onClick={()=>setCursor(i+1)}>
                  <span className="call">{start<=end?"→":"←"} {evt.operation}</span>
                  <span className="purpose">{evt.purpose}</span>
                </button>;
              })}
            </div>
          </div>
          <div className="inspector">
            <h2>Arrow inspector</h2>
            {selected ? <>
              <div className="detail"><span>From → To</span><strong>{selected.source} → {selected.target}</strong></div>
              <div className="detail"><span>Operation</span><code>{selected.operation}</code></div>
              <div className="detail"><span>Purpose</span><strong>{selected.purpose}</strong></div>
              <div className="detail"><span>Result</span><strong>{selected.status} · {selected.duration_ms ?? "—"} ms</strong></div>
              <div className="detail"><span>Evidence</span><strong>{selected.output_summary || "No output summary"}</strong></div>
            </> : <p className="muted">Step forward to inspect a tool call.</p>}
          </div>
        </>}
      </article>
    </section>
  </main>;
}
