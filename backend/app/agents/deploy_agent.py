"""
DeployAgent: 一键部署 Agent

提供简单的一键部署功能：
1. 将代码导出到部署目录
2. 支持静态网站部署（HTML/JS/CSS）
3. 生成访问 URL
4. 提供部署状态和日志
"""
import json
import logging
import os
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.deploy")

# 部署根目录
DEPLOY_ROOT = os.environ.get("DEPLOY_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "deployments"))


@AgentRegistry.register
class DeployAgent(BaseAgent):
    """部署 Agent：一键部署代码到本地环境"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.deploy_root = config.get("deploy_dir") or DEPLOY_ROOT

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行部署"""
        # 收集要部署的内容
        deploy_content = config.get("content", "")
        deploy_type = config.get("deploy_type", "static")  # static / script
        deploy_name = config.get("name", "app_{}".format(str(uuid.uuid4())[:8]))

        # 从上游数据中提取代码
        if not deploy_content and input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    data = src_output.get("data", "")
                    if isinstance(data, dict):
                        code_blocks = data.get("code_blocks", [])
                        if code_blocks:
                            deploy_content = "\n".join(
                                b.get("code", "") for b in code_blocks
                            )
                            break
                        html_content = data.get("html", "")
                        if html_content:
                            deploy_content = html_content
                            break
                        response = data.get("response", "")
                        if response:
                            deploy_content = response
                            break
                    elif isinstance(data, str):
                        deploy_content = data
                    if deploy_content:
                        break

        if not deploy_content:
            deploy_content = config.get("message", "<!-- 空部署 -->")

        # 创建部署目录
        deploy_id = str(uuid.uuid4())[:8]
        deploy_dir = os.path.join(self.deploy_root, "{}_{}".format(deploy_name, deploy_id))
        os.makedirs(deploy_dir, exist_ok=True)

        try:
            if deploy_type == "static":
                # 静态网站部署
                index_path = os.path.join(deploy_dir, "index.html")
                with open(index_path, "w", encoding="utf-8") as f:
                    f.write(deploy_content)

                # 生成一个简单的访问页（在实际环境中，这里会启动一个本地服务器）
                access_url = "file://{}".format(index_path)

                logger.info("DeployAgent [%s] 静态部署完成: %s", node_id, deploy_dir)

                return {
                    "node_id": node_id,
                    "node_type": "deploy",
                    "status": "completed",
                    "data": {
                        "deploy_id": deploy_id,
                        "deploy_name": deploy_name,
                        "deploy_type": "static",
                        "access_url": access_url,
                        "deploy_dir": deploy_dir,
                        "files": ["index.html"],
                        "message": "静态部署完成！",
                    },
                }

            elif deploy_type == "script":
                # 脚本部署
                script_path = os.path.join(deploy_dir, "deploy.sh")
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write("#!/bin/bash\n")
                    f.write("# Deployed by AgentHub DeployAgent at {}\n".format(datetime.now(timezone.utc).isoformat()))
                    f.write(deploy_content)

                os.chmod(script_path, 0o755)

                logger.info("DeployAgent [%s] 脚本部署完成: %s", node_id, deploy_dir)

                return {
                    "node_id": node_id,
                    "node_type": "deploy",
                    "status": "completed",
                    "data": {
                        "deploy_id": deploy_id,
                        "deploy_name": deploy_name,
                        "deploy_type": "script",
                        "script_path": script_path,
                        "deploy_dir": deploy_dir,
                        "files": ["deploy.sh"],
                        "message": "脚本部署完成！可使用 bash {} 执行".format(script_path),
                    },
                }

            else:
                return {
                    "node_id": node_id,
                    "node_type": "deploy",
                    "status": "failed",
                    "data": None,
                    "error": "不支持的部署类型: {}".format(deploy_type),
                }

        except Exception as e:
            logger.exception("DeployAgent [%s] failed", node_id)
            return {
                "node_id": node_id,
                "node_type": "deploy",
                "status": "failed",
                "error": str(e),
                "data": None,
            }

    async def chat(self, message: str, history: Optional[List[dict]] = None) -> str:
        """聊天接口"""
        # 解析用户请求中的部署类型
        deploy_type = "static"
        if "脚本" in message or "script" in message.lower():
            deploy_type = "script"

        result = await self.execute(
            node_id="chat",
            config={"message": message, "deploy_type": deploy_type, "name": "chat_deploy"},
            input_data=None,
        )
        data = result.get("data", {})
        if isinstance(data, dict):
            access_url = data.get("access_url", data.get("script_path", ""))
            files = data.get("files", [])
            deploy_dir = data.get("deploy_dir", "")
            # 存储结构化元数据供 chat router 读取
            self.last_extra_meta = {
                "block_type": "deploy",
                "access_url": access_url,
                "deploy_dir": deploy_dir,
                "files": files,
                "deploy_type": data.get("deploy_type", deploy_type),
            }
            return "✅ 部署成功！\n\n- 类型: {}\n- 目录: {}\n- 文件: {}\n- 访问: {}".format(
                data.get("deploy_type", "?"),
                deploy_dir,
                ", ".join(files),
                access_url,
            )
        self.last_extra_meta = {}
        return "部署失败: {}".format(result.get("error", "未知错误"))

    async def chat_stream(self, message: str, history: Optional[List[dict]] = None):
        """流式聊天接口"""
        result = await self.chat(message, history)
        yield result
