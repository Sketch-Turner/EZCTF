
import sys

from pydantic import BaseModel

from app.engine.context import JobContext
from app.modules.base import Module


class IOTestConfig(BaseModel):
    timeout: float = 10.0


class IOTestInput(BaseModel):
    message: str = "IO test"


class IOTestOutput(BaseModel):
    stdout: str
    stderr: str
    returncode: int


class IOTest(Module):
    name = "io_test"
    description = "Test subprocess stdout and stderr handling"
    version = "1.0.0"
    config_schema = IOTestConfig
    input_schema = IOTestInput
    output_schema = IOTestOutput

    async def execute(self, context: JobContext, config: IOTestConfig, inputs: IOTestInput) -> IOTestOutput:
        """Test subprocess input/output handling.

        Inputs:
            context: JobContext
            config: IOTestConfig
            inputs: IOTestInput

        Returns:
            IOTestOutput: Captured process output
        """
        context.log("Starting IO test")

        result = await context.process.run(
            [
                sys.executable,
                "-u",
                "-c",
                (
                    "import sys; "
                    f"print({inputs.message!r}); "
                    f"print({('stderr: ' + inputs.message)!r}, file=sys.stderr)"
                )
            ],
            timeout=config.timeout,
            on_stdout=lambda line: context.log(f"stdout: {line}"),
            on_stderr=lambda line: context.log(f"stderr: {line}", "WARNING")
        )

        context.log(f"Process exited with code {result.returncode}")

        return IOTestOutput(
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode
        )
