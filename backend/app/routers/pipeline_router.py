"""
流水线 API 路由

提供流水线生命周期管理的 RESTful 接口：
- POST /api/pipeline/start - 启动自主流水线
- GET /api/pipeline/{id} - 获取流水线状态
- POST /api/pipeline/{id}/abort - 中止流水线
- POST /api/pipeline/{id}/skip-stage - 跳过当前阶段
- POST /api/pipeline/{id}/human-review - 人工介入确认
- POST /api/pipeline/{id}/resume - 从断点恢复
"""
import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db, async_session
from app.models.pipeline import Pipeline, PipelineCheckpoint
from app.models.chat import ChatSession, ChatMessage
from app.agents.orchestrator import OrchestratorAgent, PipelineState, SubTask, SubTaskStatus
from app.agents.pipeline import (
    PipelineMode,
    PipelineStage,
    detect_complexity,
    get_stages_for_mode,
    get_next_stage,
    format_stage_transition,
    PIPELINE_MODE_DEFINITIONS,
    get_stage_definition,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.pipeline_router")
pipeline_router = APIRouter(prefix="/api/pipeline", tags=["Pipeline"])

# 内存中存储活跃的 OrchestratorAgent 实例
_active_orchestrators: Dict[str, OrchestratorAgent] = {}


# ============== Schema 定义 ==============

class PipelineStartRequest:
    """启动流水线请求"""
    def __init__(
        self,
        session_id: str,
        user_request: str,
        mode: str = "auto",
        quality_threshold: float = 6.0,
        max_retries: int = 2,
    ):
        self.session_id = session_id
        self.user_request = user_request
        self.mode = mode
        self.quality_threshold = quality_threshold
        self.max_retries = max_retries


class HumanReviewRequest:
    """人工介入确认请求"""
    def __init__(
        self,
        subtask_id: str,
        approved: bool,
        feedback: str = "",
        modified_content: str = "",
    ):
        self.subtask_id = subtask_id
        self.approved = approved
        self.feedback = feedback
        self.modified_content = modified_content


# ============== API 端点 ==============

@pipeline_router.post("/start")
async def start_pipeline(
    body: dict = None,
    db: AsyncSession = Depends(get_db),
):
    """
    启动自主流水线

    Args:
        body: JSON body 包含 session_id, user_request, mode, quality_threshold, max_retries

    Returns:
        流水线信息，包含 ID、检测到的模式、初始阶段等
    """
    if not body:
        raise HTTPException(status_code=422, detail="Request body required")
    session_id = body.get("session_id", "")
    user_request = body.get("user_request", "")
    mode = body.get("mode", "auto")
    quality_threshold = body.get("quality_threshold", 6.0)
    max_retries = body.get("max_retries", 2)

    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    if mode == "auto":
        detected_mode = detect_complexity(user_request)
        mode_value = detected_mode.value
    else:
        if mode not in ['flash', 'standard', 'enterprise']:
            raise HTTPException(status_code=400, detail=f"无效的模式: {mode}，可选值: flash, standard, enterprise")
        mode_value = mode
        detected_mode = PipelineMode(mode_value)

    orchestrator = OrchestratorAgent(config={
        'quality_threshold': quality_threshold,
        'max_retries': max_retries,
        'mode': mode_value,
    })
    pipeline_id = f"pipeline_{session_id}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    _active_orchestrators[pipeline_id] = orchestrator

    db_pipeline = Pipeline(
        id=pipeline_id,
        session_id=session_id,
        user_request=user_request,
        mode=mode_value,
        current_stage='analyze',
        status='running',
    )
    db.add(db_pipeline)
    await db.commit()
    await db.refresh(db_pipeline)

    mode_def = PIPELINE_MODE_DEFINITIONS.get(mode_value, PIPELINE_MODE_DEFINITIONS['standard'])
    stages = get_stages_for_mode(detected_mode)

    return {
        "id": pipeline_id,
        "session_id": session_id,
        "mode": mode_value,
        "mode_name": mode_def.name,
        "mode_description": mode_def.description,
        "detected": mode == "auto",
        "current_stage": "analyze",
        "stages": stages,
        "status": "running",
        "quality_threshold": quality_threshold,
        "max_retries": max_retries,
        "created_at": db_pipeline.created_at.isoformat(),
    }


@pipeline_router.post("/start-stream")
async def start_pipeline_stream(
    body: dict = None,
):
    """
    启动自主流水线（SSE 流式返回执行进度）

    实时推送流水线执行过程中的每个阶段、子任务和 Agent 输出。
    """
    if not body:
        raise HTTPException(status_code=422, detail="Request body required")
    session_id = body.get("session_id", "")
    user_request = body.get("user_request", "")
    mode = body.get("mode", "auto")
    quality_threshold = body.get("quality_threshold", 6.0)
    max_retries = body.get("max_retries", 2)

    # 验证会话存在
    async with async_session() as db:
        result = await db.execute(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

    if mode == "auto":
        detected_mode = detect_complexity(user_request)
        mode_value = detected_mode.value
    else:
        if mode not in ['flash', 'standard', 'enterprise']:
            raise HTTPException(status_code=400, detail=f"无效的模式: {mode}，可选值: flash, standard, enterprise")
        mode_value = mode
        detected_mode = PipelineMode(mode_value)

    mode_def = PIPELINE_MODE_DEFINITIONS.get(mode_value, PIPELINE_MODE_DEFINITIONS['standard'])
    stages = get_stages_for_mode(detected_mode)

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        async def on_event(event_type: str, data: dict):
            logger.debug("[SSE] 事件: %s", event_type)
            await queue.put({'event': event_type, 'data': data})

        async def run_pipeline():
            pipeline_id = None
            try:
                # 创建流水线 DB 记录
                async with async_session() as db:
                    pipeline_id = f"pipeline_{session_id}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
                    db_pipeline = Pipeline(
                        id=pipeline_id,
                        session_id=session_id,
                        user_request=user_request,
                        mode=mode_value,
                        current_stage='analyze',
                        status='running',
                    )
                    db.add(db_pipeline)
                    await db.commit()

                # 创建 orchestrator（使用数据库中的模型配置）
                from app.utils.config_resolve import resolve_default_llm_config
                async with async_session() as cfg_db:
                    llm_cfg = await resolve_default_llm_config(cfg_db)
                orchestrator = OrchestratorAgent(config={
                    'quality_threshold': quality_threshold,
                    'max_retries': max_retries,
                    'mode': mode_value,
                    **llm_cfg,
                })

                # 发送 pipeline_start 事件
                await on_event('pipeline_start', {
                    'id': pipeline_id,
                    'session_id': session_id,
                    'mode': mode_value,
                    'mode_name': mode_def.name,
                    'stages': stages,
                    'status': 'running',
                })

                # 提前发送阶段开始事件（分解任务是阻塞的，让用户看到进度）
                await on_event('stage_start', {
                    'stage': 'analyze',
                    'stage_label': '需求分析',
                })

                # 分解任务
                sub_tasks = await orchestrator.decompose_task(user_request, detected_mode)
                pipeline = PipelineState(
                    id_=pipeline_id,
                    session_id=session_id,
                    mode=detected_mode,
                    user_request=user_request,
                )
                pipeline.sub_tasks = sub_tasks
                orchestrator.pipelines[pipeline_id] = pipeline

                # 从数据库解析各 Agent 的模型配置（与聊天模式使用相同配置）
                from app.utils.config_resolve import resolve_agent_config
                agent_configs: Dict[str, Dict[str, Any]] = {}
                agent_types_seen = set()
                for st in sub_tasks:
                    for at in st.assigned_agents:
                        if at not in agent_types_seen:
                            agent_types_seen.add(at)
                            async with async_session() as cfg_db:
                                agent_configs[at] = await resolve_agent_config(at, cfg_db)
                logger.info("[Pipeline] Agent 配置已解析: %s", {k: v.get('model', '?') for k, v in agent_configs.items()})

                # 获取当前最大 seq
                async with async_session() as db:
                    result = await db.execute(
                        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.seq.desc())
                    )
                    last_msg = result.scalars().first()
                    current_seq = last_msg.seq if last_msg else 0

                # 保存用户消息
                current_seq += 1
                async with async_session() as db:
                    user_msg = ChatMessage(
                        session_id=session_id,
                        seq=current_seq,
                        role="user",
                        sender="user",
                        content=user_request,
                        metadata_json=json.dumps({"pipeline_id": pipeline_id, "mode": mode_value}),
                    )
                    db.add(user_msg)
                    await db.commit()

                # 流式执行流水线
                exec_result = await orchestrator.execute_pipeline_stream(pipeline, on_event, agent_configs)

                # 合成结果
                synthesis = await orchestrator.synthesize_results(user_request, sub_tasks)

                # 保存每个子任务的结果为 agent 消息
                async with async_session() as db:
                    for st in sub_tasks:
                        if st.status == 'completed' and st.result.get('data'):
                            current_seq += 1
                            agent_msg = ChatMessage(
                                session_id=session_id,
                                seq=current_seq,
                                role="agent",
                                sender=st.assigned_agents[0] if st.assigned_agents else 'unknown',
                                content=st.result.get('data', ''),
                                metadata_json=json.dumps({
                                    "pipeline_id": pipeline_id,
                                    "subtask_id": st.id,
                                    "stage": st.stage.value if hasattr(st.stage, 'value') else st.stage,
                                    "score": st.score,
                                }),
                            )
                            db.add(agent_msg)

                    # 保存合成结果
                    current_seq += 1
                    synthesis_msg = ChatMessage(
                        session_id=session_id,
                        seq=current_seq,
                        role="agent",
                        sender="orchestrator",
                        content=synthesis,
                        metadata_json=json.dumps({
                            "pipeline_id": pipeline_id,
                            "type": "synthesis",
                            "total_score": pipeline.total_score,
                        }),
                    )
                    db.add(synthesis_msg)

                    # 更新流水线状态
                    result = await db.execute(
                        select(Pipeline).where(Pipeline.id == pipeline_id)
                    )
                    db_pipeline = result.scalar_one_or_none()
                    if db_pipeline:
                        db_pipeline.status = 'completed'
                        db_pipeline.total_score = pipeline.total_score
                        db_pipeline.updated_at = datetime.now(timezone.utc)
                    await db.commit()

                # 发送完成事件
                await on_event('pipeline_complete', {
                    'pipeline_id': pipeline_id,
                    'total_score': pipeline.total_score,
                    'synthesis': synthesis,
                    'subtask_count': len(sub_tasks),
                })

            except Exception as e:
                logger.exception("流水线执行失败: %s", e)
                await on_event('pipeline_error', {'detail': str(e)})
                # 更新 DB 状态为 failed
                if pipeline_id:
                    try:
                        async with async_session() as db:
                            result = await db.execute(
                                select(Pipeline).where(Pipeline.id == pipeline_id)
                            )
                            db_pipeline = result.scalar_one_or_none()
                            if db_pipeline:
                                db_pipeline.status = 'failed'
                                db_pipeline.updated_at = datetime.now(timezone.utc)
                                await db.commit()
                    except Exception:
                        pass
            finally:
                await queue.put(None)  # 结束信号

        async def heartbeat():
            """每 15 秒发送心跳保持连接"""
            try:
                while True:
                    await asyncio.sleep(15)
                    await queue.put({'event': 'heartbeat', 'data': {}})
            except asyncio.CancelledError:
                pass

        # 启动后台任务和心跳
        pipeline_task = asyncio.create_task(run_pipeline())
        heartbeat_task = asyncio.create_task(heartbeat())

        try:
            while True:
                event = await queue.get()
                if event is None:
                    logger.info("[SSE] 流水线结束，关闭连接")
                    break
                sse_msg = f"event: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
                logger.debug("[SSE] 发送: %s", event['event'])
                yield sse_msg
        except Exception as e:
            logger.exception("[SSE] event_generator 异常: %s", e)
        finally:
            heartbeat_task.cancel()
            if not pipeline_task.done():
                pipeline_task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@pipeline_router.get("/{pipeline_id}")
async def get_pipeline(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取流水线状态

    Args:
        pipeline_id: 流水线 ID

    Returns:
        流水线详细信息，包含所有子任务状态
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator and db_pipeline.status in ('completed', 'failed'):
        del _active_orchestrators[pipeline_id]
        orchestrator = None

    sub_tasks = []
    total_score = 0.0
    scored_count = 0

    if orchestrator:
        pipeline_state = orchestrator.get_pipeline(pipeline_id)
        if pipeline_state:
            for st in pipeline_state.sub_tasks:
                sub_tasks.append(st.to_dict())
                if st.score is not None:
                    total_score += st.score
                    scored_count += 1

    checkpoint = db_pipeline.checkpoint_data
    if not sub_tasks and checkpoint.get('sub_tasks'):
        sub_tasks = checkpoint.get('sub_tasks', [])

    mode_def = PIPELINE_MODE_DEFINITIONS.get(db_pipeline.mode, PIPELINE_MODE_DEFINITIONS['standard'])
    stages = get_stages_for_mode(PipelineMode(db_pipeline.mode))

    return {
        "id": db_pipeline.id,
        "session_id": db_pipeline.session_id,
        "user_request": db_pipeline.user_request,
        "mode": db_pipeline.mode,
        "mode_name": mode_def.name,
        "current_stage": db_pipeline.current_stage,
        "stages": stages,
        "sub_tasks": sub_tasks,
        "total_score": total_score / scored_count if scored_count > 0 else db_pipeline.total_score,
        "status": db_pipeline.status,
        "created_at": db_pipeline.created_at.isoformat(),
        "updated_at": db_pipeline.updated_at.isoformat() if db_pipeline.updated_at else None,
    }


@pipeline_router.post("/{pipeline_id}/abort")
async def abort_pipeline(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    中止流水线

    Args:
        pipeline_id: 流水线 ID

    Returns:
        中止结果
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    db_pipeline.status = 'failed'
    db_pipeline.updated_at = datetime.now(timezone.utc)
    await db.commit()

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator:
        orchestrator.abort_pipeline(pipeline_id)
        del _active_orchestrators[pipeline_id]

    return {
        "id": pipeline_id,
        "status": "aborted",
        "message": "流水线已中止",
    }


@pipeline_router.post("/{pipeline_id}/skip-stage")
async def skip_stage(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    跳过当前阶段

    Args:
        pipeline_id: 流水线 ID

    Returns:
        跳过结果，包含新阶段信息
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    if db_pipeline.status != 'running':
        raise HTTPException(status_code=400, detail=f"流水线状态为 {db_pipeline.status}，无法跳过阶段")

    current_stage = db_pipeline.current_stage
    mode = PipelineMode(db_pipeline.mode)
    next_stage = get_next_stage(current_stage, mode)

    if next_stage is None:
        db_pipeline.status = 'completed'
        db_pipeline.updated_at = datetime.now(timezone.utc)
        await db.commit()
        return {
            "id": pipeline_id,
            "skipped": current_stage,
            "current_stage": None,
            "status": "completed",
            "message": "已是最后阶段，流水线已完成",
        }

    db_pipeline.current_stage = next_stage
    db_pipeline.updated_at = datetime.now(timezone.utc)
    await db.commit()

    transition_message = format_stage_transition(current_stage, next_stage)

    return {
        "id": pipeline_id,
        "skipped": current_stage,
        "current_stage": next_stage,
        "status": "running",
        "message": transition_message,
    }


@pipeline_router.post("/{pipeline_id}/human-review")
async def human_review(
    pipeline_id: str,
    body: dict = None,
    db: AsyncSession = Depends(get_db),
):
    """
    人工介入确认

    当流水线触发人工介入时，调用此接口确认或拒绝结果。

    Args:
        pipeline_id: 流水线 ID
        body: JSON body 包含 subtask_id, approved, feedback, modified_content

    Returns:
        确认结果
    """
    if not body:
        raise HTTPException(status_code=422, detail="Request body required")
    subtask_id = body.get("subtask_id", "")
    approved = body.get("approved", False)
    feedback = body.get("feedback", "")
    modified_content = body.get("modified_content", "")
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator is None:
        raise HTTPException(status_code=400, detail="流水线 orchestrator 实例不存在")

    pipeline_state = orchestrator.get_pipeline(pipeline_id)
    if pipeline_state is None:
        raise HTTPException(status_code=400, detail="流水线状态不存在")

    target_subtask = None
    for st in pipeline_state.sub_tasks:
        if st.id == subtask_id:
            target_subtask = st
            break

    if target_subtask is None:
        raise HTTPException(status_code=404, detail=f"子任务 {subtask_id} 不存在")

    if approved:
        target_subtask.status = 'completed'
        if modified_content:
            from app.agents.orchestrator import TaskArtifact
            artifact = TaskArtifact(
                type_='doc',
                content=modified_content,
                summary=modified_content[:200],
            )
            target_subtask.artifacts.append(artifact)
            target_subtask.result = {'data': modified_content}
        target_subtask.score = 10.0
        db_pipeline.status = 'running'
        message = "人工确认通过，继续执行流水线"
    else:
        target_subtask.status = 'escalated'
        target_subtask.error = feedback or "人工拒绝"
        db_pipeline.status = 'failed'
        message = f"人工拒绝: {feedback}"

    db_pipeline.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return {
        "id": pipeline_id,
        "subtask_id": subtask_id,
        "approved": approved,
        "feedback": feedback,
        "status": db_pipeline.status,
        "message": message,
    }


@pipeline_router.post("/{pipeline_id}/resume")
async def resume_pipeline(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    从断点恢复流水线执行

    Args:
        pipeline_id: 流水线 ID

    Returns:
        恢复结果
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    result = await db.execute(
        select(PipelineCheckpoint)
        .where(PipelineCheckpoint.pipeline_id == pipeline_id)
        .order_by(desc(PipelineCheckpoint.version))
    )
    latest_checkpoint = result.scalar_one_or_none()

    if latest_checkpoint is None:
        raise HTTPException(status_code=400, detail="没有找到可用的断点")

    checkpoint_data = {
        'stage': latest_checkpoint.stage,
        'sub_tasks': latest_checkpoint.sub_tasks,
        'status': latest_checkpoint.status,
        'total_score': latest_checkpoint.total_score,
    }

    orchestrator = OrchestratorAgent()
    loaded = orchestrator.load_pipeline_checkpoint(pipeline_id, checkpoint_data)

    if loaded:
        _active_orchestrators[pipeline_id] = orchestrator
        db_pipeline.status = 'running'
        db_pipeline.updated_at = datetime.now(timezone.utc)
        await db.commit()

        return {
            "id": pipeline_id,
            "status": "resumed",
            "restored_from_version": latest_checkpoint.version,
            "current_stage": latest_checkpoint.stage,
            "message": "流水线已从断点恢复",
        }
    else:
        raise HTTPException(status_code=500, detail="恢复流水线状态失败")


@pipeline_router.get("/{pipeline_id}/history")
async def get_pipeline_history(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取流水线执行历史（所有断点）

    Args:
        pipeline_id: 流水线 ID

    Returns:
        断点历史列表
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    result = await db.execute(
        select(PipelineCheckpoint)
        .where(PipelineCheckpoint.pipeline_id == pipeline_id)
        .order_by(desc(PipelineCheckpoint.version))
    )
    checkpoints = result.scalars().all()

    return {
        "pipeline_id": pipeline_id,
        "checkpoints": [
            {
                "version": cp.version,
                "stage": cp.stage,
                "status": cp.status,
                "total_score": cp.total_score,
                "created_at": cp.created_at.isoformat() if cp.created_at else None,
            }
            for cp in checkpoints
        ],
    }


@pipeline_router.post("/{pipeline_id}/checkpoint")
async def save_checkpoint(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    手动保存当前断点

    Args:
        pipeline_id: 流水线 ID

    Returns:
        保存结果
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator is None:
        raise HTTPException(status_code=400, detail="流水线 orchestrator 实例不存在")

    pipeline_state = orchestrator.get_pipeline(pipeline_id)
    if pipeline_state is None:
        raise HTTPException(status_code=400, detail="流水线状态不存在")

    current_max_version = 0
    for cp in db_pipeline.checkpoints:
        if cp.version > current_max_version:
            current_max_version = cp.version

    new_version = current_max_version + 1

    checkpoint = PipelineCheckpoint(
        pipeline_id=pipeline_id,
        version=new_version,
        stage=pipeline_state.stage.value if hasattr(pipeline_state.stage, 'value') else pipeline_state.stage,
        sub_tasks_json=json.dumps([st.to_dict() for st in pipeline_state.sub_tasks], ensure_ascii=False),
        status=pipeline_state.status,
        total_score=pipeline_state.total_score,
        checkpoint_metadata_json=json.dumps({
            'saved_at': datetime.now(timezone.utc).isoformat(),
            'user_initiated': True,
        }, ensure_ascii=False),
    )
    db.add(checkpoint)

    db_pipeline.current_stage = pipeline_state.stage.value if hasattr(pipeline_state.stage, 'value') else pipeline_state.stage
    db_pipeline.status = pipeline_state.status
    db_pipeline.total_score = pipeline_state.total_score
    db_pipeline.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(checkpoint)

    return {
        "id": pipeline_id,
        "version": new_version,
        "stage": checkpoint.stage,
        "status": checkpoint.status,
        "message": f"断点已保存 (v{new_version})",
    }


# ============== 调试模式端点 ==============

# 内存中存储断点配置
_pipeline_breakpoints: Dict[str, Dict[str, Any]] = {}


@pipeline_router.post("/{pipeline_id}/debug/start")
async def debug_start_pipeline(
    pipeline_id: str,
    session_id: str,
    user_request: str,
    mode: str = "auto",
    quality_threshold: float = 6.0,
    max_retries: int = 2,
    db: AsyncSession = Depends(get_db),
):
    """
    以调试模式启动流水线（仅调试模式可用）

    流水线将在第一个子任务前暂停，等待单步或继续指令。
    """
    from app.config import settings as _cfg
    if not _cfg.debug:
        raise HTTPException(status_code=404, detail="Not found")
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    if mode == "auto":
        detected_mode = detect_complexity(user_request)
        mode_value = detected_mode.value
    else:
        if mode not in ['flash', 'standard', 'enterprise']:
            raise HTTPException(status_code=400, detail=f"无效的模式: {mode}")
        mode_value = mode
        detected_mode = PipelineMode(mode_value)

    orchestrator = OrchestratorAgent(config={
        'quality_threshold': quality_threshold,
        'max_retries': max_retries,
        'mode': mode_value,
    })
    pipeline_id_full = f"pipeline_{session_id}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    _active_orchestrators[pipeline_id_full] = orchestrator

    db_pipeline = Pipeline(
        id=pipeline_id_full,
        session_id=session_id,
        user_request=user_request,
        mode=mode_value,
        current_stage='analyze',
        status='paused',
    )
    db.add(db_pipeline)
    await db.commit()
    await db.refresh(db_pipeline)

    _pipeline_breakpoints[pipeline_id_full] = {
        'debug_mode': True,
        'breakpoints': set(),
        'step_mode': True,
        'execution_pointer': {'stage_idx': 0, 'subtask_idx': 0},
    }

    stages = get_stages_for_mode(detected_mode)
    mode_def = PIPELINE_MODE_DEFINITIONS.get(mode_value, PIPELINE_MODE_DEFINITIONS['standard'])

    return {
        "id": pipeline_id_full,
        "session_id": session_id,
        "mode": mode_value,
        "mode_name": mode_def.name,
        "stages": stages,
        "status": "paused",
        "debug_mode": True,
        "message": "调试模式已启动，流水线已暂停。使用 /step 单步执行或 /continue 继续运行。",
    }


@pipeline_router.post("/{pipeline_id}/breakpoint")
async def set_breakpoint(
    pipeline_id: str,
    stage: Optional[str] = None,
    subtask_id: Optional[str] = None,
    enabled: bool = True,
):
    """
    设置或移除断点

    Args:
        pipeline_id: 流水线 ID
        stage: 阶段名称（在该阶段开始前暂停）
        subtask_id: 子任务 ID（在该子任务执行前暂停）
        enabled: True=设置断点，False=移除断点
    """
    if pipeline_id not in _pipeline_breakpoints:
        _pipeline_breakpoints[pipeline_id] = {
            'debug_mode': True,
            'breakpoints': set(),
            'step_mode': False,
            'execution_pointer': {'stage_idx': 0, 'subtask_idx': 0},
        }

    bp = _pipeline_breakpoints[pipeline_id]
    target = stage or subtask_id
    if not target:
        raise HTTPException(status_code=400, detail="必须指定 stage 或 subtask_id")

    if enabled:
        bp['breakpoints'].add(target)
    else:
        bp['breakpoints'].discard(target)

    return {
        "id": pipeline_id,
        "target": target,
        "enabled": enabled,
        "breakpoints": list(bp['breakpoints']),
        "message": f"断点{'已设置' if enabled else '已移除'}: {target}",
    }


@pipeline_router.post("/{pipeline_id}/step")
async def step_pipeline(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    单步执行：执行下一个子任务后暂停

    Returns:
        执行结果和当前状态
    """
    result = await db.execute(select(Pipeline).where(Pipeline.id == pipeline_id))
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    if db_pipeline.status not in ('paused', 'running'):
        raise HTTPException(status_code=400, detail=f"流水线状态为 {db_pipeline.status}，无法单步执行")

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator is None:
        raise HTTPException(status_code=400, detail="流水线 orchestrator 实例不存在")

    pipeline_state = orchestrator.get_pipeline(pipeline_id)
    if pipeline_state is None:
        raise HTTPException(status_code=400, detail="流水线状态不存在")

    # 找到下一个待执行的子任务
    stages = get_stages_for_mode(pipeline_state.mode)
    debug_info = _pipeline_breakpoints.get(pipeline_id, {})
    pointer = debug_info.get('execution_pointer', {'stage_idx': 0, 'subtask_idx': 0})

    executed_subtask = None
    execution_result = None

    for si in range(pointer['stage_idx'], len(stages)):
        stage_key = stages[si]
        stage_subtasks = [st for st in pipeline_state.sub_tasks if st.stage.value == stage_key]
        start_idx = pointer['subtask_idx'] if si == pointer['stage_idx'] else 0

        for ti in range(start_idx, len(stage_subtasks)):
            subtask = stage_subtasks[ti]
            if subtask.status in ('completed', 'escalated'):
                continue

            # 执行这个子任务
            pipeline_state.stage = PipelineStage(stage_key)
            pipeline_state.current_sub_task_id = subtask.id
            db_pipeline.current_stage = stage_key

            await orchestrator.dispatch_subtask(subtask)
            score_result = await orchestrator.score_output(subtask)
            action = await orchestrator.retry_or_escalate(subtask, score_result)

            if action == 'retry':
                await orchestrator.dispatch_subtask(subtask)
                score_result = await orchestrator.score_output(subtask)

            executed_subtask = subtask
            execution_result = subtask.to_dict()

            # 更新指针
            next_subtask_idx = ti + 1
            next_stage_idx = si
            if next_subtask_idx >= len(stage_subtasks):
                next_subtask_idx = 0
                next_stage_idx = si + 1

            debug_info['execution_pointer'] = {
                'stage_idx': next_stage_idx,
                'subtask_idx': next_subtask_idx,
            }

            # 检查是否需要人工介入
            if subtask.status == SubTaskStatus.ESCALATED:
                db_pipeline.status = 'awaiting_review'
                db_pipeline.updated_at = datetime.now(timezone.utc)
                await db.commit()
                return {
                    "id": pipeline_id,
                    "action": "escalated",
                    "subtask": execution_result,
                    "current_stage": stage_key,
                    "status": "awaiting_review",
                    "message": f"子任务需要人工介入: {subtask.description}",
                }

            # 检查是否是最后一个子任务
            is_last = (next_stage_idx >= len(stages))
            db_pipeline.status = 'paused' if not is_last else 'completed'
            db_pipeline.updated_at = datetime.now(timezone.utc)
            await db.commit()

            return {
                "id": pipeline_id,
                "action": "stepped",
                "subtask": execution_result,
                "current_stage": stage_key,
                "status": db_pipeline.status,
                "message": f"已执行子任务: {subtask.description[:60]}",
            }

    # 所有子任务都已完成
    db_pipeline.status = 'completed'
    pipeline_state.status = 'completed'
    db_pipeline.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return {
        "id": pipeline_id,
        "action": "completed",
        "current_stage": None,
        "status": "completed",
        "message": "所有子任务已执行完毕，流水线完成",
    }


@pipeline_router.post("/{pipeline_id}/continue")
async def continue_pipeline(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    继续执行：运行到下一个断点或完成

    Returns:
        执行结果
    """
    result = await db.execute(select(Pipeline).where(Pipeline.id == pipeline_id))
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    if db_pipeline.status not in ('paused', 'running'):
        raise HTTPException(status_code=400, detail=f"流水线状态为 {db_pipeline.status}，无法继续")

    orchestrator = _active_orchestrators.get(pipeline_id)
    if orchestrator is None:
        raise HTTPException(status_code=400, detail="orchestrator 不存在")

    pipeline_state = orchestrator.get_pipeline(pipeline_id)
    if pipeline_state is None:
        raise HTTPException(status_code=400, detail="流水线状态不存在")

    debug_info = _pipeline_breakpoints.get(pipeline_id, {})
    breakpoints = debug_info.get('breakpoints', set())
    pointer = debug_info.get('execution_pointer', {'stage_idx': 0, 'subtask_idx': 0})
    stages = get_stages_for_mode(pipeline_state.mode)

    executed_results = []

    for si in range(pointer['stage_idx'], len(stages)):
        stage_key = stages[si]

        # 检查阶段断点
        if stage_key in breakpoints and si >= pointer['stage_idx']:
            db_pipeline.status = 'paused'
            db_pipeline.current_stage = stage_key
            debug_info['execution_pointer'] = {'stage_idx': si, 'subtask_idx': 0}
            db_pipeline.updated_at = datetime.now(timezone.utc)
            await db.commit()
            return {
                "id": pipeline_id,
                "action": "breakpoint_hit",
                "hit_at": stage_key,
                "executed": executed_results,
                "status": "paused",
                "message": f"命中断点: 阶段 {stage_key}",
            }

        stage_subtasks = [st for st in pipeline_state.sub_tasks if st.stage.value == stage_key]
        start_idx = pointer['subtask_idx'] if si == pointer['stage_idx'] else 0

        pipeline_state.stage = PipelineStage(stage_key)

        for ti in range(start_idx, len(stage_subtasks)):
            subtask = stage_subtasks[ti]
            if subtask.status in ('completed', 'escalated'):
                continue

            # 检查子任务断点
            if subtask.id in breakpoints:
                db_pipeline.status = 'paused'
                debug_info['execution_pointer'] = {'stage_idx': si, 'subtask_idx': ti}
                db_pipeline.updated_at = datetime.now(timezone.utc)
                await db.commit()
                return {
                    "id": pipeline_id,
                    "action": "breakpoint_hit",
                    "hit_at": subtask.id,
                    "executed": executed_results,
                    "status": "paused",
                    "message": f"命中断点: 子任务 {subtask.description[:40]}",
                }

            pipeline_state.current_sub_task_id = subtask.id
            await orchestrator.dispatch_subtask(subtask)
            score_result = await orchestrator.score_output(subtask)
            action = await orchestrator.retry_or_escalate(subtask, score_result)

            if action == 'retry':
                await orchestrator.dispatch_subtask(subtask)
                score_result = await orchestrator.score_output(subtask)

            executed_results.append(subtask.to_dict())

            if subtask.status == SubTaskStatus.ESCALATED:
                db_pipeline.status = 'awaiting_review'
                db_pipeline.updated_at = datetime.now(timezone.utc)
                await db.commit()
                return {
                    "id": pipeline_id,
                    "action": "escalated",
                    "subtask": subtask.to_dict(),
                    "executed": executed_results,
                    "status": "awaiting_review",
                    "message": f"子任务需要人工介入",
                }

        # 更新指针到下一个阶段
        debug_info['execution_pointer'] = {'stage_idx': si + 1, 'subtask_idx': 0}

    # 全部完成
    db_pipeline.status = 'completed'
    pipeline_state.status = 'completed'
    pipeline_state.total_score = sum(
        st.score for st in pipeline_state.sub_tasks if st.score is not None
    ) / max(1, sum(1 for st in pipeline_state.sub_tasks if st.score is not None))
    db_pipeline.total_score = pipeline_state.total_score
    db_pipeline.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return {
        "id": pipeline_id,
        "action": "completed",
        "executed": executed_results,
        "status": "completed",
        "total_score": pipeline_state.total_score,
        "message": "流水线执行完成",
    }


@pipeline_router.get("/{pipeline_id}/variables")
async def get_pipeline_variables(pipeline_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取流水线当前变量状态（调试用）

    Returns:
        当前阶段、子任务列表、执行结果、产物等
    """
    result = await db.execute(select(Pipeline).where(Pipeline.id == pipeline_id))
    db_pipeline = result.scalar_one_or_none()
    if db_pipeline is None:
        raise HTTPException(status_code=404, detail="流水线不存在")

    orchestrator = _active_orchestrators.get(pipeline_id)
    debug_info = _pipeline_breakpoints.get(pipeline_id, {})
    pointer = debug_info.get('execution_pointer', {})
    breakpoints = list(debug_info.get('breakpoints', set()))

    variables = {
        "pipeline_id": pipeline_id,
        "status": db_pipeline.status,
        "current_stage": db_pipeline.current_stage,
        "mode": db_pipeline.mode,
        "debug_mode": debug_info.get('debug_mode', False),
        "breakpoints": breakpoints,
        "execution_pointer": pointer,
        "sub_tasks": [],
        "current_subtask": None,
        "history": [],
    }

    if orchestrator:
        pipeline_state = orchestrator.get_pipeline(pipeline_id)
        if pipeline_state:
            variables["sub_tasks"] = [st.to_dict() for st in pipeline_state.sub_tasks]
            variables["total_score"] = pipeline_state.total_score

            if pipeline_state.current_sub_task_id:
                for st in pipeline_state.sub_tasks:
                    if st.id == pipeline_state.current_sub_task_id:
                        variables["current_subtask"] = st.to_dict()
                        break

            if pipeline_state.history:
                variables["history"] = pipeline_state.history[-20:]

    return variables
