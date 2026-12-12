from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.api.tools as tool_api
from backend.api.tools import build_tools_router
from backend.store import EventStore
from backend.tools import ToolResult


def client(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "sample.txt").write_text("fixture", encoding="utf-8")
    app = FastAPI()
    app.include_router(build_tools_router(
        workspace, frozenset({"books.toscrape.com"}),
        EventStore(str(tmp_path / "events.sqlite3")),
    ))
    return TestClient(app)


def test_raw_filesystem_tool_api_reads_fixture(tmp_path):
    response = client(tmp_path).post(
        "/api/v1/tools/filesystem/read", json={"path": "sample.txt"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "content" in body["data"]


def test_raw_browser_tool_api_returns_tool_result(monkeypatch, tmp_path):
    monkeypatch.setattr(
        tool_api,
        "browser_open",
        lambda url, hosts: ToolResult.ok({"url": url, "opened": True, "hosts": sorted(hosts)}),
    )
    response = client(tmp_path).post(
        "/api/v1/tools/browser/open", json={"url": "https://books.toscrape.com/"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["opened"] is True
