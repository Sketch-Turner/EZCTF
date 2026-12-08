import asyncio
import ipaddress
from pydantic import BaseModel, Field

from app.modules.base import Module
from app.engine.context import JobContext


class PingConfig(BaseModel):
    count: int = Field(default=4, ge=1, le=100)
    timeout: float = Field(default=2.0, gt=0)


class PingInput(BaseModel):
    host: str


class PingOutput(BaseModel):
    host: str
    results: list[bool]
    successful: int
    failed: int


class Ping(Module):
    name = "Ping"
    identifier = "ping"
    description = "Send ICMP echo requests to a host."
    version = "1.0.0"

    event_publications = ["host.reachable"]

    config_schema = PingConfig
    input_schema = PingInput
    output_schema = PingOutput

    async def execute(self, context: JobContext, config: PingConfig, inputs: PingInput) -> PingOutput:
        results = []

        context.log(f"Pinging {inputs.host}")

        for i in range(config.count):
            await context.check_cancelled()

            process = await asyncio.create_subprocess_exec(
                "ping", "-c", "1", "-W", str(int(config.timeout)), inputs.host,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL
            )

            try:
                returncode = await process.wait()
            except asyncio.CancelledError:
                if process.returncode is None:
                    try:
                        process.terminate()
                    except ProcessLookupError:
                        pass

                await process.wait()
                raise

            results.append(returncode == 0)
            if returncode == 0:
                try:
                    ipaddress.ip_address(inputs.host)
                    resource_type = "ip"
                except ValueError:
                    resource_type = "hostname"

                await context.publish_event(
                    "host.reachable",
                    {"address": inputs.host},
                    resource_type=resource_type,
                    resource_key=inputs.host
                )

            context.update_output({
                "host": inputs.host,
                "results": results.copy(),
                "successful": results.count(True),
                "failed": results.count(False)
            })
            context.progress(i + 1, config.count)

        context.log(f"Completed: {results.count(True)}/{config.count} successful")

        return PingOutput(
            host=inputs.host,
            results=results,
            successful=results.count(True),
            failed=results.count(False)
        )