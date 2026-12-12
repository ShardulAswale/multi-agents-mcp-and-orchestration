export type Result = {
  success: boolean;
  data: Record<string, unknown> | null;
  error_code: string | null;
  error_message: string | null;
};

export default function ToolResult({result}: {result: Result | null}) {
  if (!result) return <div className="tool-result empty-result">Run the tool to see its structured result.</div>;
  return <div className={`tool-result ${result.success ? "tool-ok" : "tool-error"}`}>
    <div className="result-heading"><strong>{result.success ? "Success" : "Failed"}</strong>{result.error_code && <code>{result.error_code}</code>}</div>
    {result.error_message && <p>{result.error_message}</p>}
    <details open><summary>Raw JSON</summary><pre>{JSON.stringify(result, null, 2)}</pre></details>
  </div>;
}
