from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Task(BaseModel):
    execution_id: str
    module: str
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    output: dict | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None