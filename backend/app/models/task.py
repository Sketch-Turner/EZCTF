from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Task(BaseModel):
    job_id: str
    workflow_id: str | None = None
    module: str
    subscriptions: list[str] = Field(default_factory=list)
    status: Literal["pending", "queued", "running", "completed", "failed", "cancelled"] = "pending"
    config: dict = Field(default_factory=dict)
    inputs: dict = Field(default_factory=dict)
    output: dict | None = None
    error: str | None = None
    progress_current: int = 0
    progress_total: int | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    event_depth: int = Field(default=0, ge=0)