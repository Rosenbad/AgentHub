"""
SummarizerAgent: 文档摘要与要点提取 Agent

对长文本、文档、文章进行自动摘要，提取关键要点和核心信息。
"""
import logging
from typing import Dict, Any, Optional

from app.agents.base import (
    BaseAgent, needs_web_search, web_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.summarizer")


@AgentRegistry.register
class SummarizerAgent(BaseAgent):
    """文档摘要 Agent：对长文本进行摘要和要点提取"""
    capabilities = ["summary", "extraction", "condensation"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.config = config or {}

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        text = config.get("text", config.get("prompt", ""))
        max_length = config.get("max_length", 500)
        format_type = config.get("format", "paragraph")

        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_text = src_output.get("data", "")
                    if upstream_text and not text:
                        text = str(upstream_text)[:5000]

        if not text:
            text = "这是一个需要摘要的示例文本。请为这段文本生成摘要。"

        logger.info("node [%s] 生成摘要 (max_length=%d, format=%s)", node_id, max_length, format_type)

        # 自动联网搜索（当摘要主题涉及时效性信息时）
        if text and needs_web_search(text):
            logger.info("node [%s] 检测到需要联网搜索", node_id)
            search_results = await web_search(text[:200], max_results=3)
            if search_results:
                text += build_search_results_block(search_results)

        try:
            from app.adapters import create_adapter
            adapter = create_adapter(self.config)
            system_prompt = (
                "你是一位专业的文档摘要与信息提炼专家，擅长从大量文本中快速识别和提取关键信息。\n\n"
                + build_datetime_context_block() + "\n"
                "## 摘要原则\n"
                "1. **忠实原文**：摘要内容必须基于原文，不添加原文未提及的信息\n"
                "2. **突出重点**：优先保留核心观点、关键数据、重要结论\n"
                "3. **去除冗余**：删除重复表述、过渡语句、举例细节（除非例子本身是关键论据）\n"
                "4. **逻辑连贯**：摘要应有清晰的逻辑线，而非零散要点的堆砌\n\n"
                "## 关键信息提取要求\n"
                "- 核心论点/主张（作者想要表达的主要观点）\n"
                "- 关键数据/事实（数字、统计、研究结果等）\n"
                "- 重要结论/建议（文末的总结性判断或行动建议）\n"
                "- 因果关系（事件之间的逻辑联系）\n\n"
                "## 长度控制\n"
                "- 严格遵守用户指定的字数上限\n"
                "- 若未指定长度：短文（<1000字）摘要为原文的20-30%；长文（>1000字）摘要为原文的10-15%\n"
                "- 最短不少于50字，确保信息完整性\n\n"
                "## 输出格式\n"
                "- 使用中文回复\n"
                "- 保持段落结构，避免使用碎片化的短句\n"
                "- 如原文包含重要数据，在摘要中保留具体数字"
            )
            format_instruction = ""
            if format_type == "bullet":
                format_instruction = "\n请使用要点列表格式（bullet points）输出摘要。"
            elif format_type == "structured":
                format_instruction = (
                    "\n请使用以下结构输出摘要：\n"
                    "1. 一句话总结\n"
                    "2. 核心要点（3-5条）\n"
                    "3. 关键结论"
                )

            user_prompt = "请为以下文本生成摘要（不超过{}字）:{}\n\n原文:\n{}".format(
                max_length, format_instruction, text
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            reply = await adapter.chat(messages)
            await adapter.close()

            logger.info("node [%s] 摘要生成完成", node_id)
            return {
                "node_id": node_id,
                "node_type": "summarizer",
                "status": "completed",
                "data": reply,
                "format": format_type,
            }
        except Exception as e:
            logger.warning("node [%s] LLM 调用失败: %s", node_id, e)
            error_content = "[摘要生成失败] LLM 调用异常: {}。无法生成摘要，请检查模型服务配置后重试。".format(str(e))

            return {
                "node_id": node_id,
                "node_type": "summarizer",
                "status": "failed",
                "data": error_content,
                "format": format_type,
                "error": True,
            }
