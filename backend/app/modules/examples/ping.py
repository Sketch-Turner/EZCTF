import asyncio
from pydantic import BaseModel, Field

from app.modules.base import Module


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
    description = "Send ICMP echo requests to a host."
    version = "1.0.0"

    config_schema = PingConfig
    input_schema = PingInput
    output_schema = PingOutput

    async def execute(self, context, config: PingConfig, inputs: PingInput) -> PingOutput:
        results = []

        for _ in range(config.count):
            process = await asyncio.create_subprocess_exec(
                "ping", "-c", "1", "-w", str(int(config.timeout)), inputs.host,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL
            )

            results.append(await process.wait() == 0)

        return PingOutput(
            host=inputs.host,
            results=results,
            successful=results.count(True),
            failed=results.count(False)
        )