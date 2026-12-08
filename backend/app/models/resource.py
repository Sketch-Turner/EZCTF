from datetime import datetime, timezone
from pydantic import BaseModel, Field


class WorkflowResource(BaseModel):
    workflow_id: str
    module_identifier: str
    resource_key: str
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))