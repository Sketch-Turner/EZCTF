import asyncio

from app.database import initialize_database, list_jobs, save_workflow
from app.engine.executor import Executor
from app.models.event import Event
from app.models.workflow import Workflow, WorkflowModule
from app.modules.registry import registry


async def wait_for_jobs(workflow_id: str, expected: int, timeout: float = 5) -> list:
    """Wait for a workflow's jobs to finish.

    Inputs:
        workflow_id: Workflow ID to monitor.
        expected: Expected number of jobs.
        timeout: Maximum wait time in seconds.

    Outputs:
        Persisted workflow jobs.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout

    while loop.time() < deadline:
        jobs = list_jobs(workflow_id=workflow_id)

        if len(jobs) >= expected and all(
            job.status in {"completed", "failed", "cancelled"}
            for job in jobs
        ):
            return jobs

        await asyncio.sleep(0.05)

    jobs = list_jobs(workflow_id=workflow_id)
    details = [(job.module, job.status, job.error) for job in jobs]
    raise TimeoutError(f"Workflow {workflow_id} did not finish. Jobs: {details}")


async def test_enabled_subscriber():
    """Verify enabled subscribers receive workflow events."""
    workflow = Workflow(
        name="Enabled subscriber test",
        status="running",
        modules=[
            WorkflowModule(module_identifier="ping", start=True),
            WorkflowModule(module_identifier="host_info", subscriptions=["ping.host.reachable"])
        ]
    )
    save_workflow(workflow)

    executor = Executor(registry)
    await executor.scheduler.start(executor._dispatch)

    try:
        await executor.start("ping", {}, {"host": "127.0.0.1"}, workflow_id=workflow.workflow_id)

        jobs = await wait_for_jobs(workflow.workflow_id, 2)

        assert {job.module for job in jobs} == {"ping", "host_info"}
        assert all(job.status == "completed" for job in jobs)
        assert all(job.workflow_id == workflow.workflow_id for job in jobs)

    finally:
        await executor.scheduler.stop()


async def test_disabled_subscriber():
    """Verify disabled subscribers do not receive workflow events."""
    workflow = Workflow(
        name="Disabled subscriber test",
        status="running",
        modules=[
            WorkflowModule(module_identifier="ping", start=True),
            WorkflowModule(module_identifier="host_info", enabled=False, subscriptions=["ping.host.reachable"])
        ]
    )
    save_workflow(workflow)

    executor = Executor(registry)
    await executor.scheduler.start(executor._dispatch)

    try:
        await executor.start("ping", {}, {"host": "127.0.0.1"}, workflow_id=workflow.workflow_id)

        jobs = await wait_for_jobs(workflow.workflow_id, 1)

        assert len(jobs) == 1
        assert jobs[0].module == "ping"
        assert jobs[0].status == "completed"

    finally:
        await executor.scheduler.stop()


async def test_stopped_workflow():
    """Verify stopped workflows do not dispatch events."""
    workflow = Workflow(
        name="Stopped workflow test",
        status="stopped",
        modules=[
            WorkflowModule(module_identifier="ping", start=True),
            WorkflowModule(module_identifier="host_info", subscriptions=["ping.host.reachable"])
        ]
    )
    save_workflow(workflow)

    executor = Executor(registry)

    event = Event(
        workflow_id=workflow.workflow_id,
        job_id="test-source",
        source_module="ping",
        event_type="host.reachable",
        payload={"address": "127.0.0.1"}
    )

    await executor.dispatcher.publish(event)

    jobs = list_jobs(workflow_id=workflow.workflow_id)
    assert jobs == []


async def test_duplicate_event():
    """Verify duplicate events do not create duplicate subscriber jobs."""
    workflow = Workflow(
        name="Duplicate event test",
        status="running",
        modules=[
            WorkflowModule(module_identifier="host_info", subscriptions=["ping.host.reachable"])
        ]
    )
    save_workflow(workflow)

    executor = Executor(registry)
    await executor.scheduler.start(executor._dispatch)

    try:
        for _ in range(2):
            event = Event(
                workflow_id=workflow.workflow_id,
                job_id="test-source",
                source_module="ping",
                event_type="host.reachable",
                resource_type="ip",
                resource_key="127.0.0.1",
                payload={"address": "127.0.0.1"}
            )

            await executor.dispatcher.publish(event)

        jobs = list_jobs(workflow_id=workflow.workflow_id)

        assert len(jobs) == 1
        assert jobs[0].module == "host_info"

    finally:
        await executor.scheduler.stop()


async def main():
    initialize_database()

    await test_enabled_subscriber()
    print("Enabled subscriber test passed")

    await test_disabled_subscriber()
    print("Disabled subscriber test passed")

    await test_stopped_workflow()
    print("Stopped workflow test passed")

    await test_duplicate_event()
    print("Duplicate event test passed")

if __name__ == "__main__":
    asyncio.run(main())