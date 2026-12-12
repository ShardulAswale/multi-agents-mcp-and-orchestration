import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.main as server
from backend.mcp_execution import (
    MCPCallResult,
    MCPConnectionError,
    MCPPermissionError,
    MCPTimeoutError,
    MCPToolError,
    create_mcp_demo,
    invoke_filesystem_tool,
)
from backend.store import EventStore


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    root = tmp_path / "fixture"
    root.mkdir()
    (root / "sample.txt").write_text("integration fixture", encoding="utf-8")
    return root


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(str(tmp_path / "events.sqlite3"))


@pytest.mark.integration
def test_real_mcp_connection_and_tool_discovery(workspace: Path):
    result = asyncio.run(invoke_filesystem_tool(workspace, "sample.txt"))
    assert result.discovered_tools == ("read_text_file",)


@pytest.mark.integration
def test_real_filesystem_tool_call(workspace: Path):
    result = asyncio.run(invoke_filesystem_tool(workspace, "sample.txt"))
    assert result.text == "integration fixture"


@pytest.mark.integration
def test_real_mcp_api_endpoint(monkeypatch, store: EventStore, workspace: Path):
    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "MCP_WORKSPACE", workspace)
    response = TestClient(server.app).post("/api/v1/runs/mcp-demo")
    assert response.status_code == 201
    body = response.json()
    assert body["origin"] == "actual"
    assert body["status"] == "completed"
    events = store.events(body["id"])
    assert [event.type for event in events] == ["tool.called", "tool.completed"]


def test_connection_failure_is_classified(workspace: Path):
    async def disconnected(*_args):
        raise OSError("server unavailable")

    with pytest.raises(MCPConnectionError, match="connection failed"):
        asyncio.run(
            invoke_filesystem_tool(workspace, "sample.txt", invoker=disconnected)
        )


def test_tool_failure_is_preserved(workspace: Path):
    async def failed(*_args):
        raise MCPToolError("read failed")

    with pytest.raises(MCPToolError, match="read failed"):
        asyncio.run(invoke_filesystem_tool(workspace, "sample.txt", invoker=failed))


def test_timeout_is_classified(workspace: Path):
    async def stalled(*_args):
        await asyncio.sleep(0.2)
        return MCPCallResult("late", ("read_text_file",))

    with pytest.raises(MCPTimeoutError, match="timed out"):
        asyncio.run(
            invoke_filesystem_tool(
                workspace, "sample.txt", timeout_s=0.01, invoker=stalled
            )
        )


@pytest.mark.parametrize("path", ["../outside.txt", "C:\\Windows\\win.ini"])
def test_workspace_path_restrictions(workspace: Path, path: str):
    async def must_not_run(*_args):
        raise AssertionError("restricted request reached the MCP transport")

    with pytest.raises(MCPPermissionError):
        asyncio.run(invoke_filesystem_tool(workspace, path, invoker=must_not_run))


def test_event_order_persistence_and_redaction(store: EventStore, workspace: Path):
    async def success(*_args):
        return MCPCallResult("sensitive fixture text", ("read_text_file",))

    run = asyncio.run(create_mcp_demo(store, workspace, invoker=success))
    assert run.status.value == "completed"
    events = EventStore(store.path).events(run.id)
    assert [event.sequence for event in events] == [1, 2]
    assert [event.type for event in events] == ["tool.called", "tool.completed"]
    assert all(event.origin == "actual" for event in events)
    assert events[0].span_id == events[1].span_id
    assert events[1].started_at and events[1].ended_at
    assert "sensitive fixture text" not in events[1].output_summary
    assert "sha256=" in events[1].output_summary


def test_failed_execution_is_persisted(store: EventStore, workspace: Path):
    async def failed(*_args):
        raise MCPToolError("read failed")

    run = asyncio.run(create_mcp_demo(store, workspace, invoker=failed))
    events = store.events(run.id)
    assert run.status.value == "failed"
    assert events[-1].type == "tool.failed"
    assert events[-1].status == "failed"
    assert "read failed" in events[-1].output_summary


def test_api_persists_actual_run_and_replay_does_not_execute(
    monkeypatch, store: EventStore, workspace: Path
):
    calls = 0

    async def success(*_args):
        nonlocal calls
        calls += 1
        return MCPCallResult("fixture", ("read_text_file",))

    async def run_demo(target_store, target_workspace):
        assert target_store is store
        assert target_workspace == workspace
        return await create_mcp_demo(target_store, target_workspace, invoker=success)

    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "MCP_WORKSPACE", workspace)
    monkeypatch.setattr(server, "create_mcp_demo", run_demo)
    client = TestClient(server.app)

    response = client.post("/api/v1/runs/mcp-demo")
    assert response.status_code == 201
    assert response.json()["origin"] == "actual"
    run_id = response.json()["id"]
    first = client.get(f"/api/v1/runs/{run_id}/events")
    second = client.get(f"/api/v1/runs/{run_id}/events")
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert calls == 1
