
import asyncio

from app.engine.scheduler import JobScheduler


async def test_workflow_concurrency():
    """Test per-workflow concurrency limits and scheduler fairness.

    Inputs:
        None

    Returns:
        None
    """
    groups = {
        "A1": ("workflow-a", 1),
        "A2": ("workflow-a", 1),
        "B1": ("workflow-b", 2),
    }

    started = asyncio.Queue()
    releases = {job_id: asyncio.Event() for job_id in groups}

    def get_group(job_id: str) -> tuple[str, int]:
        return groups[job_id]

    async def handler(job_id: str) -> None:
        await started.put(job_id)
        await releases[job_id].wait()

    scheduler = JobScheduler(max_workers=2, get_group=get_group)
    await scheduler.start(handler)

    try:
        await scheduler.submit("A1")
        await scheduler.submit("A2")
        await scheduler.submit("B1")

        first = await asyncio.wait_for(started.get(), timeout=2)
        second = await asyncio.wait_for(started.get(), timeout=2)

        assert {first, second} == {"A1", "B1"}, (
            f"Expected A1 and B1 to start, got {first} and {second}"
        )

        releases["A1"].set()

        third = await asyncio.wait_for(started.get(), timeout=2)
        assert third == "A2", f"Expected A2 to start, got {third}"

        print("Per-workflow concurrency test passed")

    finally:
        for release in releases.values():
            release.set()

        await asyncio.wait_for(scheduler.queue.join(), timeout=5)
        await scheduler.stop()


if __name__ == "__main__":
    asyncio.run(test_workflow_concurrency())
