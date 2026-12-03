
import asyncio
import os
import signal
import subprocess
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class ProcessResult:
    command: list[str]
    returncode: int | None
    stdout: str
    stderr: str


class ProcessTimeoutError(TimeoutError):
    def __init__(self, result: ProcessResult):
        self.result = result
        super().__init__("Process timed out")


class ProcessCancelledError(asyncio.CancelledError):
    def __init__(self, result: ProcessResult):
        self.result = result
        super().__init__("Process cancelled")


class SubprocessManager:
    async def run(self, command: list[str], timeout: float | None = None, cwd: str | None = None, on_stdout: Callable[[str], None] | None = None, on_stderr: Callable[[str], None] | None = None) -> ProcessResult:
        """Run a subprocess and capture its output.

        Inputs:
            command: Command and arguments
            timeout: Maximum runtime in seconds
            cwd: Working directory
            on_stdout: Callback for stdout lines
            on_stderr: Callback for stderr lines

        Returns:
            ProcessResult: Exit code and captured output
        """
        if not command:
            raise ValueError("Command cannot be empty")

        process_options = {}

        if os.name == "nt":
            process_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            process_options["start_new_session"] = True

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
            **process_options
        )

        stdout = []
        stderr = []

        async def read_stream(stream, output, callback):
            while line := await stream.readline():
                text = line.decode(errors="replace")
                output.append(text)
                if callback:
                    callback(text.rstrip("\r\n"))

        readers = [
            asyncio.create_task(read_stream(process.stdout, stdout, on_stdout)),
            asyncio.create_task(read_stream(process.stderr, stderr, on_stderr))
        ]

        async def collect_result() -> ProcessResult:
            await asyncio.gather(*readers)
            return ProcessResult(
                command=command,
                returncode=process.returncode,
                stdout="".join(stdout),
                stderr="".join(stderr)
            )

        try:
            print(f"(SubprocessManager.run) Process timeout: {timeout!r}")
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            await self._terminate(process)
            result = await collect_result()
            raise ProcessTimeoutError(result) from exc
        except asyncio.CancelledError as exc:
            await self._terminate(process)
            result = await collect_result()
            raise ProcessCancelledError(result) from exc

        return await collect_result()

    async def _terminate(self, process: asyncio.subprocess.Process) -> None:
        """Terminate a process and its child processes.

        Inputs:
            process: Running subprocess

        Returns:
            None
        """
        if process.returncode is not None:
            return

        if os.name == "nt":
            killer = await asyncio.create_subprocess_exec(
                "taskkill",
                "/PID", str(process.pid),
                "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL
            )
            await killer.wait()

            if process.returncode is None:
                process.kill()
                await process.wait()

        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

            try:
                await asyncio.wait_for(process.wait(), timeout=2)
            except asyncio.TimeoutError:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

                await process.wait()
