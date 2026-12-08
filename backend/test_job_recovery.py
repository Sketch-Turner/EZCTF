import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel

from app.database import get_job, initialize_database, save_job
from app.engine.context import JobContext
from app.engine.executor import Executor
from app.models.task import Task
from app.modules.base import Module
from app.modules.registry import ModuleRegistry


class TestConfig(BaseModel):
    pass


class TestInput(BaseModel):
    pass


class TestOutput(BaseModel):
    success: bool


class RecoveryTestModule(Module):
    name = "RecoveryTest"
    identifier = "recovery_test"
    description = "Module for testing job recovery"
    version = "1.0.0"
    config_schema = TestConfig
    input_schema = TestInput
    output_schema = TestOutput

    async def execute(self, context: JobContext, config: TestConfig, inputs: TestInput) -> TestOutput:
        return TestOutput(success=True)


async def test_job_recovery():
    """Test recovery and execution of a queued job.

    Inputs:
        None

    Returns:
        None
    """
    initialize_database()

    registry = ModuleRegistry()
    registry.register(RecoveryTestModule)

    job = Task(
        job_id=str(uuid4()),
        module="recovery_test",
        status="queued",
        config={},
        inputs={},
        created_at=datetime.now(timezone.utc)
    )

    save_job(job)

    executor = Executor(registry)
    await executor.scheduler.start(executor._dispatch)

    await executor.recover()
    await executor.scheduler.queue.join()

    recovered = get_job(job.job_id)

    assert recovered is not None
    assert recovered.status == "completed"
    assert recovered.output == {"success": True}
    assert recovered.error is None

    print("Job recovery test passed")


if __name__ == "__main__":
    asyncio.run(test_job_recovery())