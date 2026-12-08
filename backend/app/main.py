from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

from app.engine.executor import Executor
from app.modules.registry import registry
from app.database import initialize_database, get_logs, list_jobs, get_event, list_events, save_workflow, get_workflow, list_workflows
from app.models.workflow import Workflow, WorkflowModule


executor = Executor(registry)

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    await executor.scheduler.start(executor._dispatch)
    await executor.recover()
    yield
    await executor.scheduler.stop()

app = FastAPI(title="EZCTF API", lifespan=lifespan)


class ExecuteRequest(BaseModel):
    module_identifier: str
    config: dict = Field(default_factory=dict)
    inputs: dict = Field(default_factory=dict)


class WorkflowRequest(BaseModel):
    name: str
    description: str = ""
    modules: list[WorkflowModule] = Field(default_factory=list)
    max_jobs: int = Field(default=500, ge=1)
    max_concurrent_jobs: int = Field(default=2, ge=1)
    max_event_depth: int = Field(default=10, ge=0)


class WorkflowStartRequest(BaseModel):
    inputs: dict[str, dict] = Field(default_factory=dict)


def validate_workflow_modules(modules: list[WorkflowModule]) -> None:
    """Validate workflow module identifiers, subscriptions, and configurations.

    Inputs:
        modules: Workflow module configurations
    """
    for item in modules:
        module = registry.create(item.module_identifier, item.subscriptions)
        module.config_schema.model_validate(item.config)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/modules")
async def get_modules():
    return registry.list()


@app.post("/api/execute", status_code=202)
async def execute_module(request: ExecuteRequest):
    try:
        job = await executor.start(request.module_identifier, request.config, request.inputs)
        return job.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False))


@app.get("/api/jobs")
async def api_list_jobs(status: str | None = None, module_identifier: str | None = None, limit: int = Query(default=100, ge=1, le=1000), offset: int = Query(default=0, ge=0)):
    return list_jobs(status=status, module=module_identifier, limit=limit, offset=offset)


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    try:
        job = executor.get(job_id)
        return job.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/jobs/{job_id}/logs")
async def get_job_logs(job_id: str):
    try:
        executor.get(job_id)
        return get_logs(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    try:
        job = executor.cancel(job_id)
        return job.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.get("/api/events")
async def api_list_events(workflow_id: str | None = None, job_id: str | None = None, event_type: str | None = None, limit: int = Query(default=100, ge=1, le=1000), offset: int = Query(default=0, ge=0)):
    return list_events(
        workflow_id=workflow_id,
        job_id=job_id,
        event_type=event_type,
        limit=limit,
        offset=offset
    )


@app.get("/api/events/{event_id}")
async def api_get_event(event_id: str):
    event = get_event(event_id)

    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    return event


@app.post("/api/workflows", status_code=201)
async def create_workflow(request: WorkflowRequest):
    try:
        validate_workflow_modules(request.modules)
        workflow = Workflow(**request.model_dump())
        save_workflow(workflow)
        return workflow.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Module not found: {exc}")
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False))


@app.get("/api/workflows")
async def api_list_workflows():
    return [workflow.model_dump(mode="json") for workflow in list_workflows()]


@app.get("/api/workflows/{workflow_id}")
async def api_get_workflow(workflow_id: str):
    workflow = get_workflow(workflow_id)

    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return workflow.model_dump(mode="json")


@app.put("/api/workflows/{workflow_id}")
async def update_workflow(workflow_id: str, request: WorkflowRequest):
    workflow = get_workflow(workflow_id)

    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    try:
        validate_workflow_modules(request.modules)

        workflow.name = request.name
        workflow.description = request.description
        workflow.modules = request.modules
        workflow.max_jobs = request.max_jobs
        workflow.max_concurrent_jobs = request.max_concurrent_jobs
        workflow.updated_at = datetime.now(timezone.utc)
        workflow.max_event_depth=request.max_event_depth

        save_workflow(workflow)
        return workflow.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Module not found: {exc}")
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False))


@app.post("/api/workflows/{workflow_id}/start")
async def start_workflow(workflow_id: str, request: WorkflowStartRequest):
    workflow = get_workflow(workflow_id)

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if workflow.status == "running":
        raise HTTPException(status_code=409, detail="Workflow is already running")

    entry_modules = {
        item.module_identifier: item
        for item in workflow.modules
        if item.enabled and item.start
    }

    if not entry_modules:
        raise HTTPException(status_code=400, detail="Workflow has no enabled entry-point modules")

    if unknown := request.inputs.keys() - entry_modules.keys():
        raise HTTPException(status_code=422, detail=f"Inputs supplied for non-entry modules: {sorted(unknown)}")

    modules = {}

    # Validate all modules before starting any jobs.
    for identifier, item in entry_modules.items():
        try:
            module = registry.create(identifier, item.subscriptions)
            module.config_schema.model_validate(item.config)
            module.input_schema.model_validate(request.inputs.get(identifier, {}))
            modules[identifier] = module
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Module not found: {exc}")
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_context=False))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    workflow.status = "running"
    workflow.updated_at = datetime.now(timezone.utc)
    save_workflow(workflow)

    jobs = []

    try:
        for identifier, item in entry_modules.items():
            job = await executor.start(
                identifier,
                item.config,
                request.inputs.get(identifier, {}),
                workflow_id=workflow_id,
                subscriptions=item.subscriptions
            )
            jobs.append(job)
    except Exception:
        workflow.status = "stopped"
        workflow.updated_at = datetime.now(timezone.utc)
        save_workflow(workflow)
        raise

    return {"workflow": workflow, "jobs": jobs}


@app.post("/api/workflows/{workflow_id}/stop")
async def stop_workflow(workflow_id: str):
    workflow = get_workflow(workflow_id)

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    workflow.status = "stopped"
    workflow.updated_at = datetime.now(timezone.utc)
    save_workflow(workflow)

    return workflow