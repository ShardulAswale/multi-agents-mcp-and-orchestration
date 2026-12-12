import {useEffect, useState} from "react";

export type Run = { id: string; task: string; status: string; origin: "demo" | "actual"; created_at: string };
export type ExecutionEvent = {
  event_id: string; sequence: number; type: string; timestamp: string;
  started_at: string | null; ended_at: string | null; span_id: string;
  parent_span_id: string | null; source: string; target: string;
  operation: string; purpose: string; status: string; duration_ms: number | null;
  input_summary: string; output_summary: string; origin: "demo" | "actual";
};

export default function UmlReplay({run, events}: {run: Run; events: ExecutionEvent[]}) {
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => { setCursor(0); setPlaying(false); setSelectedId(null); }, [run.id]);
  useEffect(() => {
    if (!playing || cursor >= events.length) {
      if (playing && cursor >= events.length) setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setCursor(value => value + 1), 900 / speed);
    return () => window.clearTimeout(timer);
  }, [playing, cursor, speed, events.length]);

  const visible = events.slice(0, cursor);
  const selected = visible.find(event => event.event_id === selectedId) ?? visible.at(-1);
  const lanes = [...new Set(events.flatMap(event => [event.source, event.target]))];

  return <>
    <div className="toolbar">
      <div><strong>{run.task}</strong><small> {run.origin === "demo" ? "SIMULATED TRACE" : "RECORDED RUN"}</small></div>
      <div className="controls">
        <button aria-label="Replay" title="Replay" onClick={() => {setCursor(0);setPlaying(false);setSelectedId(null)}}>↺</button>
        <button aria-label="Previous" title="Previous" onClick={() => {setPlaying(false);setCursor(value=>Math.max(0,value-1));setSelectedId(null)}}>←</button>
        <button onClick={() => setPlaying(value=>!value)}>{playing?"Pause":"Play"}</button>
        <button aria-label="Next" title="Next" onClick={() => {setPlaying(false);setCursor(value=>Math.min(events.length,value+1));setSelectedId(null)}}>→</button>
        <select aria-label="Playback speed" value={speed} onChange={event=>setSpeed(Number(event.target.value))}>
          <option value={0.5}>0.5×</option><option value={1}>1×</option><option value={2}>2×</option><option value={4}>4×</option>
        </select><span>{cursor}/{events.length}</span>
      </div>
    </div>
    <input aria-label="Replay position" type="range" min="0" max={events.length} value={cursor} onChange={event=>{setPlaying(false);setCursor(Number(event.target.value));setSelectedId(null)}}/>
    <div className="sequence" style={{minWidth: Math.max(580, lanes.length*116)}}>
      <div className="lanes" style={{gridTemplateColumns:`repeat(${lanes.length},minmax(100px,1fr))`}}>
        {lanes.map(lane=><div key={lane} className="lane"><div className="lifeline-label">{lane}</div><div className="lifeline"/></div>)}
      </div>
      <div className="messages">{visible.map((event,index) => {
        const start=lanes.indexOf(event.source), end=lanes.indexOf(event.target);
        const left=(Math.min(start,end)+.5)*100/lanes.length;
        const width=Math.max(3,Math.abs(end-start)*100/lanes.length);
        return <button className={`message ${event.status} ${event.origin}`} key={event.event_id} style={{top:84+index*72,left:`${left}%`,width:`${width}%`}} onClick={()=>setSelectedId(event.event_id)}>
          <span className="call">{start<=end?"→":"←"} {event.operation}</span><span className="purpose">{event.purpose}</span>
          <span className="result">{event.status} · {event.duration_ms ?? "pending"}{event.duration_ms === null ? "" : " ms"} · {event.origin}</span>
        </button>;
      })}</div>
    </div>
    <div className="inspector"><h2>Arrow inspector</h2>{selected ? <>
      <div className="detail"><span>From → To</span><strong>{selected.source} → {selected.target}</strong></div>
      <div className="detail"><span>Event</span><code>{selected.type} · #{selected.sequence} · {selected.origin}</code></div>
      <div className="detail"><span>Operation</span><code>{selected.operation}</code></div>
      <div className="detail"><span>Purpose</span><strong>{selected.purpose}</strong></div>
      <div className="detail"><span>Result</span><strong>{selected.status} · {selected.duration_ms ?? "—"} ms</strong></div>
      <div className="detail"><span>Input</span><strong>{selected.input_summary || "No input summary"}</strong></div>
      <div className="detail"><span>Evidence</span><strong>{selected.output_summary || "No output summary"}</strong></div>
      <div className="detail"><span>Span</span><code>{selected.span_id}</code></div>
      <div className="detail"><span>Timing</span><strong>{selected.started_at ?? selected.timestamp} → {selected.ended_at ?? "pending"}</strong></div>
    </> : <p className="muted">Step forward to inspect a tool call.</p>}</div>
  </>;
}
