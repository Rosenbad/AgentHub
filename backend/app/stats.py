"""
Agent 调用统计工具：记录每次 Agent 调用的耗时、成功/失败、Token 消耗
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_stats import AgentStats

logger = logging.getLogger("agenthub.stats")


async def record_agent_call(
    db: AsyncSession,
    agent_type: str,
    duration_ms: float,
    success: bool,
    token_usage: int = 0,
):
    """记录一次 Agent 调用到数据库"""
    try:
        result = await db.execute(select(AgentStats).where(AgentStats.agent_type == agent_type))
        stats = result.scalar_one_or_none()
        if stats is None:
            stats = AgentStats(agent_type=agent_type)
            db.add(stats)
        stats.call_count += 1
        stats.total_duration_ms += int(duration_ms)
        if success:
            stats.success_count += 1
        else:
            stats.fail_count += 1
        stats.token_usage += token_usage
        stats.last_called_at = datetime.now(timezone.utc)
        await db.commit()
    except Exception as e:
        logger.warning("Failed to record stats for %s: %s", agent_type, e)
