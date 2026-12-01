from fastapi import FastAPI

from app.modules.registry import registry

app = FastAPI(title="EZCTF API")


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/modules")
async def get_modules():
    return registry.list()