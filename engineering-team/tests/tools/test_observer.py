from datetime import datetime, timezone

from backend.execution.observer import record_tool_result
from backend.store import EventStore
from backend.tools import ToolResult


def test_observer_persists_tool_metadata(tmp_path):
    store = EventStore(str(tmp_path / "events.sqlite3"))
    run_id = record_tool_result(
        store,
        tool_name="read_file",
        target="Filesystem Tool",
        purpose="Read fixture",
        input_summary="path=sample.txt",
        result=ToolResult.ok({"content": "not persisted", "size_bytes": 13}),
        started_at=datetime.now(timezone.utc),
        duration_ms=4,
    )
    events = store.events(run_id)
    assert [event.type for event in events] == ["tool.called", "tool.completed"]
    assert "not persisted" not in events[-1].output_summary


def test_recorder_failure_does_not_raise():
    class BrokenStore:
        def create_run(self, _run):
            raise RuntimeError("visualisation database unavailable")

    result = ToolResult.ok({"content": "tool still succeeded"})
    run_id = record_tool_result(
        BrokenStore(),
        tool_name="read_file",
        target="Filesystem Tool",
        purpose="Read fixture",
        input_summary="path=sample.txt",
        result=result,
        started_at=datetime.now(timezone.utc),
        duration_ms=1,
    )
    assert run_id is None
    assert result.success is True
