"""
多 Agent 协商 API 路由

提供多方案生成、评分择优、方案融合等协商功能。
"""
import json
import logging
import asyncio
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from app.config import settings as _cfg
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.agents.negotiation import NegotiationProtocol, NegotiationStrategy, TASK_TYPE_PRESETS

logger = logging.getLogger("agenthub.negotiation")
negotiation_router = APIRouter()


class NegotiateRequest(BaseModel):
    task: str = Field(..., description="任务描述")
    agent_types: List[str] = Field(default_factory=list, description="参与协商的 Agent 类型列表")
    task_type: Optional[str] = Field(default=None, description="任务类型，自动匹配 Agent 组合: frontend/backend/fullstack/research/content/data/translate/deploy")
    strategy: str = Field(default="best_of_n", description="协商策略: best_of_n, merge, debate, chain")
    max_rounds: int = Field(default=3, description="最大轮次（debate 模式用）")
    max_total_tokens: int = Field(default=0, description="总 token 预算上限（0=不限制），超出时提前终止协商")


class NegotiationResponse(BaseModel):
    id: str
    strategy: str
    task: str
    proposals: list
    winner: Optional[dict] = None
    merged_output: Optional[str] = None
    conflict_files: list
    rounds: int
    total_tokens: int
    duration_ms: float


@negotiation_router.get("/presets")
async def get_presets():
    """获取任务类型预设"""
    return TASK_TYPE_PRESETS


@negotiation_router.get("/capabilities")
async def get_capabilities():
    """获取所有 Agent 的能力标签"""
    from app.agents.registry import AgentRegistry
    return AgentRegistry.list_with_capabilities()


@negotiation_router.get("/auto-select/{task_description}")
async def auto_select_agents_for_task(task_description: str):
    """根据任务描述自动推荐 Agent 组合"""
    from app.agents.negotiation import auto_select_agents
    return {"agents": auto_select_agents(task_description)}


@negotiation_router.get("/debug/config")
async def debug_config():
    """调试：查看协商配置是否生效（仅调试模式可用）"""
    if not _cfg.debug:
        raise HTTPException(status_code=404, detail="Not found")
    protocol = NegotiationProtocol()
    config = await protocol._resolve_agent_config("llm")
    config['max_tokens'] = max(config.get('max_tokens', 0), 16384)
    config['timeout'] = max(config.get('timeout', 0), 600)
    return {
        "version": "negotiation-v4",
        "resolved_config": {k: v for k, v in config.items() if k != 'api_key'},
        "defaults": {"max_tokens_min": 16384, "timeout_min": 600},
    }


@negotiation_router.get("/debug/circuit-breaker")
async def circuit_breaker_status():
    """查看 Agent 熔断器状态（仅调试模式可用）"""
    if not _cfg.debug:
        raise HTTPException(status_code=404, detail="Not found")
    from app.utils.circuit_breaker import agent_circuit_breaker
    return agent_circuit_breaker.get_status()


@negotiation_router.post("/negotiate", response_model=NegotiationResponse)
async def run_negotiation(request: NegotiateRequest):
    """
    执行多 Agent 协商

    将任务分发给多个 Agent，收集方案后评分择优或融合。
    """
    # 解析 agent 组合：task_type 优先，否则用 agent_types
    agent_types = request.agent_types
    if request.task_type:
        preset = TASK_TYPE_PRESETS.get(request.task_type)
        if preset:
            agent_types = preset
        else:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的任务类型: {request.task_type}，可选: {', '.join(TASK_TYPE_PRESETS.keys())}"
            )

    if len(agent_types) < 2:
        raise HTTPException(status_code=400, detail="至少需要 2 个 Agent 参与协商")

    try:
        strategy = NegotiationStrategy(request.strategy)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的协商策略: {request.strategy}，可选: best_of_n, merge, debate, chain"
        )

    try:
        protocol = NegotiationProtocol()  # adapter 从 DB 延迟解析

        result = await protocol.negotiate(
            task=request.task,
            agent_types=agent_types,
            strategy=strategy,
            max_rounds=request.max_rounds,
            max_total_tokens=request.max_total_tokens,
        )

        return NegotiationResponse(**result.to_dict())

    except Exception as e:
        logger.exception("协商执行失败: %s", e)
        raise HTTPException(status_code=500, detail=f"协商执行失败: {str(e)}")


@negotiation_router.post("/negotiate/stream")
async def run_negotiation_stream(request: NegotiateRequest):
    """
    执行多 Agent 协商（SSE 流式返回进度）

    实时推送协商过程中的每个阶段和事件。
    """
    # 解析 agent 组合
    agent_types = request.agent_types
    if request.task_type:
        preset = TASK_TYPE_PRESETS.get(request.task_type)
        if preset:
            agent_types = preset
        else:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的任务类型: {request.task_type}，可选: {', '.join(TASK_TYPE_PRESETS.keys())}"
            )

    if len(agent_types) < 2:
        raise HTTPException(status_code=400, detail="至少需要 2 个 Agent 参与协商")

    try:
        strategy = NegotiationStrategy(request.strategy)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的协商策略: {request.strategy}，可选: best_of_n, merge, debate, chain"
        )

    async def event_generator():
        """SSE 事件生成器"""
        queue = asyncio.Queue()

        async def on_progress(event_type: str, data: dict):
            if event_type not in ('heartbeat', 'agent_content'):
                logger.info("[SSE] on_progress: event=%s, data_keys=%s", event_type, list(data.keys()))
            await queue.put({'event': event_type, 'data': data})

        async def run_protocol():
            try:
                protocol = NegotiationProtocol()
                await protocol.negotiate(
                    task=request.task,
                    agent_types=agent_types,
                    strategy=strategy,
                    max_rounds=request.max_rounds,
                    max_total_tokens=request.max_total_tokens,
                    on_progress=on_progress,
                )
            except Exception as e:
                logger.exception("协商流式执行失败: %s", e)
                await queue.put({'event': 'error', 'data': {'message': str(e)}})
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
        protocol_task = asyncio.create_task(run_protocol())
        heartbeat_task = asyncio.create_task(heartbeat())

        try:
            event_count = 0
            while True:
                event = await queue.get()
                if event is None:
                    break
                # 跳过心跳事件的日志
                if event['event'] != 'heartbeat':
                    event_count += 1
                    logger.info("[SSE] Yielding event #%d: %s", event_count, event['event'])
                yield f"event: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
            logger.info("[SSE] Stream finished, total events: %d", event_count)
        finally:
            heartbeat_task.cancel()
            if not protocol_task.done():
                protocol_task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
