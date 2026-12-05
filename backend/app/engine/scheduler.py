
import asyncio
from collections import deque
from collections.abc import Awaitable, Callable


class JobScheduler:
    def __init__(self, max_workers: int = 5, get_group: Callable[[str], tuple[str, int] | None] | None = None):
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")

        self.max_workers = max_workers
        self.get_group = get_group
        self.queue = asyncio.Queue()
        self._deferred = deque()
        self._workers = []
        self._handler = None
        self._condition = asyncio.Condition()
        self._active_groups = {}
        self._stopping = False

    async def start(self, handler: Callable[[str], Awaitable[None]]) -> None:
        """Start scheduler workers.

        Inputs:
            handler: Async function that dispatches a job
        """
        if self._workers:
            raise RuntimeError("Scheduler is already running")

        self._handler = handler
        self._stopping = False
        self._workers = [
            asyncio.create_task(self._run())
            for _ in range(self.max_workers)
        ]

    async def submit(self, job_id: str) -> None:
        """Add a job to the execution queue.

        Inputs:
            job_id: Job identifier
        """
        if not self._workers or self._stopping:
            raise RuntimeError("Scheduler is not running")

        await self.queue.put(job_id)

        async with self._condition:
            self._condition.notify_all()

    async def stop(self) -> None:
        """Stop workers after processing queued jobs."""
        if not self._workers:
            return

        self._stopping = True

        async with self._condition:
            self._condition.notify_all()

        await asyncio.gather(*self._workers)
        self._workers = []

    def _get_group(self, job_id: str) -> tuple[str, int] | None:
        if self.get_group is None:
            return None

        return self.get_group(job_id)

    def _reserve(self, job_id: str) -> tuple[str, int] | None | bool:
        group = self._get_group(job_id)

        if group is None:
            return None

        workflow_id, limit = group

        if self._active_groups.get(workflow_id, 0) >= limit:
            return False

        self._active_groups[workflow_id] = self._active_groups.get(workflow_id, 0) + 1
        return group

    async def _next_job(self) -> tuple[str, tuple[str, int] | None] | None:
        async with self._condition:
            while True:
                for _ in range(len(self._deferred)):
                    job_id = self._deferred.popleft()
                    group = self._reserve(job_id)

                    if group is not False:
                        return job_id, group

                    self._deferred.append(job_id)

                while True:
                    try:
                        job_id = self.queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break

                    group = self._reserve(job_id)

                    if group is not False:
                        return job_id, group

                    self._deferred.append(job_id)

                if self._stopping and not self._deferred:
                    return None

                await self._condition.wait()

    async def _run(self) -> None:
        """Process eligible queued jobs."""
        while True:
            result = await self._next_job()

            if result is None:
                return

            job_id, group = result

            try:
                await self._handler(job_id)
            except Exception as exc:
                print(f"Error dispatching job {job_id}: {exc}")
            finally:
                async with self._condition:
                    if group is not None:
                        workflow_id = group[0]
                        self._active_groups[workflow_id] -= 1

                        if self._active_groups[workflow_id] == 0:
                            del self._active_groups[workflow_id]

                    self.queue.task_done()
                    self._condition.notify_all()
