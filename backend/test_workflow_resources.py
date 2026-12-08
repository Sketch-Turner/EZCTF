from app.database import initialize_database, claim_resource
from app.models.resource import WorkflowResource


def test_workflow_resources():
    """Test workflow-scoped resource deduplication."""
    initialize_database()

    resource = WorkflowResource(
        workflow_id="workflow-1",
        module_identifier="nmap",
        resource_key="192.168.1.10"
    )

    assert claim_resource(resource)
    assert not claim_resource(resource)

    assert claim_resource(
        WorkflowResource(
            workflow_id="workflow-1",
            module_identifier="http",
            resource_key="192.168.1.10"
        )
    )

    assert claim_resource(
        WorkflowResource(
            workflow_id="workflow-2",
            module_identifier="nmap",
            resource_key="192.168.1.10"
        )
    )


if __name__ == "__main__":
    test_workflow_resources()
    print("Workflow resource tests passed")