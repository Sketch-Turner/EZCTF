from abc import ABC, abstractmethod
from pydantic import BaseModel


class Module(ABC):
    name: str
    description: str
    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    @abstractmethod
    async def execute(self, context, config: BaseModel, inputs: BaseModel) -> BaseModel:
        """Execute the module.

        Inputs:
            context: ExecutionContext
            config: Module configuration
            inputs: Module input data

        Returns:
            BaseModel: Structured module output
        """