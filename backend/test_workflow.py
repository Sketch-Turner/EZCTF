from uuid import uuid4

from app.database import save_workflow, get_workflow, list_workflows
from app.models.workflow import Workflow, WorkflowModule


def test_workflow_persistence():
    workflow = Workflow(
        name="Test Workflow",
        description="Workflow persistence test",
        modules=[
            WorkflowModule(module_identifier="ping", start=True, config={"count": 2}),
            WorkflowModule(
                module_identifier="host_info",
                subscriptions=["ping.host.reachable"]
            )
        ]
    )

    save_workflow(workflow)

    retrieved = get_workflow(workflow.workflow_id)

    assert retrieved == workflow
    assert retrieved.modules[0].module_identifier == "ping"
    assert retrieved.modules[0].config == {"count": 2}

    workflows = list_workflows()
    assert workflow in workflows

    assert get_workflow(str(uuid4())) is None

    workflow.name = "Updated Workflow"
    save_workflow(workflow)

    updated = get_workflow(workflow.workflow_id)
    assert updated.name == "Updated Workflow"

    print("Workflow persistence test passed")


if __name__ == "__main__":
    test_workflow_persistence()
