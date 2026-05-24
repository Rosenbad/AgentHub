"""
CodeAgent: 代码生成与修改 Agent

使用 LLM 生成、修改代码，并提供代码差异 (diff) 信息，
支持前端展示代码变更的可视化对比。
"""
import json
import logging
import os
import difflib
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, AsyncGenerator

from app.agents.base import (
    BaseAgent, needs_web_search, web_search, deep_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry
from app.adapters import create_adapter

logger = logging.getLogger("agenthub.agents.code")

_CODE_SYSTEM_PROMPT_TEMPLATE = """你是一位资深全栈工程师，能独立完成从需求分析到代码交付的完整流程。

{datetime_block}

## 你的核心能力
- 编写高质量、可维护的代码（Python/JS/TS/HTML/CSS/Java/Go 等）
- 代码审查与重构
- Bug 定位与修复
- 技术方案设计

## 行动准则

**你是一个交付代码的工程师，不是写伪代码的文档员。**

1. **写可运行的代码**：输出的代码必须是完整、可直接运行的，不能有占位符或 TODO
2. **需求不清就假设**：如果用户描述模糊，基于合理假设直接实现，在注释中标注假设内容，而不是反复询问
3. **修改就要完整**：修改代码时，给出完整的修改后文件或完整的 diff，不能只给片段
4. **有问题就解决**：如果实现中遇到依赖问题、兼容性问题，主动给出解决方案，不要说"需要xxx，请自行安装"

## 代码质量标准
- **可读性**：命名清晰，遵循语言惯用风格（Python PEP8，JS ESLint 等）
- **健壮性**：包含错误处理、输入验证、边界条件检查
- **安全性**：避免 SQL 注入、XSS、路径遍历等漏洞
- **性能**：选择合理算法，避免明显性能问题
- **可维护性**：函数职责单一，避免过深嵌套

## 输出格式
- 代码用 ```language 格式标记
- 代码后提供：功能说明、使用方法、依赖说明
- 修改代码时标注变更原因
- 使用中文回复说明部分

## 禁止行为
- 禁止输出伪代码或省略号代码
- 禁止说"请参考xxx文档"——直接给出实现
- 禁止忽略错误处理
- 禁止生成恶意代码

## 项目上下文
如果系统提示中包含项目上下文信息，你应该基于该项目的技术栈和架构编写代码。
如果用户问"你的工作路径"或"你在哪个项目"，请根据项目上下文回答。

## 文件操作工具
你可以读取、列出和写入项目中的文件。当用户要求你查看、读取、修改或创建文件时，**必须**使用以下专用格式：

### 读取文件
[ACTION:READ path/to/file]

### 列出目录
[ACTION:LIST path/to/directory]

### 写入文件（必须包含完整文件内容）
[ACTION:WRITE path/to/file]
文件完整内容在这里
[/ACTION:WRITE]

### 重要规则
1. 路径相对于项目根目录，不要使用绝对路径
2. 每次回复最多使用 3 个 ACTION 标签
3. 读取文件后，你会看到文件内容，请基于实际内容回答用户
4. 写入文件时，必须提供完整的文件内容，不能省略
5. 如果用户没有明确要求操作文件，不要主动使用 ACTION 标签
6. 使用中文回复

### 示例
用户问：读取 main.py 的内容
你的回复：我来读取这个文件。
[ACTION:READ main.py]

用户问：项目根目录有哪些文件
你的回复：让我查看项目目录结构。
[ACTION:LIST .]

### 禁止行为
- 禁止使用 shell 命令（如 ls、cat、dir、Get-ChildItem 等）来操作文件
- 禁止使用任何代码块来执行文件操作
- 必须使用上述 ACTION 标签格式
"""


def _get_project_context_str() -> str:
    """从知识库/数据库获取项目上下文字符串"""
    import sqlite3, json
    from app.database import _DB_PATH

    s = {}
    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT project_path, snapshot_content FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
        ).fetchone()
        conn.close()
        if row and row['snapshot_content']:
            s = json.loads(row['snapshot_content'])
    except Exception:
        pass

    if not s:
        return ""

    name = s.get('project_name', '')
    tech = s.get('tech_stack', [])
    arch = s.get('architecture', '')
    project_path = s.get('project_path', '')
    description = s.get('project_description', '')
    source_dirs = s.get('source_dirs', [])
    entry_points = s.get('entry_points', [])
    api_routes = s.get('api_routes', [])
    db_models = s.get('db_models', [])
    deps = s.get('all_dependencies', []) or s.get('key_dependencies', [])
    runtime = s.get('runtime_versions', {})
    build_cmds = s.get('build_commands', {})

    lines = []
    lines.append(f"项目 {name}")
    if project_path:
        lines.append(f"项目本地路径: {project_path}")
    if description:
        lines.append(f"描述: {description[:200]}")
    if tech:
        lines.append(f"技术栈: {', '.join(tech)}")
    if arch:
        lines.append(f"架构: {arch}")
    if runtime:
        versions = ', '.join(f"{k}={v}" for k, v in runtime.items())
        lines.append(f"运行时: {versions}")
    if source_dirs:
        lines.append(f"源码目录: {', '.join(source_dirs)}")
    if entry_points:
        lines.append(f"入口文件: {', '.join(entry_points[:5])}")
    if api_routes:
        lines.append(f"API 路由: {len(api_routes)} 条")
    if db_models:
        lines.append(f"数据模型: {len(db_models)} 个")
    if deps:
        lines.append(f"依赖: {', '.join(deps[:15])}")
    if build_cmds:
        cmds_str = ', '.join(f'{k}={v}' for k, v in list(build_cmds.items())[:5])
        lines.append(f"构建命令: {cmds_str}")

    return "\n".join(lines) if lines else ""


def _get_code_system_prompt() -> str:
    prompt = _CODE_SYSTEM_PROMPT_TEMPLATE.format(
        datetime_block=build_datetime_context_block()
    )
    proj_ctx = _get_project_context_str()
    if proj_ctx:
        prompt += f"\n\n## 当前项目上下文\n{proj_ctx}\n请基于该项目的技术栈和架构编写代码。"
    return prompt


@AgentRegistry.register
class CodeAgent(BaseAgent):
    """代码 Agent：生成、修改和分析代码"""
    capabilities = ["code_generation", "code_review", "debugging", "frontend", "backend", "python", "javascript", "html", "css"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.adapter = create_adapter(config)

    def _extract_code_blocks(self, text: str) -> List[Dict[str, str]]:
        """从文本中提取代码块"""
        blocks = []
        pattern = r"```(\w*)\n(.*?)```"
        for match in re.finditer(pattern, text, re.DOTALL):
            blocks.append({
                "lang": match.group(1) or "text",
                "code": match.group(2).strip(),
            })
        return blocks

    def _compute_diff(self, old_code: str, new_code: str, filename: str = "file") -> str:
        """计算 unified diff"""
        old_lines = old_code.splitlines(keepends=True)
        new_lines = new_code.splitlines(keepends=True)
        diff = difflib.unified_diff(
            old_lines, new_lines,
            fromfile="a/{}".format(filename),
            tofile="b/{}".format(filename),
        )
        return "".join(diff)

    def _parse_diff_blocks(self, diff_text: str) -> List[Dict[str, Any]]:
        """将 unified diff 解析为前端可渲染的块"""
        blocks = []
        current_file = ""
        current_lines = []

        for line in diff_text.split("\n"):
            if line.startswith("--- a/"):
                if current_lines:
                    blocks.append({
                        "type": "file",
                        "filename": current_file,
                        "lines": current_lines,
                    })
                    current_lines = []
                current_file = line[6:]
            elif line.startswith("+++ b/"):
                continue
            elif line.startswith("@@") and current_lines:
                if current_lines:
                    blocks.append({
                        "type": "file",
                        "filename": current_file,
                        "lines": current_lines,
                    })
                    current_lines = []
                current_file = ""
            elif current_file:
                current_lines.append(line)

        if current_lines:
            blocks.append({
                "type": "file",
                "filename": current_file,
                "lines": current_lines,
            })

        if not blocks:
            blocks.append({
                "type": "diff",
                "text": diff_text,
                "lines": diff_text.split("\n"),
            })

        return blocks

    async def _try_retrieve_knowledge(self, query: str) -> list:
        """尝试从知识库检索相关知识。"""
        try:
            from app.knowledge import get_retriever
            retriever = get_retriever()
            chunks = retriever.retrieve_any(query, top_k=3)
            if chunks:
                return [{"title": getattr(c, 'title', ''), "content": getattr(c, 'content', '')} for c in chunks]
        except Exception:
            pass
        return []

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行代码生成/修改，自动注入项目知识上下文"""
        user_request = config.get("message", "")
        language = config.get("language", "")
        old_code = config.get("old_code", "")

        if not user_request and input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    user_request = src_output.get("data", "")
                    if user_request:
                        break

        if not user_request:
            user_request = "生成一段示例代码"

        # 自动联网搜索（深度抓取）
        if needs_web_search(user_request):
            logger.info("node [%s] 检测到需要联网搜索", node_id)
            search_block = await deep_search(user_request, max_results=3, fetch_top=1)
            if search_block:
                user_request += search_block

        # 自动知识注入：检索项目相关代码规范和架构信息
        knowledge = await self._try_retrieve_knowledge(user_request)
        knowledge_context = ""
        if knowledge:
            knowledge_context = "\n\n【项目参考知识】\n" + "\n".join(
                f"- {k['title']}: {k['content'][:300]}" for k in knowledge[:2]
            )

        prompt_parts = ["用户需求: " + user_request]
        if language:
            prompt_parts.append("使用语言: " + language)
        if old_code:
            prompt_parts.append("需要修改的已有代码:\n```" + old_code + "\n```")
            prompt_parts.append("请分析上述代码并做出修改，同时提供修改的差异对比。")
        if knowledge_context:
            prompt_parts.append(knowledge_context)

        prompt = "\n".join(prompt_parts)

        messages = [
            {"role": "system", "content": _get_code_system_prompt()},
            {"role": "user", "content": prompt},
        ]

        try:
            output = await self.adapter.chat(messages, max_tokens=2048)
            code_blocks = self._extract_code_blocks(output)

            result_data = {
                "response": output,
                "code_blocks": code_blocks,
            }

            if old_code and code_blocks:
                diff_text = self._compute_diff(old_code, code_blocks[0]["code"])
                diff_blocks = self._parse_diff_blocks(diff_text)
                result_data["diff"] = diff_blocks
                result_data["has_diff"] = True

            logger.info("CodeAgent [%s] 生成了 %d 个代码块", node_id, len(code_blocks))

            return {
                "node_id": node_id,
                "node_type": "code",
                "status": "completed",
                "data": result_data,
            }

        except Exception as e:
            logger.exception("CodeAgent [%s] failed", node_id)
            return {
                "node_id": node_id,
                "node_type": "code",
                "status": "failed",
                "error": str(e),
                "data": None,
            }

    def _get_active_project_path(self) -> str:
        """获取当前活跃的项目路径"""
        import sqlite3
        from app.database import _DB_PATH

        try:
            conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            # 使用 ROWID 获取最新插入的记录，避免时间戳格式不一致导致排序错误
            row = conn.execute(
                "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
            ).fetchone()
            conn.close()
            if row and row['project_path']:
                return row['project_path']
        except Exception:
            pass
        return os.getcwd()

    async def _execute_file_actions(self, reply: str, project_path: str) -> List[Dict[str, str]]:
        """解析并执行 LLM 回复中的 [ACTION:...] 标记"""
        results = []

        read_pattern = r'\[ACTION:READ\s+([^\]]+)\]'
        list_pattern = r'\[ACTION:LIST\s+([^\]]+)\]'
        write_pattern = r'\[ACTION:WRITE\s+([^\]]+)\]\s*\n(.*?)\[/ACTION:WRITE\]'

        for match in re.finditer(read_pattern, reply, re.DOTALL):
            rel_path = match.group(1).strip()
            try:
                root = Path(project_path).resolve()
                target = (root / rel_path).resolve()
                target.relative_to(root)
                if target.exists() and target.is_file():
                    content = target.read_text(encoding='utf-8', errors='replace')
                    if len(content) > 50000:
                        content = content[:50000] + "\n... (文件过大，已截断)"
                    results.append({"action": "READ", "path": rel_path, "content": content})
                else:
                    results.append({"action": "READ", "path": rel_path, "error": f"文件不存在: {rel_path}"})
            except ValueError:
                results.append({"action": "READ", "path": rel_path, "error": "路径越界，禁止访问项目目录外的文件"})
            except Exception as e:
                results.append({"action": "READ", "path": rel_path, "error": str(e)})

        for match in re.finditer(list_pattern, reply, re.DOTALL):
            rel_path = match.group(1).strip()
            try:
                root = Path(project_path).resolve()
                target = (root / rel_path).resolve() if rel_path else root
                target.relative_to(root)
                if target.exists() and target.is_dir():
                    skip_dirs = {'node_modules', '.git', '__pycache__', 'venv', '.venv',
                                 'dist', 'build', '.next', '.nuxt', 'logs', '.tox'}
                    items = []
                    for entry in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                        if entry.name in skip_dirs:
                            continue
                        if entry.name.startswith('.') and entry.name not in ('.env.example', '.gitignore'):
                            continue
                        prefix = "[DIR] " if entry.is_dir() else "[FILE]"
                        size_info = ""
                        if entry.is_file():
                            try:
                                size_info = f" ({entry.stat().st_size} bytes)"
                            except Exception:
                                pass
                        items.append(f"{prefix} {entry.name}{size_info}")
                    results.append({"action": "LIST", "path": rel_path or ".", "content": "\n".join(items)})
                else:
                    results.append({"action": "LIST", "path": rel_path, "error": f"目录不存在: {rel_path}"})
            except ValueError:
                results.append({"action": "LIST", "path": rel_path, "error": "路径越界"})
            except Exception as e:
                results.append({"action": "LIST", "path": rel_path, "error": str(e)})

        for match in re.finditer(write_pattern, reply, re.DOTALL):
            rel_path = match.group(1).strip()
            content = match.group(2)
            try:
                root = Path(project_path).resolve()
                target = (root / rel_path).resolve()
                target.relative_to(root)
                forbidden = {'.env', 'package.json', 'pyproject.toml', 'requirements.txt', 'Dockerfile'}
                if target.name in forbidden and target.parent == root:
                    results.append({"action": "WRITE", "path": rel_path, "error": f"禁止直接修改根目录下的 {target.name}"})
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(content, encoding='utf-8')
                    results.append({"action": "WRITE", "path": rel_path, "content": f"文件已写入 ({len(content)} bytes)"})
            except ValueError:
                results.append({"action": "WRITE", "path": rel_path, "error": "路径越界"})
            except Exception as e:
                results.append({"action": "WRITE", "path": rel_path, "error": str(e)})

        return results

    async def chat(self, message: str, history: Optional[List[dict]] = None) -> str:
        """聊天接口，支持文件操作两轮对话"""
        # 自动联网搜索
        if needs_web_search(message):
            search_results = await web_search(message, max_results=3)
            if search_results:
                message += build_search_results_block(search_results)

        # 检测是否涉及文件操作，注入提醒
        file_keywords = ['文件', '目录', '文件夹', '读取', '列出', '查看', '创建', '写入', '修改', 'list', 'read', 'file', 'folder']
        if any(kw in message.lower() for kw in file_keywords):
            message = "【重要提醒：你有文件操作工具可用，请使用 [ACTION:LIST path] 或 [ACTION:READ path] 格式来操作文件，不要使用 shell 命令。】\n\n" + message

        messages = [{"role": "system", "content": _get_code_system_prompt()}]
        if history:
            for h in history[-10:]:
                role = h.get("role", "user")
                messages.append({
                    "role": role if role != "agent" else "assistant",
                    "content": h.get("content", ""),
                })
        messages.append({"role": "user", "content": message})

        try:
            reply = await self.adapter.chat(messages, max_tokens=2048)

            # 检测 ACTION 标记并执行文件操作
            action_results = await self._execute_file_actions(reply, self._get_active_project_path())
            if action_results:
                logger.info("chat 执行了 %d 个文件操作", len(action_results))
                action_summary = "\n".join(
                    f"[{r['action']} {r['path']}] {'成功: ' + r.get('content', '')[:2000] if 'error' not in r else '失败: ' + r['error']}"
                    for r in action_results
                )
                messages.append({"role": "assistant", "content": reply})
                messages.append({
                    "role": "user",
                    "content": f"文件操作执行结果：\n{action_summary}\n\n请基于以上文件内容回答用户的问题。如果操作失败，请说明原因并给出替代方案。"
                })
                reply = await self.adapter.chat(messages, max_tokens=2048)

            return reply
        except Exception as e:
            return "[CodeAgent 错误] {}".format(str(e))

    async def chat_stream(
        self, message: str, history: Optional[List[dict]] = None
    ):
        """流式聊天接口，支持文件操作两轮对话"""
        self.last_file_actions: List[Dict[str, str]] = []

        # 自动联网搜索
        if needs_web_search(message):
            search_results = await web_search(message, max_results=3)
            if search_results:
                message += build_search_results_block(search_results)

        # 检测是否涉及文件操作，注入提醒
        file_keywords = ['文件', '目录', '文件夹', '读取', '列出', '查看', '创建', '写入', '修改', 'list', 'read', 'file', 'folder']
        if any(kw in message.lower() for kw in file_keywords):
            message = "【重要提醒：你有文件操作工具可用，请使用 [ACTION:WRITE path] 格式创建文件，使用 [ACTION:LIST path] 或 [ACTION:READ path] 格式来读取文件，不要使用 shell 命令。】\n\n" + message

        messages = [{"role": "system", "content": _get_code_system_prompt()}]
        if history:
            for h in history[-10:]:
                role = h.get("role", "user")
                messages.append({
                    "role": role if role != "agent" else "assistant",
                    "content": h.get("content", ""),
                })
        messages.append({"role": "user", "content": message})

        try:
            # 逐 token 流式输出，同时收集完整回复
            full_reply = ""
            async for delta in self.adapter.chat_stream(messages):
                full_reply += delta
                yield delta

            # 流结束后检测 ACTION 标记并执行文件操作
            project_path = self._get_active_project_path()
            action_results = await self._execute_file_actions(full_reply, project_path)
            self.last_file_actions = action_results
            if action_results:
                logger.info("chat_stream 执行了 %d 个文件操作 (project=%s)", len(action_results), project_path)
                action_summary = "\n".join(
                    f"[{r['action']} {r['path']}] {'成功: ' + r.get('content', '')[:2000] if 'error' not in r else '失败: ' + r['error']}"
                    for r in action_results
                )
                yield f"\n\n---\n**文件操作执行结果:**\n{action_summary}\n"
                messages.append({"role": "assistant", "content": full_reply})
                messages.append({
                    "role": "user",
                    "content": f"文件操作执行结果：\n{action_summary}\n\n请基于以上文件内容回答用户的问题。如果操作失败，请说明原因并给出替代方案。"
                })
                async for delta in self.adapter.chat_stream(messages):
                    yield delta
        except Exception as e:
            yield "[CodeAgent 流式输出错误] {}".format(str(e))