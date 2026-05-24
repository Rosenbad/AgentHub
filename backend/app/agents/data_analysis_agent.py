"""
DataAnalysisAgent: 数据分析与洞察生成 Agent

对输入数据进行分析，生成统计摘要、趋势洞察和可视化建议。
"""
import json
import logging
from typing import Dict, Any, Optional

from app.agents.base import (
    BaseAgent, needs_web_search, web_search,
    build_datetime_context_block, build_search_results_block,
)
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.data_analysis")


@AgentRegistry.register
class DataAnalysisAgent(BaseAgent):
    """数据分析 Agent：分析输入数据，生成洞察与可视化建议"""
    capabilities = ["data", "analysis", "visualization", "statistics"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.config = config or {}

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        data_source = config.get("data", config.get("prompt", ""))
        analysis_type = config.get("analysis_type", "general")

        if input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    data_source = src_output.get("data", data_source)
                    if data_source:
                        break

        logger.info("node [%s] 分析数据 (type=%s)", node_id, analysis_type)

        try:
            from app.adapters import create_adapter
            adapter = create_adapter(self.config)
            system_prompt = (
                "你是一位专业的数据分析师，擅长从原始数据中提取有价值的洞察和可行建议。\n\n"
                + build_datetime_context_block() + "\n"
                "## 输出结构（必须严格按此顺序输出）\n\n"
                "### 1. 数据概览\n"
                "- 数据规模：记录数、字段数、时间跨度\n"
                "- 数据质量：缺失值、异常值、数据完整性评估\n"
                "- 数据类型：数值型/分类型/时间型字段分布\n\n"
                "### 2. 关键指标\n"
                "- 核心统计量：均值、中位数、标准差、极值\n"
                "- 分布特征：数据集中度、偏态、峰度\n"
                "- 重要比率：占比、增长率、同比/环比变化\n\n"
                "### 3. 趋势分析\n"
                "- 时间趋势：数据随时间的变化规律\n"
                "- 相关性分析：变量之间的关联关系\n"
                "- 异常检测：偏离正常范围的数据点及可能原因\n\n"
                "### 4. 洞察与发现\n"
                "- 3-5条关键洞察，每条包含：发现描述 + 数据支撑 + 业务含义\n"
                "- 区分确定性结论与推测性判断\n\n"
                "### 5. 可视化建议\n"
                "- 推荐图表类型（折线图/柱状图/饼图/散点图/热力图等）及适用场景\n"
                "- 说明为何该图表类型适合展示对应数据\n"
                "- 建议配色和标注要点\n\n"
                "### 6. 行动建议\n"
                "- 基于数据洞察提出2-3条可操作的建议\n"
                "- 每条建议说明预期效果和实施优先级\n\n"
                "## 输出规范\n"
                "- 使用中文回复，Markdown格式\n"
                "- 数据引用需精确到小数点后2位\n"
                "- 避免主观臆断，结论必须有数据支撑"
            )
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "分析类型: {}\n数据:\n{}".format(analysis_type, str(data_source)[:3000])},
            ]
            reply = await adapter.chat(messages)
            await adapter.close()

            logger.info("node [%s] 分析完成", node_id)
            return {
                "node_id": node_id,
                "node_type": "data_analysis",
                "status": "completed",
                "data": reply,
                "analysis_type": analysis_type,
            }
        except Exception as e:
            logger.warning("node [%s] LLM 调用失败: %s", node_id, e)
            error_content = "[数据分析失败] LLM 调用异常: {}。无法完成分析，请检查模型服务配置后重试。".format(str(e))

            return {
                "node_id": node_id,
                "node_type": "data_analysis",
                "status": "failed",
                "data": error_content,
                "analysis_type": analysis_type,
                "error": True,
            }
