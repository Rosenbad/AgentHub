"""
PreviewAgent: 网页预览 Agent

将 HTML/Markdown 内容渲染为网页预览，支持：
- HTML 代码渲染为实时网页
- Markdown 转换为 HTML 渲染
- 提供预览 URL 或直接返回渲染后的内容
"""
import json
import logging
import os
import uuid
from typing import Dict, Any, Optional, List

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.preview")

# 预览文件存储目录
PREVIEW_DIR = os.environ.get("PREVIEW_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "previews"))


@AgentRegistry.register
class PreviewAgent(BaseAgent):
    """网页预览 Agent：将代码渲染为可预览的网页"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.preview_dir = config.get("preview_dir") or PREVIEW_DIR

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行网页预览生成"""
        content = config.get("content", "")
        content_type = config.get("content_type", "html")  # html / markdown / text
        filename = config.get("filename", "")

        # 如果上游有数据
        if not content and input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    data = src_output.get("data", "")
                    if isinstance(data, dict):
                        # 尝试从 code_blocks 提取
                        code_blocks = data.get("code_blocks", [])
                        if code_blocks:
                            content = code_blocks[0].get("code", "")
                            content_type = code_blocks[0].get("lang", "html")
                            break
                        content = data.get("response", str(data))
                    elif isinstance(data, str):
                        content = data
                    if content:
                        break

        if not content:
            content = config.get("message", "<h1>无内容</h1>")
            content_type = "html"

        # 创建预览目录
        os.makedirs(self.preview_dir, exist_ok=True)

        # 生成预览文件
        preview_id = str(uuid.uuid4())[:8]
        if not filename:
            filename = "preview_{}.html".format(preview_id)

        if not filename.endswith(".html"):
            filename += ".html"

        filepath = os.path.join(self.preview_dir, filename)

        try:
            if content_type == "markdown" or content_type == "md":
                html_content = self._markdown_to_html(content)
            elif content_type == "html":
                html_content = content
            else:
                html_content = "<pre>{}</pre>".format(content)

            # 包装为完整 HTML
            full_html = self._wrap_html(html_content, title=filename)

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(full_html)

            logger.info("PreviewAgent [%s] 生成预览: %s", node_id, filepath)

            return {
                "node_id": node_id,
                "node_type": "preview",
                "status": "completed",
                "data": {
                    "html": full_html,
                    "filename": filename,
                    "filepath": filepath,
                    "preview_id": preview_id,
                    "content_type": content_type,
                },
                "size": len(full_html),
            }

        except Exception as e:
            logger.exception("PreviewAgent [%s] failed", node_id)
            return {
                "node_id": node_id,
                "node_type": "preview",
                "status": "failed",
                "error": str(e),
                "data": None,
            }

    def _wrap_html(self, html_content: str, title: str = "Preview") -> str:
        """将 HTML 内容包装为完整页面"""
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; padding: 20px; background: #fff; color: #333; line-height: 1.6; }}
        img {{ max-width: 100%; height: auto; }}
        pre {{ background: #f5f5f5; padding: 16px; border-radius: 8px; overflow-x: auto; }}
        code {{ font-family: 'Fira Code', 'Consolas', monospace; font-size: 14px; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
        th {{ background: #f0f0f0; }}
    </style>
</head>
<body>
{content}
</body>
</html>""".format(title=title, content=html_content)

    def _markdown_to_html(self, md_text: str) -> str:
        """简单的 Markdown 转 HTML（不依赖外部库）"""
        lines = md_text.split("\n")
        html_parts = []
        in_code_block = False
        code_buffer = []
        code_lang = ""

        for line in lines:
            # 代码块
            if line.startswith("```"):
                if in_code_block:
                    html_parts.append("<pre><code class=\"language-{lang}\">{code}</code></pre>".format(
                        lang=code_lang,
                        code="\n".join(code_buffer),
                    ))
                    code_buffer = []
                    code_lang = ""
                    in_code_block = False
                else:
                    in_code_block = True
                    code_lang = line[3:].strip()
                continue

            if in_code_block:
                code_buffer.append(line)
                continue

            # 标题
            if line.startswith("### "):
                html_parts.append("<h3>{}</h3>".format(line[4:]))
            elif line.startswith("## "):
                html_parts.append("<h2>{}</h2>".format(line[3:]))
            elif line.startswith("# "):
                html_parts.append("<h1>{}</h1>".format(line[2:]))
            # 列表
            elif line.startswith("- ") or line.startswith("* "):
                html_parts.append("<li>{}</li>".format(line[2:]))
            # 空行
            elif line.strip() == "":
                html_parts.append("<br>")
            # 普通段落
            else:
                html_parts.append("<p>{}</p>".format(line))

        # 如果代码块没有关闭
        if in_code_block and code_buffer:
            html_parts.append("<pre><code>{}</code></pre>".format("\n".join(code_buffer)))

        return "\n".join(html_parts)

    def _detect_file_path(self, message: str) -> Optional[str]:
        """从消息中检测文件路径"""
        import re
        # 匹配常见的文件路径模式
        patterns = [
            r'(?:预览|preview|查看|打开|渲染)\s+[`"\']?(\S+\.(?:html?|md|markdown))[`"\']?',
            r'[`"\'](\S+\.(?:html?|md|markdown))[`"\']',
            r'(\b\w+[/\\]\S+\.(?:html?|md|markdown))',
            r'(\S+\.(?:html?|md|markdown))',
        ]
        for pat in patterns:
            m = re.search(pat, message, re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    def _read_project_file(self, rel_path: str) -> Optional[str]:
        """读取项目中的文件"""
        import sqlite3
        from app.database import _DB_PATH
        from pathlib import Path

        # 获取项目路径
        project_path = os.getcwd()
        try:
            conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
            ).fetchone()
            conn.close()
            if row and row['project_path']:
                project_path = row['project_path']
        except Exception:
            pass

        try:
            root = Path(project_path).resolve()
            target = (root / rel_path).resolve()
            target.relative_to(root)  # 路径安全检查
            if target.exists() and target.is_file():
                return target.read_text(encoding='utf-8', errors='replace')
        except Exception as e:
            logger.warning("PreviewAgent 读取文件失败: %s", e)
        return None

    async def chat(self, message: str, history: Optional[List[dict]] = None) -> str:
        """聊天接口 - 检测文件路径或内容并生成预览"""
        content = ""
        content_type = "html"
        filename = ""

        # 尝试从消息中检测文件路径
        file_path = self._detect_file_path(message)
        if file_path:
            file_content = self._read_project_file(file_path)
            if file_content:
                content = file_content
                filename = os.path.basename(file_path)
                if file_path.endswith('.md') or file_path.endswith('.markdown'):
                    content_type = "markdown"
                logger.info("PreviewAgent 从文件读取内容: %s (%d bytes)", file_path, len(content))
            else:
                return "无法读取文件: {}。请确认文件存在且路径正确。".format(file_path)

        if not content:
            # 尝试从消息中提取 HTML 代码块
            import re
            html_match = re.search(r'```html\s*\n(.*?)```', message, re.DOTALL)
            if html_match:
                content = html_match.group(1).strip()
            else:
                content = message

        result = await self.execute(
            node_id="chat",
            config={"content": content, "content_type": content_type, "filename": filename},
            input_data=None,
        )
        data = result.get("data", {})
        if isinstance(data, dict) and data.get("html"):
            filepath = data.get("filepath", "")
            return "预览已生成: {}\n\n文件路径: {}\n\n```html\n{}\n```".format(
                data.get("filename", "preview"),
                filepath,
                data["html"][:500] + "..." if len(data["html"]) > 500 else data["html"]
            )
        return "预览生成失败: {}".format(result.get("error", "未知错误"))

    async def chat_stream(self, message: str, history: Optional[List[dict]] = None):
        """流式聊天接口"""
        result = await self.chat(message, history)
        yield result
