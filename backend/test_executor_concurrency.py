
import asyncio

from pydantic import BaseModel

from app.database import save_workflow
from app.engine.context import JobContext
from app.engine.executor import Executor
from app.models.workflow import Workflow, WorkflowModule
from app.modules.base import Module
from app.modules.registry import ModuleRegistry


class TestConfig(BaseModel):
    pass


class TestInput(BaseModel):
    pass


class TestOutput(BaseModel):
    success: bool


class BlockingModule(Module):
    name = "BlockingTest"
    identifier = "blocking_test"
    description = "Module for testing workflow concurrency"
    version = "1.0.0"
    config_schema = TestConfig
    input_schema = TestInput
    output_schema = TestOutput

    started = asyncio.Queue()
    releases = {}

    async def execute(self, context: JobContext, config: BaseModel, inputs: BaseModel) -> BaseModel:
        job_id = context.job_id
        self.releases[job_id] = asyncio.Event()
        await self.started.put(job_id)
        await self.releases[job_id].wait()
        return TestOutput(success=True)


async def test_executor_workflow_concurrency():
    """Test Executor enforcement of workflow concurrency limits.

    Inputs:
        None

    Returns:
        None
    """
    registry = ModuleRegistry()
    registry.register(BlockingModule)
    module = registry.create("blocking_test")

    executor = Executor(registry)

    workflow = Workflow(
        workflow_id="test-executor-concurrency",
        name="Executor Concurrency Test",
        status="running",
        max_concurrent_jobs=1,
        modules=[WorkflowModule(module_identifier=module.identifier)]
    )
    save_workflow(workflow)

    await executor.scheduler.start(executor._dispatch)

    try:
        jobs = [
            await executor.start(module.identifier, {}, {}, workflow_id=workflow.workflow_id)
            for _ in range(3)
        ]

        first = await asyncio.wait_for(module.started.get(), timeout=2)
        assert first == jobs[0].job_id

        assert module.started.empty()

        module.releases[first].set()

        second = await asyncio.wait_for(module.started.get(), timeout=2)
        assert second == jobs[1].job_id

        module.releases[second].set()

        third = await asyncio.wait_for(module.started.get(), timeout=2)
        assert third == jobs[2].job_id

        module.releases[third].set()

        await asyncio.wait_for(executor.scheduler.queue.join(), timeout=5)

        print("Executor workflow concurrency test passed")

    finally:
        for release in module.releases.values():
            release.set()

        await executor.scheduler.stop()


if __name__ == "__main__":
    asyncio.run(test_executor_workflow_concurrency())
