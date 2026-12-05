from app.database import get_workflow, save_workflow
from app.models.workflow import Workflow


def test_workflow_concurrency_persistence():
    """Test persistence of workflow concurrency limits.

    Inputs:
        None

    Returns:
        None
    """
    workflow = Workflow(
        workflow_id="test-workflow-concurrency",
        name="Concurrency Test",
        max_concurrent_jobs=3
    )

    save_workflow(workflow)

    persisted = get_workflow(workflow.workflow_id)

    assert persisted is not None
    assert persisted.max_concurrent_jobs == 3

    print("Workflow concurrency persistence test passed")


if __name__ == "__main__":
    test_workflow_concurrency_persistence()
