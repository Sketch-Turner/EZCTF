from pydantic import BaseModel

from app.engine.context import JobContext
from app.modules.base import Module


class HostInfoConfig(BaseModel):
    pass


class HostInfoInput(BaseModel):
    address: str


class HostInfoOutput(BaseModel):
    address: str
    received: bool


class HostInfo(Module):
    name = "Host Info"
    identifier = "host_info"
    description = "Test module for processing discovered hosts"
    version = "1.0.0"
    event_subscriptions = ["host.reachable"]

    config_schema = HostInfoConfig
    input_schema = HostInfoInput
    output_schema = HostInfoOutput

    async def execute(self, context: JobContext, config: HostInfoConfig, inputs: HostInfoInput) -> HostInfoOutput:
        """Process a discovered host.

        Inputs:
            context: JobContext
            config: HostInfoConfig
            inputs: HostInfoInput

        Returns:
            HostInfoOutput: Received host information
        """
        context.log(f"Received host: {inputs.address}")
        context.progress(100)

        return HostInfoOutput(address=inputs.address, received=True)
