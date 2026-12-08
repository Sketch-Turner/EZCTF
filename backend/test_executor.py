import asyncio

from app.engine.executor import Executor
from app.modules.registry import registry


async def main():
    executor = Executor(registry)

    await executor.scheduler.start(executor._dispatch)

    try:
        job = await executor.start(
            module_identifier="ping",
            config={"count": 2, "timeout": 2},
            inputs={"host": "127.0.0.1"}
        )

        await executor.scheduler.queue.join()

        job = executor.get(job.job_id)

        assert job.status == "completed", job.error
        assert job.output is not None

        print("Job execution test passed")

    finally:
        await executor.scheduler.stop()


if __name__ == "__main__":
    asyncio.run(main())