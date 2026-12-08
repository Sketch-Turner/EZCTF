
import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel

from app.database import count_jobs, get_job, get_workflow, save_job, save_log, list_jobs, save_event_job
from app.engine.context import JobContext
from app.models.task import Task
from app.modules.base import Module
from app.modules.registry import ModuleRegistry
from app.engine.scheduler import JobScheduler
from app.engine.dispatcher import EventDispatcher


class Executor:
    def __init__(self, registry: ModuleRegistry):
        self.registry = registry
        self.jobs = {}
        self._running = {}
        self._pending = {}
        self.scheduler = JobScheduler(max_workers=2, get_group=self._get_job_group)
        self.dispatcher = EventDispatcher(registry, self)
        self._workflow_locks = {}


    async def start(self, module_identifier: str, config: dict, inputs: dict, workflow_id: str | None = None, event_depth: int = 0, event_id: str | None = None, resource_type: str | None = None, resource_key: str | None = None, subscriptions: list[str] | None = None) -> Task | None:
        """Validate and queue a module job.

        Inputs:
            module_identifier: Registered module identifier
            config: Module configuration
            inputs: Module input data
            workflow_id: Optional workflow identifier
            event_depth: Event tree depth
            event_id: Optional source event identifier
            resource_type: Optional resource type
            resource_key: Optional resource key
            subscriptions: Selected event subscriptions

        Returns:
            Task | None: Newly created job, or None if already delivered
        """
        module = self.registry.create(module_identifier, subscriptions)
        validated_config = module.config_schema.model_validate(config)
        validated_inputs = module.input_schema.model_validate(inputs)

        if workflow_id:
            lock = self._workflow_locks.setdefault(workflow_id, asyncio.Lock())

            async with lock:
                workflow = get_workflow(workflow_id)

                if workflow is None:
                    raise ValueError(f"Unknown workflow: {workflow_id}")

                if count_jobs(workflow_id) >= workflow.max_jobs:
                    raise ValueError(f"Workflow job limit reached: {workflow.max_jobs}")

                return await self._create_job(module_identifier, module, validated_config, validated_inputs, workflow_id, event_depth, event_id, resource_type, resource_key)

        return await self._create_job(module_identifier, module, validated_config, validated_inputs, workflow_id, event_depth, event_id, resource_type, resource_key)


    async def _create_job(self, module_identifier: str, module: Module, config: BaseModel, inputs: BaseModel, workflow_id: str | None = None, event_depth: int = 0, event_id: str | None = None, resource_type: str | None = None, resource_key: str | None = None) -> Task | None:
        """Create, persist, and queue a job.

        Inputs:
            module_identifier: Registered module name
            module: Module instance
            config: Validated module configuration
            inputs: Validated module inputs
            workflow_id: Optional workflow identifier
            event_depth: Event tree depth
            event_id: Optional source event identifier
            resource_type: Optional resource type
            resource_key: Optional normalized resource key

        Returns:
            Task | None: Newly created job, or None if already delivered
        """
        job = Task(
            job_id=str(uuid4()),
            module=module_identifier,
            workflow_id=workflow_id,
            subscriptions=module.subscriptions,
            status="queued",
            config=config.model_dump(mode="json"),
            inputs=inputs.model_dump(mode="json"),
            created_at=datetime.now(timezone.utc),
            event_depth=event_depth
        )

        if event_id:
            saved = save_event_job(job, event_id, module_identifier, resource_type, resource_key)

            if not saved:
                return None
        else:
            save_job(job)

        self.jobs[job.job_id] = job
        self._pending[job.job_id] = (module, config, inputs)

        await self.scheduler.submit(job.job_id)

        return job


    async def _dispatch(self, job_id: str) -> None:
        """Dispatch a queued job for execution.

        Inputs:
            job_id: Job identifier

        Returns:
            None
        """
        job = self.get(job_id)

        if job.status != "queued":
            return

        pending = self._pending.pop(job_id, None)

        if pending is None:
            return

        module, config, inputs = pending
        task = asyncio.create_task(self._run(job, module, config, inputs))
        self._running[job_id] = task

        await task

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
            if job.output is None:
                job.output = {}
            job.output.update(output)
            save_job(job)

        context = JobContext(
            job_id=job.job_id,
            module_name=module.name,
            module_identifier=module.identifier,
            workflow_id=job.workflow_id,
            log_callback=log_callback,
            progress_callback=progress_callback,
            output_callback=output_callback,
            event_callback=self.dispatcher.publish,
            event_depth=job.event_depth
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
        """Cancel a queued or running job.

        Inputs:
            job_id: Job identifier

        Returns:
            Task: Updated job record
        """
        job = self.get(job_id)
        task = self._running.get(job_id)

        if job.status not in ("queued", "running"):
            raise ValueError(f"Job cannot be cancelled: {job_id}")

        if task is None:
            if job.status != "queued":
                raise ValueError(f"Job cannot be cancelled: {job_id}")

            self._pending.pop(job_id, None)
        elif task.done():
            raise ValueError(f"Job cannot be cancelled: {job_id}")
        else:
            task.cancel()

        job.status = "cancelled"
        job.completed_at = datetime.now(timezone.utc)

        save_job(job)
        save_log(job_id, "Job cancelled", "WARNING")

        return job


    def _get_job_group(self, job_id: str) -> tuple[str, int] | None:
        """Get the workflow concurrency limit for a job.

        Inputs:
            job_id: Job identifier

        Returns:
            Workflow ID and concurrency limit, or None
        """
        job = self.get(job_id)

        if job.workflow_id is None:
            return None

        workflow = get_workflow(job.workflow_id)

        if workflow is None:
            return None

        return workflow.workflow_id, workflow.max_concurrent_jobs


    async def recover(self) -> None:
        """Restore queued jobs from the database and resubmit them.

        Inputs:
            None

        Returns:
            None
        """
        for job in list_jobs(status="queued", limit=-1):
            try:
                module = self.registry.create(job.module, job.subscriptions)
                config = module.config_schema.model_validate(job.config)
                inputs = module.input_schema.model_validate(job.inputs)

                self.jobs[job.job_id] = job
                self._pending[job.job_id] = (module, config, inputs)

                await self.scheduler.submit(job.job_id)

            except Exception as exc:
                job.status = "failed"
                job.error = f"Job recovery failed: {exc}"
                job.completed_at = datetime.now(timezone.utc)
                save_job(job)