from fastapi import FastAPI

from pydantic import BaseModel

from app.engine.executor import Executor
from app.modules.registry import registry

class ExecuteRequest(BaseModel):
    module: str
    config: dict = {}
    inputs: dict = {}

executor = Executor(registry)

app = FastAPI(title="EZCTF API")

@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/modules")
async def get_modules():
    return registry.list()

@app.post("/api/execute")
async def execute_module(request: ExecuteRequest):
    return await executor.execute(request.module, request.config, request.inputs)