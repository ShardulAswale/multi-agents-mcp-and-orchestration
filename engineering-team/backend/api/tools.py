"""Raw tool execution API, independent from replay visualisation."""
from pathlib import Path
from datetime import datetime, timezone
from time import perf_counter
from urllib.parse import urlsplit

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from backend.tools import ToolResult
from backend.tools.browser import browser_open
from backend.tools.filesystem import list_directory, read_file
from backend.execution.observer import record_tool_result
from backend.store import EventStore


class PathRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class BrowserOpenRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


def build_tools_router(workspace: Path, browser_hosts: frozenset[str], store: EventStore) -> APIRouter:
    router = APIRouter(prefix="/api/v1/tools", tags=["tools"])

    def observed(response: Response, result: ToolResult, *, name: str, target: str, purpose: str, input_summary: str, started_at: datetime, clock: float) -> ToolResult:
        run_id = record_tool_result(
            store, tool_name=name, target=target, purpose=purpose,
            input_summary=input_summary, result=result, started_at=started_at,
            duration_ms=round((perf_counter() - clock) * 1000),
        )
        if run_id:
            response.headers["X-AgentForge-Run-Id"] = run_id
        return result

    @router.post("/filesystem/read", response_model=ToolResult)
    def filesystem_read(body: PathRequest, response: Response):
        started_at, clock = datetime.now(timezone.utc), perf_counter()
        result = read_file(workspace, body.path)
        return observed(response, result, name="read_file", target="Filesystem Tool", purpose="Read a file from the restricted workspace", input_summary=f"path={body.path}", started_at=started_at, clock=clock)

    @router.post("/filesystem/list", response_model=ToolResult)
    def filesystem_list(body: PathRequest, response: Response):
        started_at, clock = datetime.now(timezone.utc), perf_counter()
        result = list_directory(workspace, body.path)
        return observed(response, result, name="list_directory", target="Filesystem Tool", purpose="List a directory in the restricted workspace", input_summary=f"path={body.path}", started_at=started_at, clock=clock)

    @router.post("/browser/open", response_model=ToolResult)
    def open_browser(body: BrowserOpenRequest, response: Response):
        started_at, clock = datetime.now(timezone.utc), perf_counter()
        result = browser_open(body.url, browser_hosts)
        host = (urlsplit(body.url).hostname or "unknown").lower()
        return observed(response, result, name="browser_open", target="Browser Tool", purpose="Open an allowlisted browser tab", input_summary=f"host={host}", started_at=started_at, clock=clock)

    return router
