"""
SaveAgent: 数据保存 Agent

将上游数据保存到本地文件（JSON / 文本）。
"""
import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, Optional

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.save")


@AgentRegistry.register
class SaveAgent(BaseAgent):
    """数据保存 Agent：将数据写入本地文件"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.output_dir = os.environ.get("SAVE_DIR", "outputs")

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        filename = config.get("filename", "output_{}.json".format(node_id))
        fmt = config.get("format", "json")  # json 或 text

        # 收集要保存的数据
        save_data = {}
        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    save_data[src_id] = src_output.get("data", src_output)
                else:
                    save_data[src_id] = src_output
        else:
            save_data = {"message": config.get("message", "无数据")}

        # 确保输出目录存在
        os.makedirs(self.output_dir, exist_ok=True)

        filepath = os.path.join(self.output_dir, filename)

        try:
            if fmt == "json":
                content = json.dumps(save_data, ensure_ascii=False, indent=2)
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(content)
            else:
                # 文本格式
                lines = []
                for key, value in save_data.items():
                    lines.append("{}: {}".format(key, value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)))
                content = "\n".join(lines)
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(content)

            logger.info("node [%s] 已保存到: %s (%d 字节)", node_id, filepath, len(content))

            return {
                "node_id": node_id,
                "node_type": "save",
                "status": "completed",
                "data": "已保存到 {}".format(filepath),
                "filepath": filepath,
                "size": len(content),
            }

        except Exception as e:
            error_msg = "保存失败: {}".format(e)
            logger.error("node [%s] %s", node_id, error_msg)
            return {
                "node_id": node_id,
                "node_type": "save",
                "status": "failed",
                "error": error_msg,
                "data": None,
            }
