
import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel

from app.database import get_job, save_job, save_log
from app.engine.context import JobContext
from app.models.task import Task
from app.modules.base import Module
from app.modules.registry import ModuleRegistry


class Executor:
    def __init__(self, registry: ModuleRegistry):
        self.registry = registry
        self.jobs = {}
        self._running = {}

    def start(self, module_name: str, config: dict, inputs: dict) -> Task:
        """Validate and start a module job.

        Inputs:
            module_name: Registered module name
            config: Module configuration
            inputs: Module input data

        Returns:
            Task: Newly created job
        """
        module = self.registry.get(module_name)
        validated_config = module.config_schema.model_validate(config)
        validated_inputs = module.input_schema.model_validate(inputs)

        job = Task(
            job_id=str(uuid4()),
            module=module_name,
            created_at=datetime.now(timezone.utc)
        )

        self.jobs[job.job_id] = job
        save_job(job)

        self._running[job.job_id] = asyncio.create_task(
            self._run(job, module, validated_config, validated_inputs)
        )

        return job

    async def _run(self, job: Task, module: Module, config: BaseModel, inputs: BaseModel) -> None:
        """Run a module and update its job state.

        Inputs:
            job: Job record
            module: Module instance
            config: Validated module configuration
            inputs: Validated module inputs

        Returns:
            None
        """
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        save_job(job)

        def log_callback(message: str, level: str) -> None:
            save_log(job.job_id, message, level)

        def progress_callback(current: int, total: int | None) -> None:
            job.progress_current = current
            job.progress_total = total
            save_job(job)

        def output_callback(output: dict) -> None:
            job.output = output
            save_job(job)

        context = JobContext(
            job.job_id,
            job.module,
            log_callback,
            progress_callback,
            output_callback
        )

        context.log("Job started")

        try:
            output = await module.execute(context, config, inputs)
            output = module.output_schema.model_validate(output)

            job.output = output.model_dump(mode="json")
            job.status = "completed"
            context.log("Job completed")

        except asyncio.CancelledError:
            job.status = "cancelled"
            context.log("Job cancelled", "WARNING")

        except Exception as exc:
            job.error = str(exc)
            job.status = "failed"
            context.log(f"Job failed: {exc}", "ERROR")

        finally:
            job.completed_at = datetime.now(timezone.utc)
            save_job(job)
            self._running.pop(job.job_id, None)

    def get(self, job_id: str) -> Task:
        """Retrieve an job.

        Inputs:
            job_id: Job identifier

        Returns:
            Task: Job record
        """
        job = self.jobs.get(job_id)

        if job is None:
            job = get_job(job_id)

        if job is None:
            raise KeyError(f"Unknown job: {job_id}")

        return job

    def cancel(self, job_id: str) -> Task:
        """Cancel an active job.

        Inputs:
            job_id: Job identifier

        Returns:
            Task: Updated job record
        """
        job = self.get(job_id)
        task = self._running.get(job_id)

        if job.status not in ("pending", "running") or task is None or task.done():
            raise ValueError(f"Job cannot be cancelled: {job_id}")

        task.cancel()
        self._running.pop(job_id, None)

        job.status = "cancelled"
        job.completed_at = datetime.now(timezone.utc)

        save_job(job)

        return job