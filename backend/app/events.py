"""
工作流执行事件管理器：支持 SSE 实时推送
"""
import asyncio
import json
import logging
from typing import Dict, List, Optional

logger = logging.getLogger("agenthub.events")


class RunEventManager:
    """
    管理每个 run 的 SSE 订阅者队列。
    每个 run_id 对应多个订阅者（async Queue），事件发布后推送给所有订阅者。
    """

    _subscribers: Dict[str, List[asyncio.Queue]] = {}

    @classmethod
    def subscribe(cls, run_id: str) -> asyncio.Queue:
        """订阅某 run 的事件流，返回一个 async Queue"""
        if run_id not in cls._subscribers:
            cls._subscribers[run_id] = []
        queue: asyncio.Queue = asyncio.Queue()
        cls._subscribers[run_id].append(queue)
        logger.info("Event subscriber added for run %s (total: %d)", run_id, len(cls._subscribers[run_id]))
        return queue

    @classmethod
    def unsubscribe(cls, run_id: str, queue: asyncio.Queue):
        """取消订阅"""
        if run_id in cls._subscribers:
            cls._subscribers[run_id] = [q for q in cls._subscribers[run_id] if q is not queue]
            if not cls._subscribers[run_id]:
                del cls._subscribers[run_id]

    @classmethod
    async def publish(cls, run_id: str, event: str, data: dict):
        """发布事件到所有订阅者"""
        if run_id not in cls._subscribers:
            return
        payload = {"event": event, "data": data}
        logger.debug("Publish event %s for run %s: %s", event, run_id, data)
        for queue in cls._subscribers[run_id]:
            await queue.put(payload)

    @classmethod
    async def publish_node_start(cls, run_id: str, node_id: str, node_type: str):
        """节点开始执行"""
        await cls.publish(run_id, "node_start", {"node_id": node_id, "node_type": node_type})

    @classmethod
    async def publish_node_done(cls, run_id: str, node_id: str, node_type: str, output: dict):
        """节点执行完成"""
        await cls.publish(run_id, "node_done", {
            "node_id": node_id,
            "node_type": node_type,
            "status": output.get("status", "completed"),
            "summary": str(output.get("data", ""))[:200],
        })

    @classmethod
    async def publish_node_error(cls, run_id: str, node_id: str, node_type: str, error: str):
        """节点执行失败"""
        await cls.publish(run_id, "node_error", {
            "node_id": node_id,
            "node_type": node_type,
            "error": str(error),
        })

    @classmethod
    async def publish_run_done(cls, run_id: str, status: str):
        """执行完成"""
        await cls.publish(run_id, "run_done", {"status": status})
        # 清理所有订阅者
        if run_id in cls._subscribers:
            for q in cls._subscribers[run_id]:
                await q.put(None)  # sentinel 表示流结束
            del cls._subscribers[run_id]

    @classmethod
    def cleanup(cls, run_id: str):
        """清理订阅者"""
        if run_id in cls._subscribers:
            del cls._subscribers[run_id]
            logger.info("Cleaned up subscribers for run %s", run_id)
