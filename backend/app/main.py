from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

from app.engine.executor import Executor
from app.modules.registry import registry
from contextlib import asynccontextmanager
from app.database import initialize_database, get_logs, list_jobs, get_event, list_events


executor = Executor(registry)

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    await executor.scheduler.start(executor._dispatch)
    yield
    await executor.scheduler.stop()

app = FastAPI(title="EZCTF API", lifespan=lifespan)


class ExecuteRequest(BaseModel):
    module: str
    config: dict = Field(default_factory=dict)
    inputs: dict = Field(default_factory=dict)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/modules")
async def get_modules():
    return registry.list()


@app.post("/api/execute", status_code=202)
async def execute_module(request: ExecuteRequest):
    try:
        job = await executor.start(request.module, request.config, request.inputs)
        return job.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False))


@app.get("/api/jobs")
async def api_list_jobs(status: str | None = None, module: str | None = None, limit: int = Query(default=100, ge=1, le=1000), offset: int = Query(default=0, ge=0)):
    return list_jobs(status=status, module=module, limit=limit, offset=offset)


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