class ExecutionContext:
    def __init__(self, execution_id: str, module_name: str):
        self.execution_id = execution_id
        self.module_name = module_name

    def log(self, message: str, level: str = "INFO") -> None:
        """Log a message.

        Inputs:
            message: Log message
            level: Log severity

        Returns:
            None
        """
        print(f"[{level}] [{self.execution_id}] [{self.module_name}] {message}")

    def progress(self, current: int, total: int) -> None:
        """Report execution progress.

        Inputs:
            current: Current progress
            total: Total work units

        Returns:
            None
        """
        self.log(f"Progress: {current}/{total}")

    async def check_cancelled(self) -> None:
        """Check whether execution has been cancelled.

        Inputs:
            None

        Returns:
            None
        """
        return