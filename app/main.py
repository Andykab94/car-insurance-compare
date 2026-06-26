"""车险对比工具 — FastAPI 入口."""

from fastapi import FastAPI

app = FastAPI(title="车险对比工具", version="0.1.0")


@app.get("/")
async def root():
    return {"status": "ok", "app": "车险对比工具"}
