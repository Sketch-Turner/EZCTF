
import asyncio
import logging
from collections.abc import Awaitable, Callable


class JobScheduler:
    def __init__(self):
        self.queue = asyncio.Queue()
        self._worker = None
        self._handler = None

    async def start(self, handler: Callable[[str], Awaitable[None]]) -> None:
        """Start the scheduler worker.

        Inputs:
            handler: Async function that dispatches a job
        Returns:
            None
        """
        if self._worker is not None:
            raise RuntimeError("Scheduler is already running")

        self._handler = handler
        self._worker = asyncio.create_task(self._run())

    async def submit(self, job_id: str) -> None:
        """Add a job to the execution queue.

        Inputs:
            job_id: Job identifier
        Returns:
            None
        """
        if self._worker is None:
            raise RuntimeError("Scheduler is not running")

        await self.queue.put(job_id)

    async def stop(self) -> None:
        """Stop the scheduler after processing queued jobs.

        Returns:
            None
        """
        if self._worker is None:
            return

        await self.queue.put(None)
        await self._worker
        self._worker = None

    async def _run(self) -> None:
        """Process queued jobs sequentially.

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
