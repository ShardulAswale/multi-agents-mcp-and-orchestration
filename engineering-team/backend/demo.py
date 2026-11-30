"""Explicitly illustrative timeline. NEVER presented as real MCP execution."""
from backend.models import Event, Run, RunStatus
from backend.store import EventStore

DEMO_STEPS = [
    ("user", "orchestrator", "task.submit", "Receive bug-fix request"),
    ("orchestrator", "planner", "plan.create", "Create a bounded plan"),
    ("planner", "github_mcp", "github.search_code", "Locate failing parser and tests"),
    ("orchestrator", "developer", "task.delegate", "Assign a minimal patch"),
    ("developer", "filesystem_mcp", "filesystem.apply_patch", "Update parser implementation"),
    ("orchestrator", "tester", "task.delegate", "Request regression test run"),
    ("tester", "terminal_mcp", "terminal.run", "Execute pytest"),
    ("orchestrator", "reviewer", "task.delegate", "Request independent diff review"),
    ("reviewer", "git_mcp", "git.diff", "Review changed source"),
]


def create_demo(store: EventStore) -> Run:
    run = store.create_run(Run(task="DEMO: Fix parser bug and review patch", origin="demo"))
    store.set_status(run.id, RunStatus.RUNNING)
    for seq, (source, target, operation, purpose) in enumerate(DEMO_STEPS, 1):
        store.append(Event(
            run_id=run.id, sequence=seq, type="tool.completed" if "_mcp" in target else "task.assigned",
            span_id=f"demo-{seq}", source=source, target=target, operation=operation,
            purpose=purpose, status="success", duration_ms=seq * 17,
            output_summary="Illustrative result — no tool was executed", origin="demo",
        ))
    store.set_status(run.id, RunStatus.COMPLETED)
    return store.get_run(run.id)
