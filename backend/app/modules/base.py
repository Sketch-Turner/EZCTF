from abc import ABC, abstractmethod
from pydantic import BaseModel
from app.engine.context import ExecutionContext


class Module(ABC):
    name: str
    description: str
    version: str
    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    @abstractmethod
    async def execute(self, context: ExecutionContext, config: BaseModel, inputs: BaseModel) -> BaseModel:
        """Execute the module.

        Inputs:
            context: ExecutionContext
            config: Module configuration
            inputs: Module input data

        Returns:
            BaseModel: Structured module output
        """