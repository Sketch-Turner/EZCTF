import asyncio

from app.database import save_workflow, count_jobs
from app.engine.executor import Executor
from app.models.workflow import Workflow, WorkflowModule
from app.modules.registry import registry


async def test_workflow_job_limit():
    executor = Executor(registry)

    workflow = Workflow(
        name="Job Limit Test",
        max_jobs=1,
        modules=[
            WorkflowModule(module_identifier="ping", start=True)
        ]
    )
    save_workflow(workflow)

    await executor.scheduler.start(executor._dispatch)

    try:
        job = await executor.start(
            "ping",
            {"count": 1},
            {"host": "127.0.0.1"},
            workflow_id=workflow.workflow_id
        )

        assert job.workflow_id == workflow.workflow_id
        assert count_jobs(workflow.workflow_id) == 1

        try:
            await executor.start(
                "ping",
                {"count": 1},
                {"host": "127.0.0.1"},
                workflow_id=workflow.workflow_id
            )
            assert False, "Expected workflow job limit error"
        except ValueError as exc:
            assert "job limit reached" in str(exc)

        assert count_jobs(workflow.workflow_id) == 1

        await executor.scheduler.queue.join()

        print("Workflow job limit test passed")

    finally:
        await executor.scheduler.stop()


if __name__ == "__main__":
    asyncio.run(test_workflow_job_limit())
