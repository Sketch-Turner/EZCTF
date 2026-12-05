from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field


class Event(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    workflow_id: str | None = None
    job_id: str
    source_module: str
    event_type: str
    payload: dict
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resource_type: str | None = None
    resource_key: str | None = None
    event_depth: int = Field(default=0, ge=0)