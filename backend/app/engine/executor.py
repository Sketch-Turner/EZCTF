import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel

from app.engine.context import ExecutionContext
from app.models.task import Task
from app.modules.registry import ModuleRegistry


class Executor:
    def __init__(self, registry: ModuleRegistry):
        self.registry = registry
        self.executions: dict[str, Task] = {}
        self._running: dict[str, asyncio.Task] = {}

    def start(self, module_name: str, config: dict, inputs: dict) -> Task:
        """Validate and start a module execution.

        Inputs:
            module_name: Registered module name
            config: Module configuration
            inputs: Module input data

        Returns:
            Task: Newly created execution
        """
        module = self.registry.get(module_name)
        validated_config = module.config_schema.model_validate(config)
        validated_inputs = module.input_schema.model_validate(inputs)

        execution = Task(
            execution_id=str(uuid4()),
            module=module_name,
            created_at=datetime.now(timezone.utc)
        )

        self.executions[execution.execution_id] = execution

        self._running[execution.execution_id] = asyncio.create_task(
            self._run(execution, module, validated_config, validated_inputs)
        )

        return execution

    async def _run(self, execution: Task, module: BaseModel, config: BaseModel, inputs: BaseModel) -> None:
        """Run a module and update its execution state.

        Inputs:
            execution: Execution record
            module: Module instance
            config: Validated module configuration
            inputs: Validated module inputs

        Returns:
            None
        """
        execution.status = "running"
        execution.started_at = datetime.now(timezone.utc)

        context = ExecutionContext(execution.execution_id, execution.module)

        try:
            output = await module.execute(context, config, inputs)
            output = module.output_schema.model_validate(output)

            execution.output = output.model_dump(mode="json")
            execution.status = "completed"

        except Exception as exc:
            execution.error = str(exc)
            execution.status = "failed"

        finally:
            execution.completed_at = datetime.now(timezone.utc)
            self._running.pop(execution.execution_id, None)

    def get(self, execution_id: str) -> Task:
        """Retrieve an execution.

        Inputs:
            execution_id: Execution identifier

        Returns:
            Task: Execution record
        """
        if execution_id not in self.executions:
            raise KeyError(f"Unknown execution: {execution_id}")

        return self.executions[execution_id]