"""
OrchestratorAgent: 任务分解与协调 Agent

将用户的复杂请求分解为多个子任务，分配给不同的 Agent 执行，
然后汇总所有结果，生成最终的综合性回复。

工作流程:
1. 收到用户请求 → 调用 LLM 分析并分解为子任务列表
2. 对每个子任务，调用对应 Agent 的 execute 方法执行
3. 收集所有子任务执行结果
4. 调用 LLM 合成最终回复
"""
import json
import logging
from typing import Dict, Any, Optional, List

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.adapters import create_adapter

logger = logging.getLogger("agenthub.agents.orchestrator")

DECOMPOSITION_PROMPT = """你是一个任务分解专家。请将用户的复杂请求分解为多个可以并行或串行执行的子任务。

对于每个子任务，你需要指定:
- agent: 最适合执行该任务的 Agent 类型（可用类型: {available_agents}）
- task: 子任务的详细描述
- depends_on: 依赖的子任务索引列表（本任务需要等待哪些子任务完成后才能开始，-1 表示无依赖）

请以 JSON 格式返回，格式如下:
{{
  "analysis": "对用户请求的简要分析",
  "subtasks": [
    {{"agent": "agent类型", "task": "子任务描述", "depends_on": [-1]}},
    {{"agent": "agent类型", "task": "子任务描述", "depends_on": [0]}}
  ]
}}

只返回 JSON，不要包含其他内容。
"""

SYNTHESIS_PROMPT = """你是一个任务结果合成专家。请汇总以下所有子任务的执行结果，生成一个完整的综合性回复。

原始请求: {original_request}

子任务结果:
{subtask_results}

请生成一个连贯、完整、有用的回复，清晰地呈现每个子任务的成果。
"""


@AgentRegistry.register
class OrchestratorAgent(BaseAgent):
    """协调 Agent：分解任务 → 协调执行 → 合成结果"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self._config = config
        self.adapter = create_adapter(config)

    def _parse_subtasks(self, llm_output: str) -> List[dict]:
        """从 LLM 输出中解析子任务列表"""
        json_str = llm_output.strip()
        if json_str.startswith("```"):
            lines = json_str.split("\n")
            start = 0
            for i, line in enumerate(lines):
                if line.strip().startswith("```"):
                    start = i + 1
                    break
            json_str = "\n".join(lines[start:])
            if json_str.endswith("```"):
                json_str = json_str[:-3].strip()

        try:
            parsed = json.loads(json_str)
            return parsed.get("subtasks", [])
        except json.JSONDecodeError:
            logger.warning("Failed to parse subtasks from: %s", llm_output[:200])
            return [{"agent": "llm", "task": llm_output, "depends_on": [-1]}]

    def _get_available_agents(self) -> str:
        agents = AgentRegistry.list_types()
        return ", ".join(
            "{}: {}".format(k, v) for k, v in agents.items()
            if k != "orchestrator"
        )

    async def _execute_subtask(self, agent_type: str, task: str) -> Dict[str, Any]:
        agent_cls = AgentRegistry.get(agent_type)
        if agent_cls is None:
            return {
                "agent": agent_type,
                "task": task,
                "status": "failed",
                "error": "Agent 类型 '{}' 不存在".format(agent_type),
                "result": None,
            }

        try:
            agent = agent_cls(config=self._config) if self._config else agent_cls()
            result = await agent.execute(
                node_id="orchestrator_subtask",
                config={"message": task, "query": task},
                input_data=None,
            )
            return {
                "agent": agent_type,
                "task": task,
                "status": result.get("status", "completed"),
                "result": result.get("data", str(result)),
            }
        except Exception as e:
            logger.exception("Subtask execution failed: agent=%s task=%s", agent_type, task)
            return {
                "agent": agent_type,
                "task": task,
                "status": "failed",
                "error": str(e),
                "result": None,
            }

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行协调任务"""
        user_request = config.get("message", "")
        if not user_request and input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    user_request = src_output.get("data", "")
                    if user_request:
                        break

        if not user_request:
            return {
                "node_id": node_id,
                "node_type": "orchestrator",
                "status": "failed",
                "data": "缺少用户请求",
            }

        logger.info("Orchestrator [%s] 开始分解任务: %s", node_id, user_request[:100])

        # 1. 分解任务
        try:
            available = self._get_available_agents()
            decomp_messages = [
                {"role": "system", "content": DECOMPOSITION_PROMPT.format(available_agents=available)},
                {"role": "user", "content": user_request},
            ]
            decomp_output = await self.adapter.chat(decomp_messages, max_tokens=2048)
            subtasks = self._parse_subtasks(decomp_output)
        except Exception as e:
            logger.error("Task decomposition failed: %s", e)
            subtasks = [{"agent": "llm", "task": user_request, "depends_on": [-1]}]

        logger.info("Orchestrator [%s] 分解为 %d 个子任务", node_id, len(subtasks))

        # 2. 执行子任务（按依赖关系）
        subtask_results = []
        completed = {}

        remaining = list(range(len(subtasks)))
        while remaining:
            batch = []
            for idx in list(remaining):
                deps = subtasks[idx].get("depends_on", [-1])
                if deps == [-1] or all(d in completed for d in deps if d != -1):
                    batch.append(idx)
                    remaining.remove(idx)

            if not batch:
                batch.append(remaining.pop(0))

            for idx in batch:
                st = subtasks[idx]
                result = await self._execute_subtask(
                    agent_type=st.get("agent", "llm"),
                    task=st.get("task", user_request),
                )
                completed[idx] = result
                subtask_results.append(result)

        # 3. 合成结果
        try:
            results_text = "\n\n".join(
                "【子任务 {}/{}】Agent: {} | 状态: {}\n结果: {}".format(
                    i + 1, len(subtask_results),
                    r.get("agent", "?"),
                    r.get("status", "?"),
                    str(r.get("result", r.get("error", "无数据")))[:500],
                )
                for i, r in enumerate(subtask_results)
            )

            synth_messages = [
                {"role": "system", "content": SYNTHESIS_PROMPT.format(
                    original_request=user_request,
                    subtask_results=results_text,
                )},
                {"role": "user", "content": "请合成以上结果。"},
            ]
            final_output = await self.adapter.chat(synth_messages, max_tokens=2048)
        except Exception as e:
            logger.error("Synthesis failed: %s", e)
            parts = ["## 协调执行结果\n"]
            for i, r in enumerate(subtask_results):
                status_icon = "✅" if r.get("status") == "completed" else "❌"
                parts.append("### {}. {} ({}) {}\n{}\n".format(
                    i + 1, r.get("agent", "?"), r.get("status", "?"),
                    status_icon,
                    r.get("result", r.get("error", "无数据")),
                ))
            final_output = "\n".join(parts)

        return {
            "node_id": node_id,
            "node_type": "orchestrator",
            "status": "completed",
            "data": final_output,
            "subtasks": subtask_results,
            "decomposition": subtasks,
        }

    async def chat(self, message: str, history: Optional[List[dict]] = None) -> str:
        """聊天接口 - 直接执行协调"""
        result = await self.execute(
            node_id="chat",
            config={"message": message},
            input_data=None,
        )
        return result.get("data", "协调执行失败")

    async def chat_stream(self, message: str, history: Optional[List[dict]] = None):
        """流式聊天接口"""
        result = await self.execute(
            node_id="chat",
            config={"message": message},
            input_data=None,
        )
        yield result.get("data", "协调执行失败")