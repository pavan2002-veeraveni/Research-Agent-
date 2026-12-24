import asyncio
import json
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.orchestrator import SSE_SUBSCRIBERS, execute_research_run
from app.agent.verify_citations import verify_markdown
from app.db.repository import repo

router = APIRouter(prefix="/api")


class CreateRunRequest(BaseModel):
    question: str = Field(..., min_length=8, max_length=600)
    sub_query_count: int = Field(default=5, ge=4, le=6)
    resolution_rule: Literal["authority_wins", "recency_wins", "report_both"] = "report_both"
    enable_adversarial: bool = True
    mode: Literal["corpus", "web"] = "corpus"


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/runs")
def create_run(req: CreateRunRequest, background_tasks: BackgroundTasks) -> dict:
    run = repo.create_run(
        question=req.question,
        mode=req.mode,
        resolution_rule=req.resolution_rule,
        enable_adversarial=req.enable_adversarial,
    )
    background_tasks.add_task(
        execute_research_run,
        run["id"],
        req.question,
        req.sub_query_count,
        req.resolution_rule,
        req.enable_adversarial,
        req.mode,
        False,  # fast in-app execution for local corpus; web mode still rate-limits per host
    )
    return {"run_id": run["id"], "status": "queued", "run": run}


@router.get("/runs")
def list_runs() -> dict:
    return {"runs": repo.list_runs()}


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    data = repo.get_full_run(run_id)
    if not data:
        raise HTTPException(status_code=404, detail="Run not found")
    return data


@router.get("/runs/{run_id}/events")
async def stream_run_events(run_id: str) -> StreamingResponse:
    run = repo.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    queue: asyncio.Queue = asyncio.Queue()
    SSE_SUBSCRIBERS[run_id].append(queue)

    async def event_gen():
        try:
            yield f"data: {json.dumps({'event': 'status', 'data': {'status': run['status']}})}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                    if msg.get("event") in ("completed", "failed"):
                        break
                except asyncio.TimeoutError:
                    current = repo.get_run(run_id)
                    if current and current["status"] in ("completed", "failed"):
                        yield f"data: {json.dumps({'event': current['status'], 'data': {'run_id': run_id}})}\n\n"
                        break
                    yield ": keepalive\n\n"
        finally:
            if queue in SSE_SUBSCRIBERS[run_id]:
                SSE_SUBSCRIBERS[run_id].remove(queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/spans/{span_id:path}")
def get_span(span_id: str) -> dict:
    span = repo.get_span(span_id)
    if not span:
        raise HTTPException(status_code=404, detail=f"Span {span_id} not found")
    return span


@router.post("/runs/{run_id}/verify")
def verify_run_brief(run_id: str) -> dict:
    data = repo.get_full_run(run_id)
    if not data or not data.get("brief"):
        raise HTTPException(status_code=404, detail="Brief not found for run")
    span_map = {sp["span_id"]: sp for sp in data["spans"]}
    report = verify_markdown(data["brief"]["markdown_content"], span_store=span_map)
    return report


@router.post("/runs/{run_id}/verify-broken-demo")
def verify_broken_citation_demo(run_id: str) -> dict:
    data = repo.get_full_run(run_id)
    if not data or not data.get("brief"):
        raise HTTPException(status_code=404, detail="Brief not found for run")
    span_map = {sp["span_id"]: sp for sp in data["spans"]}
    tampered = (
        data["brief"]["markdown_content"]
        + "\n\n6. Unverified claim asserting a 99.9% instant cost drop in 2026 [deadbeef00#9].\n"
    )
    report = verify_markdown(tampered, span_store=span_map)
    return {
        "exit_code": 0 if report["passed"] else 1,
        "injected_citation": "[deadbeef00#9]",
        **report,
    }


@router.get("/runs/{run_id}/trace")
def get_run_trace(run_id: str) -> dict:
    data = repo.get_full_run(run_id)
    if not data:
        raise HTTPException(status_code=404, detail="Run not found")
    return {
        "run": data["run"],
        "traces": data["traces"],
    }
