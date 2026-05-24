import asyncio
import json
import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db, async_session
from app.models.workflow import Workflow, WorkflowRun
from app.schemas import WorkflowRunResponse
from app.scheduler import execute_workflow, validate_dag
from app.events import RunEventManager

logger = logging.getLogger("agenthub.runs")
run_router = APIRouter()


async def _run_workflow_background(workflow_id: str, run_id: str):
    """后台执行工作流（独立的 db session）"""
    logger.info("_run_workflow_background called: workflow_id=%s run_id=%s", workflow_id, run_id)
    async with async_session() as db:
        try:
            result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
            workflow = result.scalar_one_or_none()
            if workflow:
                logger.info("Found workflow, executing...")
                await execute_workflow(workflow, run_id, db)
                logger.info("Execution finished")
            else:
                logger.warning("Workflow not found!")
                # Mark run as failed
                run_result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
                run = run_result.scalar_one_or_none()
                if run:
                    run.status = "failed"
                    run.result = {"error": "Workflow not found"}
                    await db.commit()
        except Exception as e:
            logger.exception("Background execution error: %s", e)
            # Mark run as failed
            try:
                run_result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
                run = run_result.scalar_one_or_none()
                if run:
                    run.status = "failed"
                    run.result = {"error": str(e)}
                    await db.commit()
            except Exception:
                logger.exception("Failed to mark run as failed")


@run_router.post("/{workflow_id}/run", response_model=WorkflowRunResponse)
async def create_run(workflow_id: str, db: AsyncSession = Depends(get_db)):
    """创建并启动工作流执行（同步等待完成，确保可靠）"""
    logger.info("Creating run for workflow: %s", workflow_id)
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    nodes = workflow.get_nodes()
    edges = workflow.get_edges()
    try:
        validate_dag(nodes, edges)
    except Exception as e:
        raise HTTPException(status_code=400, detail="DAG validation failed: {}".format(e))

    run = WorkflowRun(
        workflow_id=workflow_id,
        status="pending",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # Execute synchronously within the request for reliability
    try:
        await execute_workflow(workflow, run.id, db)
    except Exception as e:
        logger.exception("Execution error for workflow %s: %s", workflow_id, e)

    # Refresh run to get updated status
    await db.refresh(run)
    return WorkflowRunResponse.from_orm_run(run)


@run_router.post("/{workflow_id}/run-async", response_model=WorkflowRunResponse)
async def create_run_async(workflow_id: str, db: AsyncSession = Depends(get_db)):
    """创建并异步启动工作流执行（立即返回，后台执行）"""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    nodes = workflow.get_nodes()
    edges = workflow.get_edges()
    try:
        validate_dag(nodes, edges)
    except Exception as e:
        raise HTTPException(status_code=400, detail="DAG validation failed: {}".format(e))

    run = WorkflowRun(
        workflow_id=workflow_id,
        status="pending",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # Fire and forget
    logger.info("Creating background task for run_id=%s", run.id)
    asyncio.create_task(_run_workflow_background(workflow_id, run.id))

    return WorkflowRunResponse.from_orm_run(run)


@run_router.get("/runs/{run_id}", response_model=WorkflowRunResponse)
async def get_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """获取单次执行详情"""
    logger.info("Getting run: %s", run_id)
    result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return WorkflowRunResponse.from_orm_run(run)


@run_router.get("/{workflow_id}/runs", response_model=List[WorkflowRunResponse])
async def list_runs(workflow_id: str, db: AsyncSession = Depends(get_db)):
    """获取工作流的执行列表"""
    result = await db.execute(
        select(WorkflowRun)
        .where(WorkflowRun.workflow_id == workflow_id)
        .order_by(WorkflowRun.started_at.desc())
    )
    runs = result.scalars().all()
    return [WorkflowRunResponse.from_orm_run(r) for r in runs]


@run_router.get("/runs/{run_id}/stream")
async def stream_run_events(run_id: str, request: Request):
    """SSE 端点：实时推送工作流执行事件"""
    queue = RunEventManager.subscribe(run_id)

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                except asyncio.TimeoutError:
                    # 发送心跳保持连接
                    yield "event: heartbeat\ndata: {}\n\n"
                    continue

                if event is None:
                    # sentinel: 流结束
                    yield "event: done\ndata: {}\n\n"
                    break

                evt = event.get("event", "")
                data = json.dumps(event.get("data", {}), ensure_ascii=False)
                yield f"event: {evt}\ndata: {data}\n\n"
        finally:
            RunEventManager.unsubscribe(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
