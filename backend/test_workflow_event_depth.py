
import asyncio
from uuid import uuid4

from app.database import list_jobs, save_workflow, list_events
from app.engine.executor import Executor
from app.models.event import Event
from app.models.workflow import Workflow, WorkflowModule
from app.modules.registry import registry


async def test_workflow_event_depth():
    executor = Executor(registry)

    workflow = Workflow(
        name="Event Depth Test",
        status="running",
        max_event_depth=1,
        modules=[
            WorkflowModule(
                module_identifier="host_info",
                subscriptions=["ping.host.reachable"]
            )
        ]
    )
    save_workflow(workflow)

    await executor.scheduler.start(executor._dispatch)

    try:
        event = Event(
            workflow_id=workflow.workflow_id,
            job_id=str(uuid4()),
            source_module="ping",
            event_type="host.reachable",
            payload={"address": "127.0.0.1"},
            event_depth=0
        )

        await executor.dispatcher.dispatch(event)
        print("Events:", [(e.event_type, e.payload) for e in list_events(workflow_id=workflow.workflow_id)])
        print("Jobs:", [(j.module, j.status, j.error) for j in list_jobs(workflow_id=workflow.workflow_id)])

        jobs = list_jobs(workflow_id=workflow.workflow_id)

        assert len(jobs) == 1
        assert jobs[0].module == "host_info"
        assert jobs[0].event_depth == 1

        rejected_event = Event(
            workflow_id=workflow.workflow_id,
            job_id=str(uuid4()),
            source_module="host_info",
            event_type="host.reachable",
            payload={"address": "127.0.0.2"},
            event_depth=1
        )

        await executor.dispatcher.dispatch(rejected_event)

        jobs = list_jobs(workflow_id=workflow.workflow_id)

        assert len(jobs) == 1
        assert all(job.event_depth <= workflow.max_event_depth for job in jobs)

        await executor.scheduler.queue.join()

        print("Workflow event depth test passed")

    finally:
        await executor.scheduler.stop()


if __name__ == "__main__":
    asyncio.run(test_workflow_event_depth())
