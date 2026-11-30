"""SQLite persistence for runs and ordered execution events."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from backend.models import Event, Run, RunStatus


class EventStore:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _initialize(self):
        with self.connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, task TEXT NOT NULL,
                status TEXT NOT NULL, origin TEXT NOT NULL, created_at TEXT NOT NULL
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL,
                sequence INTEGER NOT NULL, data TEXT NOT NULL,
                UNIQUE (run_id, sequence),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )""")

    def create_run(self, run: Run) -> Run:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?)",
                (run.id, run.task, run.status.value, run.origin, run.created_at.isoformat()),
            )
        return run

    def get_run(self, run_id: str) -> Run | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT id, task, status, origin, created_at FROM runs WHERE id=?",
                (run_id,),
            ).fetchone()
        return Run.model_validate(dict(zip(("id", "task", "status", "origin", "created_at"), row))) if row else None

    def list_runs(self) -> list[Run]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT id, task, status, origin, created_at FROM runs ORDER BY created_at DESC LIMIT 100"
            ).fetchall()
        return [Run.model_validate(dict(zip(("id", "task", "status", "origin", "created_at"), row))) for row in rows]

    def set_status(self, run_id: str, status: RunStatus) -> None:
        with self.connection() as conn:
            conn.execute("UPDATE runs SET status=? WHERE id=?", (status.value, run_id))

    def append(self, event: Event) -> Event:
        with self.connection() as conn:
            if not conn.execute("SELECT 1 FROM runs WHERE id=?", (event.run_id,)).fetchone():
                raise ValueError("Run not found")
            conn.execute(
                "INSERT INTO events (event_id, run_id, sequence, data) VALUES (?, ?, ?, ?)",
                (event.event_id, event.run_id, event.sequence, event.model_dump_json()),
            )
        return event

    def events(self, run_id: str, after: int = 0) -> list[Event]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT data FROM events WHERE run_id=? AND sequence>? ORDER BY sequence",
                (run_id, after),
            ).fetchall()
        return [Event.model_validate_json(row[0]) for row in rows]
