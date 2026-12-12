# AgentForge — engineering agent observability foundation

A learning-first, replayable agent workspace. Phase 1 executes restricted, read-only filesystem and product-page MCP tools. Synthetic examples remain explicitly marked `demo`; LLM agents and sandbox execution are not implemented.

## Run backend

```bash
cd engineering-team
python -m pip install -e ".[dev]"
uvicorn backend.main:app --reload
```

Open http://localhost:8000/docs. To seed an illustrative run:

```bash
curl -X POST http://localhost:8000/api/v1/runs/demo
```

To execute and record the real allowlisted filesystem MCP read:

```bash
curl -X POST http://localhost:8000/api/v1/runs/mcp-demo
```

The returned `id` can be loaded at `/api/v1/runs/{id}/events`. API data persists in SQLite, default `./agentforge.sqlite3` (change via `AGENTFORGE_DB`).

## Run frontend

```bash
cd engineering-team/frontend
npm install
npm run dev
```

Open the local Vite URL and click **Run actual MCP read** or **Create demo run**. Both replay persisted events; replay never re-executes MCP tools. Actual and synthetic runs are visibly distinguished.

The **Check a product page** form performs a real read-only MCP retrieval and records the product name, price and availability. For SSRF safety, hosts must be explicitly allowlisted. The default is the public scraping fixture `books.toscrape.com`; configure a comma-separated list with `AGENTFORGE_WEB_HOSTS`. The tool does not render JavaScript, click, log in, add to cart or purchase.

## Headless Tool Playground

The Tool Playground is independent from replay. It currently exposes:

- `read_file` and `list_directory` within the configured fixture workspace.
- `browser_open` for explicitly allowlisted public hosts.

Each Python implementation under `backend/tools/` returns the common `ToolResult` contract and can run without FastAPI, React or event storage. The API routes under `/api/v1/tools/` return that raw result. Event observation is best-effort and returns a run ID in the `X-AgentForge-Run-Id` header; an event-store failure cannot change the tool result. UML replay lives separately under `frontend/src/visualisations/`. The filesystem root defaults to the safe fixture and can be changed with `AGENTFORGE_TOOL_WORKSPACE`; paths remain restricted to that root.

`browser_open` opens the default browser on the machine running the backend. The default host is `books.toscrape.com`; configure a comma-separated allowlist with `AGENTFORGE_BROWSER_HOSTS`. It always requires an explicit request and does not click or submit anything.

## Tests

```bash
cd engineering-team
python -m pytest -q
```

## Safety boundary

Filesystem access is constrained to the committed fixture workspace with a size limit and traversal checks. Web and browser tools accept only allowlisted public HTTP(S) hosts. No arbitrary paths, public code execution, GitHub writes, purchases, or secrets are supported. Do not deploy this development API publicly without authentication.

See `docs/architecture/MASTER_PLAN.md` for the phased roadmap.
