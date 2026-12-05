
from datetime import datetime, timezone
from uuid import uuid4

from app.database import get_job, save_job
from app.models.task import Task


def test_job_config_input_persistence():
    """Test persistence of job configuration and inputs.

    Inputs:
        None

    Returns:
        None
    """
    job = Task(
        job_id=str(uuid4()),
        module="Ping",
        status="queued",
        config={"count": 5, "timeout": 3.0},
        inputs={"host": "192.168.1.10"},
        created_at=datetime.now(timezone.utc)
    )

    save_job(job)

    persisted = get_job(job.job_id)

    assert persisted is not None
    assert persisted.config == job.config
    assert persisted.inputs == job.inputs

    print("Job configuration and input persistence test passed")


if __name__ == "__main__":
    test_job_config_input_persistence()
