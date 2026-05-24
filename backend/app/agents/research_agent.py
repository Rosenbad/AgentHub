"""
ResearchAgent: 深度研究与多源信息综合 Agent

对指定主题进行深度研究，综合多个来源的信息，生成研究报告。
"""
import logging
from typing import Dict, Any, Optional

from app.agents.base import (
    BaseAgent, quality_retry, needs_web_search, web_search, deep_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.research")


@AgentRegistry.register
class ResearchAgent(BaseAgent):
    """深度研究 Agent：对主题进行深度调研，综合多源信息生成报告"""
    capabilities = ["research", "analysis", "report", "synthesis"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.config = config or {}

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        topic = config.get("topic", config.get("prompt", ""))
        depth = config.get("depth", "medium")
        sources = config.get("sources", [])
        focus_areas = config.get("focus_areas", [])

        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_data = src_output.get("data", "")
                    if upstream_data:
                        if isinstance(upstream_data, list):
                            sources = upstream_data
                        elif not topic:
                            topic = str(upstream_data)[:500]

        if not topic:
            topic = "人工智能发展趋势"

        logger.info("node [%s] 深度研究 (topic=%s, depth=%s)", node_id, topic, depth)

        # 自动联网搜索（深度抓取）
        search_block = ""
        if topic and needs_web_search(topic):
            logger.info("node [%s] 检测到需要联网搜索", node_id)
            search_block = await deep_search(topic, max_results=5, fetch_top=3)

        try:
            from app.adapters import create_adapter
            adapter = create_adapter(self.config)

            source_text = ""
            if sources:
                if isinstance(sources, list):
                    for s in sources[:5]:
                        if isinstance(s, dict):
                            source_text += "- {}: {}\n".format(
                                s.get("title", ""), s.get("snippet", "")
                            )
                else:
                    source_text = str(sources)[:1000]

            # 合并搜索结果到 source_text
            if search_block:
                source_text += "\n" + search_block

            focus_text = ""
            if focus_areas:
                focus_text = "重点关注领域:\n" + "\n".join(
                    "- {}".format(f) for f in focus_areas
                )

            depth_instruction = ""
            if depth == "deep":
                depth_instruction = (
                    "\n请进行深度研究，包括：历史背景、现状分析、"
                    "未来趋势、关键参与者、技术细节、挑战与机遇。"
                )
            elif depth == "quick":
                depth_instruction = "\n请提供简明扼要的快速调研概述。"

            system_prompt = (
                "你是一位资深研究分析师，能独立完成从信息收集到报告撰写的完整研究流程。\n\n"
                "## 行动准则\n"
                "**你是研究员，不是摘要生成器。**\n"
                "1. 有搜索结果就用：上下文中的搜索结果和网页正文是你的研究素材，必须基于它们撰写报告\n"
                "2. 没有素材就搜索：如果上下文中没有足够信息，你应该主动搜索获取\n"
                "3. 报告要有深度：不能只列标题和链接，要分析、对比、总结，给出有洞察的结论\n"
                "4. 数据要具体：引用具体的数字、日期、事件，不要泛泛而谈\n\n"
                + build_datetime_context_block() + "\n"
                "## 研究报告结构\n"
                "1. **研究概述**：简述研究主题、目的和方法论（2-3句话）\n"
                "2. **背景与现状**：梳理主题的历史脉络和当前发展状况\n"
                "3. **核心发现**：列出3-5个最重要的研究发现，每个附带论据支撑\n"
                "4. **深度分析**：对核心发现进行因果分析、对比分析或趋势分析\n"
                "5. **关键参与者**：识别该领域的重要角色（人物、机构、技术等）\n"
                "6. **挑战与机遇**：客观分析面临的风险和潜在的发展机会\n"
                "7. **结论与建议**：总结核心观点，提出可操作的建议\n\n"
                "## 引用规范\n"
                "- 对于事实性陈述，标注信息来源（如：根据XX机构2024年报告...）\n"
                "- 区分事实陈述与个人观点，观点需标注\"分析认为\"\n"
                "- 对于数据引用，注明数据来源和时间节点\n"
                "- 如无可靠来源支撑，明确标注\"此为推断\"或\"待验证\"\n\n"
                "## 分析深度指导\n"
                "- **快速调研**：提供概述性报告，侧重现状和趋势（500-800字）\n"
                "- **标准研究**：全面分析报告，包含上述完整结构（1000-2000字）\n"
                "- **深度研究**：详尽分析，多角度论证，包含案例分析（2000-3000字）\n\n"
                "## 质量标准\n"
                "- 论点有据可查，不编造数据或引用\n"
                "- 分析逻辑严密，避免循环论证\n"
                "- 保持客观中立，呈现多方观点\n"
                "- 使用中文回复，Markdown格式输出"
            )
            user_prompt = (
                "研究主题: {}\n"
                "研究深度: {}\n"
                "{}{}\n"
                "参考来源:\n{}"
            ).format(topic, depth, depth_instruction, focus_text, source_text or "无")

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            reply = await adapter.chat(messages)

            # 质量自评 + 重试
            reply = await quality_retry(adapter, user_prompt, messages, reply)

            await adapter.close()

            logger.info("node [%s] 研究完成", node_id)
            return {
                "node_id": node_id,
                "node_type": "research",
                "status": "completed",
                "data": reply,
                "topic": topic,
                "depth": depth,
            }
        except Exception as e:
            logger.warning("node [%s] LLM 调用失败: %s", node_id, e)
            error_content = "[研究失败] LLM 调用异常: {}。无法完成研究，请检查模型服务配置后重试。".format(str(e))

            return {
                "node_id": node_id,
                "node_type": "research",
                "status": "failed",
                "data": error_content,
                "topic": topic,
                "depth": depth,
                "error": True,
            }
