
from uuid import uuid4

from app.database import save_event, get_event, list_events
from app.models.event import Event


def test_event_persistence():
    job_id = str(uuid4())
    workflow_id = str(uuid4())

    event = Event(
        workflow_id=workflow_id,
        job_id=job_id,
        source_module="nmap",
        event_type="host.discovered",
        payload={"address": "10.0.0.5"}
    )

    save_event(event)

    retrieved = get_event(event.event_id)

    assert retrieved == event

    assert list_events(job_id=job_id) == [event]
    assert list_events(workflow_id=workflow_id) == [event]
    assert list_events(job_id=str(uuid4())) == []
    assert list_events(workflow_id=str(uuid4())) == []

    print("Event persistence test passed")


if __name__ == "__main__":
    test_event_persistence()
