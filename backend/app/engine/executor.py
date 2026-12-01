from uuid import uuid4

from pydantic import BaseModel

from app.engine.context import ExecutionContext
from app.modules.registry import ModuleRegistry


class Executor:
    def __init__(self, registry: ModuleRegistry):
        self.registry = registry

    async def execute(self, module_name: str, config: dict, inputs: dict) -> dict:
        """Execute a registered module.

        Inputs:
            module_name: Registered module name
            config: Module configuration
            inputs: Module input data

        Returns:
            dict: Execution ID, module name, and output
        """
        module = self.registry.get(module_name)

        validated_config = module.config_schema.model_validate(config)
        validated_inputs = module.input_schema.model_validate(inputs)

        execution_id = str(uuid4())
        context = ExecutionContext(execution_id, module_name)

        output = await module.execute(context, validated_config, validated_inputs)

        return {
            "execution_id": execution_id,
            "module": module_name,
            "output": output.model_dump()
        }