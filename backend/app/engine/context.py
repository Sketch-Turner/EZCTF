
from collections.abc import Callable
import asyncio


class ExecutionContext:
    def __init__(self, execution_id: str, module_name: str, log_callback: Callable[[str, str], None], progress_callback: Callable[[int, int | None], None]):
        self.execution_id = execution_id
        self.module_name = module_name
        self._log_callback = log_callback
        self._progress_callback = progress_callback

    def log(self, message: str, level: str = "INFO") -> None:
        """Record an execution log.

        Inputs:
            message: Log message
            level: Log severity

        Returns:
            None
        """
        self._log_callback(message, level)

    def progress(self, current: int, total: int | None = None) -> None:
        """Report execution progress.

        Inputs:
            current: Completed work units
            total: Total work units, if known

        Returns:
            None
        """
        if current < 0 or (total is not None and (total < 0 or current > total)):
            raise ValueError("Invalid progress values")

        self._progress_callback(current, total)

    async def check_cancelled(self) -> None:
        """Raise CancelledError if execution has been cancelled.

        Returns:
            None
        """
        task = asyncio.current_task()

        if task and task.cancelling():
            raise asyncio.CancelledError
