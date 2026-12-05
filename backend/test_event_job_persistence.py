from datetime import datetime, timezone
from uuid import uuid4

from app.database import (
    count_jobs,
    get_event_dispatch,
    get_job,
    save_event_job,
)
from app.models.task import Task


def create_test_job(workflow_id: str, job_id: str | None = None) -> Task:
    """Create a queued test job.

    Inputs:
        workflow_id: Workflow associated with the job
        job_id: Optional job identifier

    Returns:
        Task: Test job
    """
    return Task(
        job_id=job_id or str(uuid4()),
        workflow_id=workflow_id,
        module="Ping",
        status="queued",
        config={"count": 1},
        inputs={"host": "127.0.0.1"},
        created_at=datetime.now(timezone.utc)
    )


def test_event_job_persistence():
    workflow_id = str(uuid4())
    event_id = str(uuid4())
    module_name = "Ping"
    resource_type = "ip"
    resource_key = "127.0.0.1"

    # First delivery creates a job.
    job = create_test_job(workflow_id)

    created = save_event_job(
        job,
        event_id,
        module_name,
        resource_type,
        resource_key
    )

    assert created
    assert get_job(job.job_id) is not None
    assert count_jobs(workflow_id) == 1

    dispatch = get_event_dispatch(event_id, module_name)

    assert dispatch is not None
    assert dispatch["status"] == "queued"
    assert dispatch["job_id"] == job.job_id

    # Duplicate delivery must not create another job.
    duplicate_job = create_test_job(workflow_id)

    created = save_event_job(
        duplicate_job,
        event_id,
        module_name,
        resource_type,
        resource_key
    )

    assert not created
    assert get_job(duplicate_job.job_id) is None
    assert count_jobs(workflow_id) == 1

    # A different event for the same resource must be deduplicated.
    second_event_id = str(uuid4())
    second_job = create_test_job(workflow_id)

    created = save_event_job(
        second_job,
        second_event_id,
        module_name,
        resource_type,
        resource_key
    )

    assert not created
    assert get_job(second_job.job_id) is None
    assert count_jobs(workflow_id) == 1

    second_dispatch = get_event_dispatch(second_event_id, module_name)

    assert second_dispatch is not None
    assert second_dispatch["status"] == "completed"
    assert second_dispatch["error"] == "Resource already claimed"

    print("Event job persistence test passed")


if __name__ == "__main__":
    test_event_job_persistence()