import asyncio

from app.database import get_job, list_jobs, get_event, list_events, count_jobs
from app.engine.executor import Executor
from app.models.workflow import Workflow, WorkflowModule
from app.modules.registry import registry


async def test_workflow_job_association():
    executor = Executor(registry)

    print("Registered modules:")
    for module in registry.list():
        print(module)

    workflow_id = "test-workflow-001"
    workflow = Workflow(
        workflow_id=workflow_id,
        status="running",
        name="Workflow Job Test",
        modules=[
            WorkflowModule(module_name="ping", start=True),
            WorkflowModule(module_name="host_info")
        ]
    )

    from app.database import save_workflow
    save_workflow(workflow)

    await executor.scheduler.start(executor._dispatch)
    job = await executor.start(
        "Ping",
        {"count": 1},
        {"host": "127.0.0.11"},
        workflow_id=workflow_id
    )

    assert job.workflow_id == workflow_id

    persisted_job = get_job(job.job_id)
    assert persisted_job.workflow_id == workflow_id

    filtered_jobs = list_jobs(workflow_id=workflow_id)
    assert any(item.job_id == job.job_id for item in filtered_jobs)

    try:
        await executor.scheduler.queue.join()
    finally:
        await executor.scheduler.stop()

    events = list_events(job_id=job.job_id)

    assert events
    assert all(event.workflow_id == workflow_id for event in events)

    for event in events:
        persisted_event = get_event(event.event_id)
        assert persisted_event.workflow_id == workflow_id

    subscriber_jobs = [
        item for item in list_jobs(workflow_id=workflow_id)
        if item.job_id != job.job_id
    ]

    print("Published events:")
    for event in events:
        print(event.event_type, event.payload)

    print("Workflow modules:")
    print(workflow.modules)

    print("Jobs:")
    for item in list_jobs(workflow_id=workflow_id):
        print(item.module, item.status, item.error)

    assert subscriber_jobs
    assert all(item.workflow_id == workflow_id for item in subscriber_jobs)

    assert count_jobs(workflow.workflow_id) == 2

    print("Workflow job association test passed")


if __name__ == "__main__":
    asyncio.run(test_workflow_job_association())
