"""Validated MCP filesystem execution and event recording."""
from __future__ import annotations

import asyncio
import hashlib
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from mcp import Client, StdioServerParameters
from mcp.types import TextContent

from backend.models import Event, Run, RunStatus
from backend.store import EventStore

ALLOWED_TOOLS = frozenset({"read_text_file"})
DEFAULT_TIMEOUT_SECONDS = 8.0
MAX_RESULT_CHARS = 64 * 1024


class MCPExecutionError(RuntimeError):
    pass


class MCPConnectionError(MCPExecutionError):
    pass


class MCPToolError(MCPExecutionError):
    pass


class MCPTimeoutError(MCPExecutionError):
    pass


class MCPPermissionError(MCPExecutionError):
    pass


@dataclass(frozen=True)
class MCPCallResult:
    text: str
    discovered_tools: tuple[str, ...]


Invoker = Callable[[Path, str, dict[str, str], float], Awaitable[MCPCallResult]]


def _validate_request(workspace: Path, tool_name: str, arguments: dict[str, str]) -> None:
    if tool_name not in ALLOWED_TOOLS:
        raise MCPPermissionError(f"tool is not allowlisted: {tool_name}")
    if set(arguments) != {"path"} or not isinstance(arguments["path"], str):
        raise MCPPermissionError("read_text_file requires exactly one string path")
    requested = Path(arguments["path"])
    if not arguments["path"] or "\x00" in arguments["path"] or requested.is_absolute():
        raise MCPPermissionError("path must be a non-empty relative path")
    root = workspace.resolve(strict=True)
    candidate = (root / requested).resolve(strict=False)
    if not candidate.is_relative_to(root):
        raise MCPPermissionError("path escapes the restricted workspace")


def _result_text(result) -> str:
    if result.is_error:
        detail = " ".join(
            item.text for item in result.content if isinstance(item, TextContent)
        )
        raise MCPToolError(detail or "filesystem MCP tool failed")
    if not result.content or any(not isinstance(item, TextContent) for item in result.content):
        raise MCPToolError("filesystem MCP returned a non-text response")
    text = "\n".join(item.text for item in result.content)
    if len(text) > MAX_RESULT_CHARS:
        raise MCPToolError("filesystem MCP response exceeds the result limit")
    return text


async def _invoke_stdio(
    workspace: Path, tool_name: str, arguments: dict[str, str], timeout_s: float
) -> MCPCallResult:
    project = Path(__file__).resolve().parent.parent
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m", "backend.filesystem_server", "--workspace", str(workspace.resolve())
        ],
        cwd=project,
    )
    async with Client(
        params, raise_exceptions=False, read_timeout_seconds=timeout_s
    ) as client:
        response = await client.list_tools(cache_mode="reload")
        names = tuple(tool.name for tool in response.tools)
        selected = next((tool for tool in response.tools if tool.name == tool_name), None)
        if selected is None:
            selection_error = MCPToolError(
                f"server did not advertise allowlisted tool: {tool_name}"
            )
            result = None
        elif (
            selected.annotations is None
            or selected.annotations.read_only_hint is not True
        ):
            selection_error = MCPPermissionError("server tool is not marked read-only")
            result = None
        else:
            selection_error = None
            result = await client.call_tool(
                tool_name, arguments=arguments, read_timeout_seconds=timeout_s
            )
    if selection_error is not None:
        raise selection_error
    return MCPCallResult(_result_text(result), names)


async def invoke_filesystem_tool(
    workspace: Path,
    filename: str,
    *,
    timeout_s: float = DEFAULT_TIMEOUT_SECONDS,
    invoker: Invoker | None = None,
) -> MCPCallResult:
    arguments = {"path": filename}
    _validate_request(workspace, "read_text_file", arguments)
    try:
        async with asyncio.timeout(timeout_s):
            return await (invoker or _invoke_stdio)(
                workspace, "read_text_file", arguments, timeout_s
            )
    except TimeoutError as exc:
        raise MCPTimeoutError("filesystem MCP operation timed out") from exc
    except MCPExecutionError:
        raise
    except Exception as exc:
        raise MCPConnectionError("filesystem MCP connection failed") from exc


def _safe_error(exc: Exception, workspace: Path) -> str:
    detail = str(exc).replace(str(workspace.resolve()), "<workspace>")
    return f"{type(exc).__name__}: {detail}"[:240]


async def create_mcp_demo(
    store: EventStore,
    workspace: Path,
    filename: str = "sample.txt",
    *,
    timeout_s: float = DEFAULT_TIMEOUT_SECONDS,
    invoker: Invoker | None = None,
) -> Run:
    run = store.create_run(Run(task="Read allowlisted MCP fixture", origin="actual"))
    store.set_status(run.id, RunStatus.RUNNING)
    span_id = str(uuid4())
    parent_span_id = f"run:{run.id}"
    started_at = datetime.now(timezone.utc)
    started_clock = perf_counter()
    store.append(Event(
        run_id=run.id,
        sequence=1,
        type="tool.called",
        timestamp=started_at,
        started_at=started_at,
        span_id=span_id,
        parent_span_id=parent_span_id,
        source="Agent",
        target="Filesystem MCP",
        operation="read_text_file",
        purpose="Read the fixed AgentForge sample file",
        status="started",
        input_summary=f"path={filename}",
        origin="actual",
    ))
    try:
        result = await invoke_filesystem_tool(
            workspace, filename, timeout_s=timeout_s, invoker=invoker
        )
    except Exception as exc:
        ended_at = datetime.now(timezone.utc)
        duration_ms = max(0, round((perf_counter() - started_clock) * 1000))
        store.append(Event(
            run_id=run.id,
            sequence=2,
            type="tool.failed",
            timestamp=ended_at,
            started_at=started_at,
            ended_at=ended_at,
            span_id=span_id,
            parent_span_id=parent_span_id,
            source="Agent",
            target="Filesystem MCP",
            operation="read_text_file",
            purpose="Read the fixed AgentForge sample file",
            status="failed",
            duration_ms=duration_ms,
            input_summary=f"path={filename}",
            output_summary=_safe_error(exc, workspace),
            origin="actual",
        ))
        store.set_status(run.id, RunStatus.FAILED)
    else:
        ended_at = datetime.now(timezone.utc)
        duration_ms = max(0, round((perf_counter() - started_clock) * 1000))
        digest = hashlib.sha256(result.text.encode("utf-8")).hexdigest()[:12]
        store.append(Event(
            run_id=run.id,
            sequence=2,
            type="tool.completed",
            timestamp=ended_at,
            started_at=started_at,
            ended_at=ended_at,
            span_id=span_id,
            parent_span_id=parent_span_id,
            source="Agent",
            target="Filesystem MCP",
            operation="read_text_file",
            purpose="Read the fixed AgentForge sample file",
            status="success",
            duration_ms=duration_ms,
            input_summary=f"path={filename}",
            output_summary=(
                f"text chars={len(result.text)}, sha256={digest}; "
                f"discovered={','.join(result.discovered_tools)}"
            ),
            origin="actual",
        ))
        store.set_status(run.id, RunStatus.COMPLETED)
    return store.get_run(run.id)
