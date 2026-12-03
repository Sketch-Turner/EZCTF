
import asyncio
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class ProcessResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str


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

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd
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

        try:
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=2)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
            raise
        finally:
            await asyncio.gather(*readers)

        return ProcessResult(
            command=command,
            returncode=process.returncode,
            stdout="".join(stdout),
            stderr="".join(stderr)
        )
