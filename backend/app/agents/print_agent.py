"""
PrintAgent: 日志输出 Agent（最简实现，直接打印信息到控制台）
"""
import json
import logging
from typing import Dict, Any, Optional

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.print")


@AgentRegistry.register
class PrintAgent(BaseAgent):
    """日志输出 Agent：将输入数据打印到控制台"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.config = config or {}

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        message = config.get("message", "无消息")
        logger.info("node [%s]: %s", node_id, message)

        output_text = message
        if input_data:
            upstream_summary = {}
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_summary[src_id] = src_output.get("data", str(src_output)[:100])
                else:
                    upstream_summary[src_id] = str(src_output)[:100]
            logger.info("node [%s] 上游输入: %s", node_id, json.dumps(upstream_summary, ensure_ascii=False))
            output_text += " | 收到上游: {}".format(list(input_data.keys()))

        return {
            "node_id": node_id,
            "node_type": "print",
            "status": "completed",
            "data": output_text,
        }
