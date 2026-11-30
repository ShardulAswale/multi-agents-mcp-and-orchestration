from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.demo import create_demo
from backend.models import Event, Run
from backend.store import EventStore
import backend.main as server


@pytest.fixture
def store(tmp_path: Path):
    return EventStore(str(tmp_path / "events.sqlite3"))


def test_run_round_trip(store):
    run = store.create_run(Run(task="Fix bug"))
    loaded = store.get_run(run.id)
    assert loaded.id == run.id
    assert loaded.task == "Fix bug"
    assert loaded.origin == "actual"
    assert store.events(run.id) == []


def test_event_order_and_persistence(store):
    run = store.create_run(Run(task="Inspect logs"))
    store.append(Event(run_id=run.id, sequence=2, type="tool.completed", span_id="s2",
                       source="tool", target="agent", operation="return", purpose="Done", status="success"))
    store.append(Event(run_id=run.id, sequence=1, type="tool.called", span_id="s1",
                       source="agent", target="tool", operation="read", purpose="Read", status="started"))
    assert [event.sequence for event in store.events(run.id)] == [1, 2]
    reloaded = EventStore(store.path)
    assert len(reloaded.events(run.id, after=1)) == 1


def test_duplicate_sequence_is_rejected(store):
    run = store.create_run(Run(task="Fix bug"))
    event = Event(run_id=run.id, sequence=1, type="tool.called", span_id="s1",
                  source="a", target="b", operation="read", purpose="Inspect", status="started")
    store.append(event)
    with pytest.raises(Exception):
        store.append(event.model_copy(update={"event_id": "different"}))


def test_demo_is_explicitly_synthetic(store):
    run = create_demo(store)
    assert run.origin == "demo"
    assert run.status.value == "completed"
    items = store.events(run.id)
    assert len(items) >= 5
    assert all(e.origin == "demo" for e in items)
    assert all("no tool was executed" in e.output_summary for e in items)


def test_api(monkeypatch, store):
    monkeypatch.setattr(server, "store", store)
    client = TestClient(server.app)
    assert client.get("/health").json()["live_execution"] is False
    response = client.post("/api/v1/runs", json={"task": "Fix import"})
    assert response.status_code == 201
    run_id = response.json()["id"]
    assert client.get(f"/api/v1/runs/{run_id}/events").json() == []
    assert client.get("/api/v1/runs/not-a-run").status_code == 404
    demo = client.post("/api/v1/runs/demo")
    assert demo.status_code == 201
    assert len(client.get(f"/api/v1/runs/{demo.json()['id']}/events").json()) >= 5
