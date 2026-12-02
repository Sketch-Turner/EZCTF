
import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel

from app.database import get_execution, save_execution, save_log
from app.engine.context import ExecutionContext
from app.models.task import Task
from app.modules.base import Module
from app.modules.registry import ModuleRegistry


class Executor:
    def __init__(self, registry: ModuleRegistry):
        self.registry = registry
        self.executions = {}
        self._running = {}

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
        save_execution(execution)

        self._running[execution.execution_id] = asyncio.create_task(
            self._run(execution, module, validated_config, validated_inputs)
        )

        return execution

    async def _run(self, execution: Task, module: Module, config: BaseModel, inputs: BaseModel) -> None:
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
        save_execution(execution)

        def log_callback(message: str, level: str) -> None:
            save_log(execution.execution_id, message, level)

        def progress_callback(current: int, total: int | None) -> None:
            execution.progress_current = current
            execution.progress_total = total
            save_execution(execution)

        def output_callback(output: dict) -> None:
            execution.output = output
            save_execution(execution)

        context = ExecutionContext(
            execution.execution_id,
            execution.module,
            log_callback,
            progress_callback,
            output_callback
        )

        context.log("Execution started")

        try:
            output = await module.execute(context, config, inputs)
            output = module.output_schema.model_validate(output)

            execution.output = output.model_dump(mode="json")
            execution.status = "completed"
            context.log("Execution completed")

        except asyncio.CancelledError:
            execution.status = "cancelled"
            context.log("Execution cancelled", "WARNING")

        except Exception as exc:
            execution.error = str(exc)
            execution.status = "failed"
            context.log(f"Execution failed: {exc}", "ERROR")

        finally:
            execution.completed_at = datetime.now(timezone.utc)
            save_execution(execution)
            self._running.pop(execution.execution_id, None)

    def get(self, execution_id: str) -> Task:
        """Retrieve an execution.

        Inputs:
            execution_id: Execution identifier

        Returns:
            Task: Execution record
        """
        execution = self.executions.get(execution_id)

        if execution is None:
            execution = get_execution(execution_id)

        if execution is None:
            raise KeyError(f"Unknown execution: {execution_id}")

        return execution

    def cancel(self, execution_id: str) -> Task:
        """Cancel an active execution.

        Inputs:
            execution_id: Execution identifier

        Returns:
            Task: Updated execution record
        """
        execution = self.get(execution_id)
        task = self._running.get(execution_id)

        if execution.status not in ("pending", "running") or task is None or task.done():
            raise ValueError(f"Execution cannot be cancelled: {execution_id}")

        task.cancel()
        self._running.pop(execution_id, None)

        execution.status = "cancelled"
        execution.completed_at = datetime.now(timezone.utc)

        save_execution(execution)

        return execution