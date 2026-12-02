from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ValidationError

from app.engine.executor import Executor
from app.modules.registry import registry

from contextlib import asynccontextmanager
from app.database import initialize_database, get_logs


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="EZCTF API", lifespan=lifespan)
executor = Executor(registry)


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
        execution = executor.start(request.module, request.config, request.inputs)
        return execution.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False))


@app.get("/api/executions/{execution_id}")
async def get_execution(execution_id: str):
    try:
        execution = executor.get(execution_id)
        return execution.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/executions/{execution_id}/logs")
async def get_execution_logs(execution_id: str):
    try:
        executor.get(execution_id)
        return get_logs(execution_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/executions/{execution_id}/cancel")
async def cancel_execution(execution_id: str):
    try:
        execution = executor.cancel(execution_id)
        return execution.model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))