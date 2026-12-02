
import asyncio
import logging
from collections.abc import Awaitable, Callable


class JobScheduler:
    def __init__(self, max_workers: int = 5):
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")

        self.max_workers = max_workers
        self.queue = asyncio.Queue()
        self._workers = []
        self._handler = None

    async def start(self, handler: Callable[[str], Awaitable[None]]) -> None:
        """Start scheduler workers.

        Inputs:
            handler: Async function that dispatches a job
        Returns:
            None
        """
        if self._workers:
            raise RuntimeError("Scheduler is already running")

        self._handler = handler
        self._workers = [
            asyncio.create_task(self._run())
            for _ in range(self.max_workers)
        ]

    async def submit(self, job_id: str) -> None:
        """Add a job to the execution queue.

        Inputs:
            job_id: Job identifier
        Returns:
            None
        """
        if not self._workers:
            raise RuntimeError("Scheduler is not running")

        await self.queue.put(job_id)

    async def stop(self) -> None:
        """Stop workers after processing queued jobs.

        Returns:
            None
        """
        if not self._workers:
            return

        for _ in self._workers:
            await self.queue.put(None)

        await asyncio.gather(*self._workers)
        self._workers = []

    async def _run(self) -> None:
        """Process queued jobs.

        Returns:
            None
        """
        while True:
            job_id = await self.queue.get()

            try:
                if job_id is None:
                    return

                await self._handler(job_id)
            except Exception:
                logging.exception("Error dispatching job %s", job_id)
            finally:
                self.queue.task_done()
