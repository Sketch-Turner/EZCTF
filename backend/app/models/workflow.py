from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, Field


class WorkflowModule(BaseModel):
    module_identifier: str
    enabled: bool = True
    start: bool = False
    config: dict = Field(default_factory=dict)
    subscriptions: list[str] = Field(default_factory=list)


class Workflow(BaseModel):
    workflow_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    description: str = ""
    status: Literal["stopped", "running"] = "stopped"
    modules: list[WorkflowModule] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    max_jobs: int = Field(default=500, ge=1)
    max_concurrent_jobs: int = Field(default=2, ge=1)
    max_event_depth: int = Field(default=10, ge=0)