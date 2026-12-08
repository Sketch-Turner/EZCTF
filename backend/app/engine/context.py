
from collections.abc import Callable, Awaitable
import asyncio

from app.engine.process import SubprocessManager
from app.models.event import Event
from app.engine.resource_manager import normalize_resource


class JobContext:
    def __init__(self, job_id: str, module_name: str, module_identifier: str, workflow_id: str | None, event_depth: int, log_callback: Callable[[str, str], None], progress_callback: Callable[[int, int | None], None], output_callback: Callable[[dict], None], event_callback: Callable[[Event], Awaitable[None]]):
        self.job_id = job_id
        self.module_name = module_name
        self.module_identifier = module_identifier
        self.workflow_id = workflow_id
        self.event_depth = event_depth
        self._log_callback = log_callback
        self._progress_callback = progress_callback
        self._output_callback = output_callback
        self.process = SubprocessManager()
        self._event_callback = event_callback
        

    def log(self, message: str, level: str = "INFO") -> None:
        """Record an job log.

        Inputs:
            message: Log message
            level: Log severity

        Returns:
            None
        """
        self._log_callback(message, level)

    def progress(self, current: int, total: int | None = None) -> None:
        """Report job progress.

        Inputs:
            current: Completed work units
            total: Total work units, if known

        Returns:
            None
        """
        if current < 0 or (total is not None and (total < 0 or current > total)):
            raise ValueError("Invalid progress values")

        self._progress_callback(current, total)

    def update_output(self, output: dict) -> None:
        """Persist intermediate job output.

        Inputs:
            output: Current output snapshot

        Returns:
            None
        """
        self._output_callback(output)

    async def check_cancelled(self) -> None:
        """Raise CancelledError if job has been cancelled.

        Returns:
            None
        """
        task = asyncio.current_task()

        if task and task.cancelling():
            raise asyncio.CancelledError


    async def publish_event(
        self,
        event_type: str,
        payload: dict,
        resource_type: str | None = None,
        resource_key: str | None = None
    ) -> Event:
        """Publish an event, optionally associated with a normalized resource.

        Inputs:
            event_type: Event type.
            payload: Event data.
            resource_type: Type of associated resource.
            resource_key: Resource identifier.

        Outputs:
            Published event.
        """
        if (resource_type is None) != (resource_key is None):
            raise ValueError("resource_type and resource_key must be provided together")

        if resource_type is not None:
            resource_key = normalize_resource(resource_type, resource_key)

        event = Event(
            workflow_id=self.workflow_id,
            job_id=self.job_id,
            source_module=self.module_identifier,
            event_type=event_type,
            payload=payload,
            resource_type=resource_type,
            resource_key=resource_key,
            event_depth=self.event_depth
        )

        await self._event_callback(event)
        return event
