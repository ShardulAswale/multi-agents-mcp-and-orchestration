"""Typed contracts for persisted run events."""
from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    run_id: str
    sequence: int = Field(ge=1)
    type: str
    timestamp: datetime = Field(default_factory=utc_now)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    span_id: str
    parent_span_id: str | None = None
    source: str
    target: str
    operation: str
    purpose: str
    status: Literal["started", "success", "failed", "waiting"]
    duration_ms: int | None = Field(default=None, ge=0)
    input_summary: str = ""
    output_summary: str = ""
    origin: Literal["demo", "actual"] = "actual"


class Run(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    task: str = Field(min_length=1, max_length=2000)
    status: RunStatus = RunStatus.CREATED
    origin: Literal["demo", "actual"] = "actual"
    created_at: datetime = Field(default_factory=utc_now)


class CreateRun(BaseModel):
    task: str = Field(min_length=1, max_length=2000)


class ProductCheckRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    product: str = Field(default="", max_length=200)
