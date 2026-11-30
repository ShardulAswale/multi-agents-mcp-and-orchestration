# AgentForge — engineering agent observability foundation

A learning-first, replayable engineering-agent workspace. **This foundation does not yet execute LLM agents or MCP tool calls.** Its synthetic example events are explicitly marked `demo`; real MCP and sandbox execution are next phases.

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

The returned `id` can be loaded at `/api/v1/runs/{id}/events`. API data persists in SQLite, default `./agentforge.sqlite3` (change via `AGENTFORGE_DB`).

## Run frontend

```bash
cd engineering-team/frontend
npm install
npm run dev
```

Open the local Vite URL and click **Create demo run**. The UML-style sequence replay renders real stored events, but the sample events are *illustrative* and **do not call any external tools**. The viewer supports selecting event arrows and step-through replay.

## Tests

```bash
cd engineering-team
python -m pytest -q
```

## Safety boundary

No public code execution, GitHub writes, or secrets are supported by this phase. Future tool execution must use isolated workers and explicit permissions. Do not deploy this development API publicly without authentication.

See `docs/architecture/MASTER_PLAN.md` for the phased roadmap.
