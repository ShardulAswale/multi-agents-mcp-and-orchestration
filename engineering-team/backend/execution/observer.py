"""Best-effort event observation; recorder failures never fail tool execution."""
from datetime import datetime, timezone
from uuid import uuid4

from backend.models import Event, Run, RunStatus
from backend.store import EventStore
from backend.tools import ToolResult


def record_tool_result(
    store: EventStore,
    *,
    tool_name: str,
    target: str,
    purpose: str,
    input_summary: str,
    result: ToolResult,
    started_at: datetime,
    duration_ms: int,
) -> str | None:
    """Record an already-executed tool result without affecting its caller."""
    try:
        ended_at = datetime.now(timezone.utc)
        run = store.create_run(Run(task=purpose, origin="actual"))
        store.set_status(run.id, RunStatus.RUNNING)
        span_id = str(uuid4())
        common = dict(
            run_id=run.id,
            span_id=span_id,
            parent_span_id=f"run:{run.id}",
            source="Tool Playground",
            target=target,
            operation=tool_name,
            purpose=purpose,
            input_summary=input_summary[:240],
            origin="actual",
        )
        store.append(Event(
            sequence=1, type="tool.called", timestamp=started_at,
            started_at=started_at, status="started", **common,
        ))
        status = "success" if result.success else "failed"
        summary = (
            f"success; fields={','.join(sorted((result.data or {}).keys()))}"
            if result.success
            else f"{result.error_code}: {result.error_message}"
        )
        store.append(Event(
            sequence=2,
            type="tool.completed" if result.success else "tool.failed",
            timestamp=ended_at, started_at=started_at, ended_at=ended_at,
            status=status, duration_ms=max(0, duration_ms),
            output_summary=summary[:500], **common,
        ))
        store.set_status(run.id, RunStatus.COMPLETED if result.success else RunStatus.FAILED)
        return run.id
    except Exception:
        return None
