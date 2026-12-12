"""AgentForge API: persisted runs and observable replay events."""
import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from backend.demo import create_demo
from backend.api.tools import build_tools_router
from backend.mcp_execution import create_mcp_demo
from backend.models import CreateRun, ProductCheckRequest, Run
from backend.store import EventStore
from backend.web_execution import create_product_check

app = FastAPI(title="AgentForge", version="0.1.0")
origins = [part.strip() for part in os.getenv("AGENTFORGE_CORS_ORIGINS", "http://localhost:5173").split(",") if part.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

_db = os.getenv("AGENTFORGE_DB", str(Path(__file__).resolve().parent.parent / "agentforge.sqlite3"))
store = EventStore(_db)
_default_workspace = Path(__file__).resolve().parent / "fixtures" / "mcp_workspace"
MCP_WORKSPACE = Path(os.getenv("AGENTFORGE_TOOL_WORKSPACE", str(_default_workspace))).resolve()
WEB_ALLOWED_HOSTS = frozenset(
    host.strip().lower().rstrip(".")
    for host in os.getenv("AGENTFORGE_WEB_HOSTS", "books.toscrape.com").split(",")
    if host.strip()
)
BROWSER_ALLOWED_HOSTS = frozenset(
    host.strip().lower().rstrip(".")
    for host in os.getenv("AGENTFORGE_BROWSER_HOSTS", "books.toscrape.com").split(",")
    if host.strip()
)
app.include_router(build_tools_router(MCP_WORKSPACE, BROWSER_ALLOWED_HOSTS, store))


@app.get("/health")
def health():
    return {
        "ok": True,
        "phase": "mcp-replay",
        "live_execution": False,
        "mcp_execution": True,
        "web_product_check": True,
    }


@app.post("/api/v1/runs", response_model=Run, status_code=201)
def new_run(body: CreateRun):
    # Future execution phases will schedule work. This only persists an unstarted run.
    return store.create_run(Run(task=body.task))


@app.post("/api/v1/runs/demo", response_model=Run, status_code=201)
def demo_run():
    return create_demo(store)


@app.post("/api/v1/runs/mcp-demo", response_model=Run, status_code=201)
async def mcp_demo_run():
    return await create_mcp_demo(store, MCP_WORKSPACE)


@app.post("/api/v1/runs/product-check", response_model=Run, status_code=201)
async def product_check_run(body: ProductCheckRequest):
    return await create_product_check(store, body.url, body.product, WEB_ALLOWED_HOSTS)


@app.get("/api/v1/runs", response_model=list[Run])
def list_runs():
    return store.list_runs()


@app.get("/api/v1/runs/{run_id}", response_model=Run)
def get_run(run_id: str):
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/api/v1/runs/{run_id}/events")
def events(run_id: str, after: int = 0):
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return store.events(run_id, after=max(0, after))


@app.get("/api/v1/runs/{run_id}/stream")
async def stream(run_id: str, request: Request):
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")

    async def generator():
        cursor = 0
        while not await request.is_disconnected():
            pending = store.events(run_id, after=cursor)
            for event in pending:
                cursor = event.sequence
                yield f"id: {cursor}\nevent: execution\ndata: {event.model_dump_json()}\n\n"
            run = store.get_run(run_id)
            if run and run.status.value in ("completed", "failed"):
                yield "event: done\ndata: {}\n\n"
                break
            await asyncio.sleep(0.75)
    return StreamingResponse(generator(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
