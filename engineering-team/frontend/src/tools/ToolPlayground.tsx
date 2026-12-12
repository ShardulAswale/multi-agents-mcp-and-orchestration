import {FormEvent, useState} from "react";
import ToolResult, {type Result} from "./ToolResult";

async function execute(path: string, body: object): Promise<Result> {
  const response = await fetch(path, {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}: ${await response.text()}`);
  return response.json() as Promise<Result>;
}

export default function ToolPlayground() {
  const [filePath, setFilePath] = useState("sample.txt");
  const [fileOperation, setFileOperation] = useState<"read" | "list">("read");
  const [fileResult, setFileResult] = useState<Result | null>(null);
  const [browserUrl, setBrowserUrl] = useState("https://books.toscrape.com/");
  const [browserResult, setBrowserResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState("");

  async function runFilesystem(event: FormEvent) {
    event.preventDefault(); setBusy("filesystem");
    try { setFileResult(await execute(`/api/v1/tools/filesystem/${fileOperation}`, {path: filePath})); }
    catch (error) { setFileResult({success:false,data:null,error_code:"request_failed",error_message:String(error)}); }
    finally { setBusy(""); }
  }

  async function openBrowser(event: FormEvent) {
    event.preventDefault(); setBusy("browser");
    try { setBrowserResult(await execute("/api/v1/tools/browser/open", {url: browserUrl})); }
    catch (error) { setBrowserResult({success:false,data:null,error_code:"request_failed",error_message:String(error)}); }
    finally { setBusy(""); }
  }

  return <section id="tool-playground" className="tool-playground">
    <div className="section-heading"><span className="eyebrow">HEADLESS TOOLS</span><h2>Tool Playground</h2><p>Execute raw tools directly. Results do not depend on replay or any visualisation.</p></div>
    <div className="tool-grid">
      <article className="tool-card">
        <div className="tool-card-title"><div><span>FILESYSTEM</span><h3>{fileOperation === "read" ? "read_file" : "list_directory"}</h3></div><b>LOCAL</b></div>
        <form onSubmit={runFilesystem}>
          <label>Operation<select value={fileOperation} onChange={event=>setFileOperation(event.target.value as "read"|"list")}><option value="read">Read file</option><option value="list">List directory</option></select></label>
          <label>Relative path<input required value={filePath} onChange={event=>setFilePath(event.target.value)} maxLength={500}/></label>
          <button disabled={busy==="filesystem"}>{busy==="filesystem" ? "Running…" : "Run tool"}</button>
        </form>
        <p className="boundary">Restricted workspace only. Absolute paths and traversal are rejected.</p>
        <ToolResult result={fileResult}/>
      </article>
      <article className="tool-card">
        <div className="tool-card-title"><div><span>BROWSER</span><h3>browser_open</h3></div><b>LOCAL</b></div>
        <form onSubmit={openBrowser}>
          <label>Public URL<input type="url" required value={browserUrl} onChange={event=>setBrowserUrl(event.target.value)} maxLength={2000}/></label>
          <button disabled={busy==="browser"}>{busy==="browser" ? "Opening…" : "Open browser tab"}</button>
        </form>
        <p className="boundary">Explicit click required. Opens on the backend host; default allowed host is books.toscrape.com.</p>
        <ToolResult result={browserResult}/>
      </article>
    </div>
  </section>;
}
