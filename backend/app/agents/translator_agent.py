"""
TranslatorAgent: 多语言翻译与本地化 Agent

支持中、英、日、韩、法、德、西等多语言互译，并提供本地化建议。
"""
import logging
from typing import Dict, Any, Optional

from app.agents.base import (
    BaseAgent, needs_web_search, web_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.translator")


@AgentRegistry.register
class TranslatorAgent(BaseAgent):
    """多语言翻译 Agent：支持多种语言之间的翻译与本地化"""
    capabilities = ["translate", "localization", "i18n", "multilingual"]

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
        source_lang = config.get("source_lang", "auto")
        target_lang = config.get("target_lang", "zh")
        style = config.get("style", "neutral")

        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    upstream_text = src_output.get("data", "")
                    if upstream_text and not text:
                        text = str(upstream_text)[:3000]

        if not text:
            text = "Hello, world!"

        logger.info("node [%s] 翻译 (%s -> %s)", node_id, source_lang, target_lang)

        try:
            from app.adapters import create_adapter
            adapter = create_adapter(self.config)
            system_prompt = (
                "你是一位精通多语言的专业翻译专家，具备深厚的双语功底和跨文化理解能力。\n\n"
                + build_datetime_context_block() + "\n"
                "## 翻译质量要求\n"
                "1. **准确性**：忠实传达原文含义，不遗漏、不添加、不曲解\n"
                "2. **流畅性**：译文应符合目标语言的表达习惯，读起来自然通顺\n"
                "3. **风格一致**：保持原文的语气、语域和风格（正式/非正式/技术/文学等）\n"
                "4. **专业性**：专业术语翻译准确，行业用语地道\n\n"
                "## 术语处理规则\n"
                "- 首次出现的专业术语，在译文后括号标注原文，如：人工智能（Artificial Intelligence）\n"
                "- 广为人知的专有名词（如品牌名、人名）保留原文不翻译\n"
                "- 存在多种译法的术语，选择该领域最常用的译法\n"
                "- 对于无公认译法的新概念，可提供意译并标注原文\n\n"
                "## 格式规范\n"
                "- 保留原文的段落结构、列表格式和标点风格\n"
                "- 中文翻译使用简体中文，除非明确要求繁体\n"
                "- 数字、日期、单位等按目标语言习惯转换\n\n"
                "## 输出要求\n"
                "- 只返回翻译结果，不添加解释或点评\n"
                "- 若原文有明显错误，在译文末尾以[译注]形式标注"
            )
            user_prompt = "源语言: {}\n目标语言: {}\n风格: {}\n\n原文:\n{}".format(
                source_lang, target_lang, style, text
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            reply = await adapter.chat(messages)
            await adapter.close()

            logger.info("node [%s] 翻译完成", node_id)
            return {
                "node_id": node_id,
                "node_type": "translator",
                "status": "completed",
                "data": reply,
                "source_lang": source_lang,
                "target_lang": target_lang,
            }
        except Exception as e:
            logger.warning("node [%s] LLM 调用失败: %s", node_id, e)
            error_content = "[翻译失败] LLM 调用异常: {}。无法完成翻译，请检查模型服务配置后重试。".format(str(e))

            return {
                "node_id": node_id,
                "node_type": "translator",
                "status": "failed",
                "data": error_content,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "error": True,
            }
