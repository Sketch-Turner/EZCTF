from abc import ABC, abstractmethod
from pydantic import BaseModel
from app.engine.context import JobContext


class Module(ABC):
    name: str
    description: str
    version: str
    event_subscriptions: list[str] = []
    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    @abstractmethod
    async def execute(self, context: JobContext, config: BaseModel, inputs: BaseModel) -> BaseModel:
        """Execute the module.

        Inputs:
            context: JobContext
            config: Module configuration
            inputs: Module input data

        Returns:
            BaseModel: Structured module output
        """