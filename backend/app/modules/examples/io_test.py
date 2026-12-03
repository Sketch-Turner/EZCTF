
import asyncio
import sys
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.engine.context import JobContext
from app.modules.base import Module
from app.engine.process import ProcessTimeoutError
from app.engine.process import ProcessCancelledError


class IOTestConfig(BaseModel):
    timeout: float = Field(default=2.0, ge=-1)
    output_lines: int = Field(default=1000, ge=1, le=10000)

    @field_validator("timeout")
    @classmethod
    def validate_timeout(cls, value: float) -> float:
        if -1 < value <= 0:
            raise ValueError("Timeout must be -1 or greater than 0")
        return value


class IOTestInput(BaseModel):
    scenario: Literal["streams", "timeout", "nonzero", "large_output", "process_tree", "cancel"] = "streams"
    message: str = "IO test"


class IOTestOutput(BaseModel):
    stdout: str
    stderr: str
    returncode: int | None
    timed_out: bool = False


class IOTest(Module):
    name = "io_test"
    description = "Test subprocess execution and I/O handling"
    version = "1.0.0"
    config_schema = IOTestConfig
    input_schema = IOTestInput
    output_schema = IOTestOutput

    async def execute(self, context: JobContext, config: IOTestConfig, inputs: IOTestInput) -> IOTestOutput:
        """Test subprocess execution scenarios.

        Inputs:
            context: JobContext
            config: IOTestConfig
            inputs: IOTestInput

        Returns:
            IOTestOutput: Process output and exit status
        """
        stdout = []
        stderr = []

        def handle_stdout(line: str) -> None:
            stdout.append(line)
            context.log(line)
            context.update_output({
                "stdout": "\n".join(stdout) + "\n",
            })

        def handle_stderr(line: str) -> None:
            stderr.append(line)
            context.log(line, "WARNING")
            context.update_output({
                "stderr": "\n".join(stderr) + "\n",
            })

        context.log(f"Starting IO test: {inputs.scenario}")

        if inputs.scenario == "streams":
            command = [
                sys.executable, "-u", "-c",
                f"import sys; print({inputs.message!r}); print({('stderr: ' + inputs.message)!r}, file=sys.stderr)"
            ]
            on_stdout = lambda line: context.log(f"stdout: {line}")
            on_stderr = lambda line: context.log(f"stderr: {line}", "WARNING")

        elif inputs.scenario == "timeout":
            command = [
                sys.executable, "-u", "-c",
                "import time; print('Starting long process', flush=True); time.sleep(30)"
            ]
            on_stdout = None
            on_stderr = None

        elif inputs.scenario == "nonzero":
            command = [
                sys.executable, "-u", "-c",
                "import sys; print('Process output'); print('Process error', file=sys.stderr); sys.exit(7)"
            ]
            on_stdout = None
            on_stderr = None

        elif inputs.scenario == "large_output":
            command = [
                sys.executable, "-u", "-c",
                (
                    "import sys; "
                    f"[(sys.stdout.write('x' * 1024 + '\\n'), "
                    f"sys.stderr.write('y' * 1024 + '\\n')) for _ in range({config.output_lines})]"
                )
            ]
            on_stdout = None
            on_stderr = None

        elif inputs.scenario == "process_tree":
            command = [
                sys.executable,
                "-c",
                """
                import subprocess
                import sys
                import time
                import os

                child = subprocess.Popen([
                    sys.executable,
                    "-c",
                    '''
                import subprocess
                import sys
                import time
                import os

                grandchild = subprocess.Popen([
                    sys.executable,
                    "-c",
                    "import os, time; print(f'GRANDCHILD:{os.getpid()}', flush=True); time.sleep(300)"
                ])

                print(f"GRANDCHILD_PID:{grandchild.pid}", flush=True)
                print(f"CHILD:{os.getpid()}", flush=True)
                time.sleep(300)
                '''
                ])

                print(f"CHILD_PID:{child.pid}", flush=True)
                print(f"PARENT:{os.getpid()}", flush=True)
                time.sleep(300)
                """
            ]

            on_stdout = handle_stdout
            on_stderr = handle_stderr

        else:  # cancel
            command = [
                sys.executable, "-u", "-c",
                "import time; print('Waiting for cancellation', flush=True)\nwhile True:\n\ttime.sleep(300)"
            ]

            on_stdout = handle_stdout
            on_stderr = handle_stderr

        try:
            print(f"Config: {config.timeout}\nTimeout: {config.timeout if config.timeout != -1 else None}")
            result = await context.process.run(
                command,
                timeout=config.timeout if config.timeout != -1 else None,
                on_stdout=on_stdout,
                on_stderr=on_stderr
            )
        except ProcessTimeoutError as exc:
            context.log("Process timed out", "WARNING")
            return IOTestOutput(
                stdout=exc.result.stdout,
                stderr=exc.result.stderr,
                returncode=exc.result.returncode,
                timed_out=True
            )
        except ProcessCancelledError as exc:
            context.update_output({
                "stdout": exc.result.stdout,
                "stderr": exc.result.stderr,
                "returncode": exc.result.returncode
            })
            raise

        context.log(f"Process exited with code {result.returncode}")

        return IOTestOutput(
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode
        )
