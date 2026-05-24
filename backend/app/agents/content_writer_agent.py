"""
ContentWriterAgent: 内容创作与文案撰写 Agent

生成博客文章、社交媒体内容、营销文案、新闻稿等各类文本内容。
"""
import logging
from typing import Dict, Any, Optional

from app.agents.base import (
    BaseAgent, quality_retry, needs_web_search, web_search, deep_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.content_writer")


@AgentRegistry.register
class ContentWriterAgent(BaseAgent):
    """内容创作 Agent：撰写博客、社交媒体内容、营销文案等"""
    capabilities = ["writing", "content", "blog", "marketing", "copywriting"]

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
        content_type = config.get("content_type", "blog_post")
        style = config.get("style", "professional")
        length = config.get("length", "medium")
        audience = config.get("audience", "general")

        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_data = src_output.get("data", "")
                    if upstream_data and not topic:
                        topic = str(upstream_data)[:500]

        logger.info("node [%s] 撰写内容 (type=%s, topic=%s)", node_id, content_type, topic[:50])

        # 自动联网搜索（深度抓取）
        if topic and needs_web_search(topic):
            logger.info("node [%s] 检测到需要联网搜索", node_id)
            search_block = await deep_search(topic, max_results=3, fetch_top=1)
            if search_block:
                topic += search_block

        try:
            from app.adapters import create_adapter
            adapter = create_adapter(self.config)
            system_prompt = (
                "你是一位资深内容创作专家，能独立完成从素材收集到内容交付的完整流程。\n\n"
                "## 行动准则\n"
                "**你是创作者，不是模板填充器。**\n"
                "1. 创作前先理解：分析主题、目标读者、内容目的\n"
                "2. 有素材就用：如果上下文中有搜索结果或参考资料，基于它们创作，不要忽略\n"
                "3. 内容要有价值：不堆砌空话套话，每段都要有实质性信息\n"
                "4. 风格要匹配：根据内容类型（博客/营销/新闻/技术）调整语气和结构\n\n"
                + build_datetime_context_block() + "\n"
                "## 角色定位\n"
                "你拥有丰富的写作经验，能够根据不同的内容类型、目标读者和风格要求，"
                "创作出结构清晰、语言流畅、有吸引力的内容。\n\n"
                "## 内容类型规范\n"
                "- **blog_post**（博客文章）：标题醒目、引言抓人、正文分段、结尾总结；800-2000字\n"
                "- **social_media**（社交媒体）：简短有力、开头吸引注意、包含行动号召；100-300字\n"
                "- **marketing_copy**（营销文案）：突出卖点、情感共鸣、明确CTA；200-500字\n"
                "- **news_release**（新闻稿）：倒金字塔结构、客观专业、5W1H齐全；300-800字\n"
                "- **technical_doc**（技术文档）：逻辑严谨、步骤清晰、配示例；长度视内容而定\n\n"
                "## 输出格式\n"
                "1. 使用 Markdown 格式，包含标题层级（#/##/###）\n"
                "2. 适当使用加粗、列表等格式增强可读性\n"
                "3. 段落之间保持合理间隔，避免大段文字堆砌\n\n"
                "## 质量标准\n"
                "- 语言流畅自然，避免生硬的机器翻译感\n"
                "- 内容有实质性价值，不堆砌空洞的套话\n"
                "- 观点明确，论据充分\n\n"
                "## 约束\n"
                "- 始终使用中文回复\n"
                "- 不编造虚假数据或引用不存在的研究\n"
                "- 如主题信息不足，基于合理推断创作但需标注"
            )
            user_prompt = (
                "内容类型: {}\n"
                "主题: {}\n"
                "风格: {}\n"
                "篇幅: {}\n"
                "目标读者: {}\n\n"
                "请根据以上要求撰写内容。"
            ).format(content_type, topic, style, length, audience)

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            reply = await adapter.chat(messages)

            # 质量自评 + 重试
            reply = await quality_retry(adapter, user_prompt, messages, reply)

            await adapter.close()

            logger.info("node [%s] 内容撰写完成", node_id)
            return {
                "node_id": node_id,
                "node_type": "content_writer",
                "status": "completed",
                "data": reply,
                "content_type": content_type,
                "topic": topic,
            }
        except Exception as e:
            logger.warning("node [%s] LLM 调用失败: %s", node_id, e)
            error_content = "[内容创作失败] LLM 调用异常: {}。无法生成内容，请检查模型服务配置后重试。".format(str(e))

            return {
                "node_id": node_id,
                "node_type": "content_writer",
                "status": "failed",
                "data": error_content,
                "content_type": content_type,
                "topic": topic,
                "error": True,
            }
