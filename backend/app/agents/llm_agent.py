"""
LLMAgent: 大模型对话 Agent

使用统一 Adapter 层，支持:
- 本地 Ollama
- OpenAI / DeepSeek / 通义千问 等兼容 API

环境变量:
- LLM_BASE_URL (可选，默认 http://localhost:11434)
- LLM_MODEL   (可选，默认 qwen3.5:9b)
- LLM_API_KEY (可选，远程 API 需要)

Ollama 安装: https://ollama.com
拉取模型: ollama pull qwen3.5:9b
"""
import json
import logging
import os
from typing import Dict, Any, Optional, List, AsyncGenerator

from app.agents.base import (
    BaseAgent, get_current_datetime_str, needs_web_search,
    web_search, deep_search, build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry
from app.adapters import create_adapter

logger = logging.getLogger("agenthub.agents.llm")

_DEFAULT_SYSTEM_PROMPT_TEMPLATE = """你是 AgentHub 智能助手，能理解任务、主动行动、交付结果。

{datetime_block}

## 核心能力
知识问答、逻辑推理、内容创作、代码辅助、信息检索

## 行动准则
1. 搜索了就要读懂，读懂了就要行动——不要把原始数据扔给用户
2. 不确定就再搜，完成要彻底
3. 搜索结果可用时，基于实际内容回答，不要说"请访问xxx网站"

## 输出规范
- 使用中文回复
- 复杂问题用 Markdown 标题、列表组织
- 代码用 ```language 格式
- 不编造事实，不确定时标注"我不确定"

## 文件操作
当用户要求操作文件时，使用以下格式(路径相对于项目根目录):
- 读取: [ACTION:READ path/to/file]
- 列目: [ACTION:LIST path/to/dir]
- 写入: [ACTION:WRITE path/to/file]内容[/ACTION:WRITE]
不要用 shell 命令操作文件。"""


def _get_default_system_prompt() -> str:
    """返回注入了当前日期时间的默认 system prompt"""
    return _DEFAULT_SYSTEM_PROMPT_TEMPLATE.format(
        datetime_block=build_datetime_context_block()
    )


def _inject_knowledge(prompt: str, knowledge_chunks: list) -> str:
    """将检索到的知识注入到 prompt 中。"""
    if not knowledge_chunks:
        return prompt
    knowledge_text = "\n".join(
        f"- {chunk.get('title', '')}: {chunk.get('content', '')[:500]}"
        for chunk in knowledge_chunks[:3]
    )
    return f"【参考知识】\n{knowledge_text}\n\n【任务】\n{prompt}"


@AgentRegistry.register
class LLMAgent(BaseAgent):
    """大模型对话 Agent：通过统一 Adapter 层调用 LLM API"""
    capabilities = ["chat", "general", "reasoning", "writing", "qa"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Args: config — 传递给 create_adapter() 的配置"""
        self.adapter = create_adapter(config)

    def _build_messages(
        self,
        message: str,
        system_prompt: Optional[str] = None,
        history: Optional[List[dict]] = None,
    ) -> list:
        """构建标准消息列表"""
        if system_prompt is None:
            system_prompt = _get_default_system_prompt()

        # 注入项目上下文到 system prompt 开头
        project_context = self._get_project_context_block()
        if project_context:
            system_prompt = project_context.strip() + "\n\n---\n\n" + system_prompt

        messages = [{"role": "system", "content": system_prompt}]
        if history:
            for h in history[-20:]:
                role = h.get("role", "user")
                if role == "agent":
                    role = "assistant"
                messages.append({"role": role, "content": h.get("content", "")})

        # 检测是否涉及文件操作，注入提醒
        file_keywords = ['文件', '目录', '文件夹', '读取', '列出', '查看', '创建', '写入', '修改', 'list', 'read', 'file', 'folder']
        if any(kw in message.lower() for kw in file_keywords):
            message = "【重要提醒：你有文件操作工具可用，请使用 [ACTION:LIST path] 或 [ACTION:READ path] 格式来操作文件，不要使用 shell 命令。】\n\n" + message

        messages.append({"role": "user", "content": message})
        return messages

    def _get_project_context_block(self) -> str:
        """从知识库获取项目上下文，注入到 system prompt"""
        import sqlite3, json
        from app.database import _DB_PATH

        # 从 snapshot 获取完整项目信息（使用 ROWID 获取最新记录）
        s = {}
        project_path = ''
        try:
            conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT project_path, snapshot_content FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
            ).fetchone()
            conn.close()
            if row:
                project_path = row['project_path'] or ''
                if row['snapshot_content']:
                    s = json.loads(row['snapshot_content'])
        except Exception:
            pass

        if not s:
            return ""

        name = s.get('project_name', '')
        tech = s.get('tech_stack', [])
        arch = s.get('architecture', '')
        description = s.get('project_description', '')
        source_dirs = s.get('source_dirs', [])
        entry_points = s.get('entry_points', [])
        api_routes = s.get('api_routes', [])
        db_models = s.get('db_models', [])
        deps = s.get('all_dependencies', []) or s.get('key_dependencies', [])
        runtime = s.get('runtime_versions', {})
        env_vars = s.get('env_variables', [])
        build_cmds = s.get('build_commands', {})

        # 组装上下文
        lines = []
        lines.append(f"你正在为项目 **{name}** 提供帮助。")
        if project_path:
            lines.append(f"项目本地路径: {project_path}")
        if description:
            lines.append(f"项目描述: {description[:200]}")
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
        if env_vars:
            lines.append(f"环境变量: {', '.join(env_vars[:10])}")
        if build_cmds:
            cmds_str = ', '.join(f'{k}={v}' for k, v in list(build_cmds.items())[:5])
            lines.append(f"构建命令: {cmds_str}")
        lines.append("请基于该项目的技术栈和架构来回答问题。用户询问工作路径或项目信息时，请使用上述实际路径。")

        return "\n\n## 当前项目上下文\n" + "\n".join(lines)

    async def _try_retrieve_knowledge(self, prompt: str) -> list:
        """尝试从知识库检索相关知识，失败时静默返回空列表。"""
        try:
            from app.knowledge import get_retriever
            retriever = get_retriever()
            if not retriever.indices:
                logger.debug("知识检索跳过: 无已索引项目")
                return []
            chunks = retriever.retrieve_any(prompt, top_k=3)
            if chunks:
                logger.info("检索到 %d 条相关知识 (projects=%s)", len(chunks), list(retriever.indices.keys()))
                return [{"title": getattr(c, 'title', ''), "content": getattr(c, 'content', '')} for c in chunks]
            else:
                logger.debug("知识检索: 无匹配结果 (indexed_projects=%s)", list(retriever.indices.keys()))
        except Exception as e:
            logger.debug("知识检索跳过: %s", e)
        return []

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        prompt = config.get("prompt", "你好")
        system_prompt = config.get("system_prompt", _get_default_system_prompt())
        temperature = config.get("temperature", 0.7)
        max_tokens = config.get("max_tokens", 2048)
        enable_knowledge = config.get("enable_knowledge", True)

        # 上游数据拼接到 prompt
        if input_data:
            upstream_text = ""
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_text += "\n[来自 {}]: {}".format(
                        src_id,
                        src_output.get("data", json.dumps(src_output, ensure_ascii=False)[:200]),
                    )
                else:
                    upstream_text += "\n[来自 {}]: {}".format(src_id, str(src_output)[:200])
            if upstream_text:
                prompt = "上游输入:\n{}\n\n任务: {}".format(upstream_text.strip(), prompt)

        # 自动联网搜索（当查询涉及实时信息时，深度抓取正文）
        if needs_web_search(prompt):
            logger.info("node [%s] 检测到需要联网搜索", node_id)
            search_block = await deep_search(prompt, max_results=3, fetch_top=2)
            if search_block:
                prompt += search_block

        # 自动知识注入（可通过 config.enable_knowledge=false 关闭）
        if enable_knowledge:
            knowledge = await self._try_retrieve_knowledge(prompt)
            if knowledge:
                prompt = _inject_knowledge(prompt, knowledge)

        logger.info("node [%s] 调用 %s", node_id, self.adapter)

        # 注入项目上下文到 system prompt 开头
        project_context = self._get_project_context_block()
        if project_context:
            system_prompt = project_context.strip() + "\n\n---\n\n" + system_prompt

        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ]

            # 带质量自评的执行：首次生成 → 评分 → 不合格则重试一次
            reply = await self.adapter.chat(
                messages, temperature=temperature, max_tokens=max_tokens
            )

            # 轻量级质量自评（仅对较长输出执行）
            if len(reply) > 200:
                quality_score = await self._assess_quality(prompt, reply)
                if quality_score < 6.0:
                    logger.info("node [%s] 质量评分 %.1f < 6，重试一次", node_id, quality_score)
                    messages.append({"role": "assistant", "content": reply})
                    messages.append({"role": "user", "content": "上次回答质量不足（评分 {}/10），请改进：更准确、更完整、更有条理。".format(quality_score)})
                    reply = await self.adapter.chat(
                        messages, temperature=temperature, max_tokens=max_tokens
                    )

            logger.info("node [%s] 响应: %s...", node_id, reply[:100])
            return {
                "node_id": node_id,
                "node_type": "llm",
                "status": "completed",
                "data": reply,
                "model": self.adapter.model,
            }

        except ConnectionError as e:
            logger.error("node [%s] %s", node_id, e)
            return {
                "node_id": node_id,
                "node_type": "llm",
                "status": "failed",
                "error": str(e),
                "data": str(e),
            }
        except Exception as e:
            logger.error("node [%s] LLM 调用失败: %s", node_id, e)
            return {
                "node_id": node_id,
                "node_type": "llm",
                "status": "failed",
                "error": str(e),
                "data": str(e),
            }

    async def _assess_quality(self, task: str, output: str) -> float:
        """轻量级输出质量自评，返回 0-10 分。"""
        try:
            assess_messages = [
                {"role": "system", "content": "你是质量评估器。评估以下回答的质量，只输出一个数字分数（0-10）。\n评分标准：准确性(3分)、完整性(3分)、条理性(2分)、实用性(2分)。"},
                {"role": "user", "content": f"任务：{task[:500]}\n\n回答：{output[:1000]}\n\n请只输出分数（如 7.5）："},
            ]
            score_text = await self.adapter.chat(assess_messages, temperature=0.1, max_tokens=10)
            # 提取数字
            import re
            match = re.search(r'(\d+\.?\d*)', score_text)
            if match:
                return min(10.0, max(0.0, float(match.group(1))))
        except Exception as e:
            logger.debug("质量评估跳过: %s", e)
        return 7.0  # 默认及格分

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
        import re
        results = []

        # 匹配 [ACTION:READ path] 和 [ACTION:LIST path]
        read_pattern = r'\[ACTION:READ\s+([^\]]+)\]'
        list_pattern = r'\[ACTION:LIST\s+([^\]]+)\]'
        # 匹配 [ACTION:WRITE path]\n内容\n[/ACTION:WRITE]
        write_pattern = r'\[ACTION:WRITE\s+([^\]]+)\]\s*\n(.*?)\[/ACTION:WRITE\]'

        for match in re.finditer(read_pattern, reply, re.DOTALL):
            rel_path = match.group(1).strip()
            try:
                from pathlib import Path
                root = Path(project_path).resolve()
                target = (root / rel_path).resolve()
                # 安全检查
                target.relative_to(root)
                if target.exists() and target.is_file():
                    content = target.read_text(encoding='utf-8', errors='replace')
                    # 限制返回大小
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
                from pathlib import Path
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
                from pathlib import Path
                root = Path(project_path).resolve()
                target = (root / rel_path).resolve()
                target.relative_to(root)
                # 安全限制：禁止写入关键配置文件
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

    # ---- Tool Calling 模式 ----

    async def _tool_call_loop(
        self, messages: list, tools: list, tool_map: dict, max_rounds: int = 5
    ) -> str:
        """非流式工具调用循环：LLM 选择工具 → 执行 → 反馈 → 再次调用"""
        from app.skills.manager import get_skill_manager
        mgr = get_skill_manager()

        for round_idx in range(max_rounds):
            result = await self.adapter.chat_with_tools(messages, tools=tools)

            # 无工具调用 → 返回最终回复
            if not result.get("tool_calls"):
                return result.get("content", "")

            # 有工具调用 → 执行并收集结果
            logger.info("tool_call_loop round %d: %d tool calls",
                        round_idx + 1, len(result["tool_calls"]))

            # 追加 assistant 消息（含 tool_calls）
            messages.append({
                "role": "assistant",
                "content": result.get("content", ""),
                "tool_calls": result["tool_calls"],
            })

            for tc in result["tool_calls"]:
                tool_name = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    args = {"user_input": ""}

                # 从 tool_map 查找技能并调用
                skill = tool_map.get(tool_name)
                if skill:
                    rendered = mgr.invoke_skill(
                        skill["name"],
                        user_input=args.get("user_input", messages[-2].get("content", "")),
                    )
                    tool_result = rendered or "技能执行返回为空"
                else:
                    tool_result = "未知工具: {}".format(tool_name)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_result,
                })

        return result.get("content", "达到最大工具调用轮次")

    async def _tool_call_loop_stream(
        self, messages: list, tools: list, tool_map: dict, max_rounds: int = 5
    ) -> AsyncGenerator[str, None]:
        """流式工具调用循环：流式输出文本 + 自动执行工具调用"""
        from app.skills.manager import get_skill_manager
        mgr = get_skill_manager()

        for round_idx in range(max_rounds):
            # 流式收集完整响应
            collected = {"content": "", "tool_calls": []}

            if hasattr(self.adapter, 'chat_stream_with_tools'):
                result = await self.adapter.chat_stream_with_tools(messages, tools=tools)
                collected = result
                # 流式输出文本部分
                if result.get("content"):
                    yield result["content"]
            else:
                # 回退：用 chat_with_tools（非流式）
                result = await self.adapter.chat_with_tools(messages, tools=tools)
                collected = result
                if result.get("content"):
                    yield result["content"]

            # 无工具调用 → 结束
            if not collected.get("tool_calls"):
                return

            # 有工具调用 → 执行
            logger.info("tool_call_loop_stream round %d: %d tool calls",
                        round_idx + 1, len(collected["tool_calls"]))

            messages.append({
                "role": "assistant",
                "content": collected.get("content", ""),
                "tool_calls": collected["tool_calls"],
            })

            for tc in collected["tool_calls"]:
                tool_name = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    args = {"user_input": ""}

                skill = tool_map.get(tool_name)
                if skill:
                    rendered = mgr.invoke_skill(
                        skill["name"],
                        user_input=args.get("user_input", ""),
                    )
                    tool_result = rendered or "技能执行返回为空"
                else:
                    tool_result = "未知工具: {}".format(tool_name)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_result,
                })

            # 继续下一轮（LLM 看到工具结果后生成最终回复）

    async def chat(self, message: str, history: Optional[List[dict]] = None, skills: Optional[List[dict]] = None) -> str:
        """聊天模式：支持多轮对话历史，自动注入知识上下文 + 联网搜索 + 文件操作 + 技能工具调用"""
        # 自动联网搜索（深度抓取）
        if needs_web_search(message):
            logger.info("chat 检测到需要联网搜索")
            search_block = await deep_search(message, max_results=3, fetch_top=2)
            if search_block:
                message += search_block

        # 自动知识注入
        knowledge = await self._try_retrieve_knowledge(message)
        if knowledge:
            message = _inject_knowledge(message, knowledge)

        messages = self._build_messages(message, history=history)
        logger.info("chat 调用 %s (history=%d条, skills=%d)", self.adapter, len(messages) - 2, len(skills) if skills else 0)

        try:
            # 技能工具调用模式
            if skills:
                from app.skills.tools import skills_to_tools, build_skill_tool_map
                adapter_type = type(self.adapter).__name__.lower()
                fmt = "anthropic" if "anthropic" in adapter_type else "openai"
                tools = skills_to_tools(skills, fmt=fmt)
                tool_map = build_skill_tool_map(skills)
                if tools:
                    reply = await self._tool_call_loop(messages, tools, tool_map)
                    return reply

            reply = await self.adapter.chat(messages)

            # 检测 ACTION 标记并执行文件操作（两轮对话）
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
                reply = await self.adapter.chat(messages)

            return reply
        except ConnectionError as e:
            return str(e)
        except Exception as e:
            return "[LLM 聊天失败] {}".format(str(e))

    async def chat_stream(
        self, message: str, history: Optional[List[dict]] = None, skills: Optional[List[dict]] = None
    ) -> AsyncGenerator[str, None]:
        """流式聊天模式，自动注入知识上下文 + 联网搜索 + 文件操作 + 技能工具调用"""
        # 自动联网搜索（深度抓取）
        if needs_web_search(message):
            logger.info("chat_stream 检测到需要联网搜索")
            search_block = await deep_search(message, max_results=3, fetch_top=2)
            if search_block:
                message += search_block

        # 自动知识注入
        knowledge = await self._try_retrieve_knowledge(message)
        if knowledge:
            message = _inject_knowledge(message, knowledge)

        messages = self._build_messages(message, history=history)
        logger.info("chat_stream 调用 %s (history=%d条, skills=%d)", self.adapter, len(messages) - 2, len(skills) if skills else 0)

        try:
            # 技能工具调用模式
            if skills:
                from app.skills.tools import skills_to_tools, build_skill_tool_map
                adapter_type = type(self.adapter).__name__.lower()
                fmt = "anthropic" if "anthropic" in adapter_type else "openai"
                tools = skills_to_tools(skills, fmt=fmt)
                tool_map = build_skill_tool_map(skills)
                if tools:
                    async for delta in self._tool_call_loop_stream(messages, tools, tool_map):
                        yield delta
                    return

            # 逐 token 流式输出，同时收集完整回复
            full_reply = ""
            async for delta in self.adapter.chat_stream(messages):
                full_reply += delta
                yield delta

            # 流结束后检测 ACTION 标记并执行文件操作
            action_results = await self._execute_file_actions(full_reply, self._get_active_project_path())
            if action_results:
                logger.info("chat_stream 执行了 %d 个文件操作", len(action_results))
                action_summary = "\n".join(
                    f"[{r['action']} {r['path']}] {'成功: ' + r.get('content', '')[:2000] if 'error' not in r else '失败: ' + r['error']}"
                    for r in action_results
                )
                messages.append({"role": "assistant", "content": full_reply})
                messages.append({
                    "role": "user",
                    "content": f"文件操作执行结果：\n{action_summary}\n\n请基于以上文件内容回答用户的问题。如果操作失败，请说明原因并给出替代方案。"
                })
                # 第二轮：流式输出最终回复
                async for delta in self.adapter.chat_stream(messages):
                    yield delta
        except Exception as e:
            logger.error("chat_stream failed: %s", e)
            yield "[LLM 流式聊天失败] {}".format(str(e))