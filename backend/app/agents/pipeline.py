"""
Pipeline 复杂度分级模块

定义三种流水线复杂度模式：
- flash: 快速修复模式 (< 30 分钟)，仅 LLM Agent 直接生成方案
- standard: 标准开发模式，Analyze → Plan → Execute → Review 四阶段
- enterprise: 企业关键项目模式，Analyze → Plan → Design → Execute → Test → Review 六阶段

同时提供复杂度自动判断函数，根据需求文本特征自动选择合适的模式。
"""
import re
import logging
from enum import Enum
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field

logger = logging.getLogger("agenthub.pipeline")

# 复杂度关键词配置
HIGH_COMPLEXITY_KEYWORDS: Set[str] = {
    'security', 'critical', 'compliance', 'enterprise', 'architecture',
    'performance', 'scalability', 'distributed', 'microservices', 'kubernetes',
    'production', 'mission-critical', 'high-availability', 'disaster-recovery',
    'GDPR', 'SOC2', 'ISO27001', 'PCI-DSS', 'HIPAA', 'audit', 'authentication',
    'authorization', 'encryption', 'refactor', 'migration', 'upgrade',
}

MEDIUM_COMPLEXITY_KEYWORDS: Set[str] = {
    'feature', 'API', 'database', 'cache', 'queue', 'workflow',
    'integration', 'plugin', 'extension', 'module', 'service',
    'CRUD', 'REST', 'GraphQL', 'WebSocket', 'gRPC',
    'CI/CD', 'deployment', 'container', 'Docker',
}

FLASH_KEYWORDS: Set[str] = {
    'fix', 'bug', 'hotfix', 'quick', 'quick-fix', 'patch',
    'tweak', 'adjust', 'small', 'simple', 'minor', 'change',
}


@dataclass
class StageDefinition:
    """流水线阶段定义"""
    key: str
    name: str
    description: str
    agents: List[str]
    required_for_modes: List[str] = field(default_factory=list)


@dataclass
class PipelineModeDefinition:
    """流水线模式定义"""
    key: str
    name: str
    description: str
    stages: List[str]
    max_duration_minutes: int
    max_retries: int
    quality_threshold: float


class PipelineMode(str, Enum):
    """流水线复杂度模式枚举"""
    FLASH = 'flash'
    STANDARD = 'standard'
    ENTERPRISE = 'enterprise'


class PipelineStage(str, Enum):
    """流水线阶段枚举"""
    ANALYZE = 'analyze'
    PLAN = 'plan'
    DESIGN = 'design'
    EXECUTE = 'execute'
    TEST = 'test'
    REVIEW = 'review'
    DELIVER = 'deliver'


# 阶段定义
STAGE_DEFINITIONS: Dict[str, StageDefinition] = {
    'analyze': StageDefinition(
        key='analyze',
        name='需求分析',
        description='理解用户需求，分析任务范围和约束条件',
        agents=['llm', 'search'],
        required_for_modes=['standard', 'enterprise'],
    ),
    'plan': StageDefinition(
        key='plan',
        name='任务规划',
        description='制定详细的执行计划，拆解为可执行的子任务',
        agents=['llm'],
        required_for_modes=['standard', 'enterprise'],
    ),
    'design': StageDefinition(
        key='design',
        name='架构设计',
        description='进行技术架构设计和详细设计（仅企业模式）',
        agents=['llm'],
        required_for_modes=['enterprise'],
    ),
    'execute': StageDefinition(
        key='execute',
        name='执行实现',
        description='根据计划执行具体的编码、配置等工作',
        agents=['llm', 'code', 'deploy'],
        required_for_modes=['standard', 'enterprise', 'flash'],
    ),
    'test': StageDefinition(
        key='test',
        name='测试验证',
        description='编写和运行测试用例，验证功能正确性',
        agents=['llm', 'code'],
        required_for_modes=['enterprise'],
    ),
    'review': StageDefinition(
        key='review',
        name='代码审查',
        description='审查实现质量，提出改进建议',
        agents=['llm', 'search'],
        required_for_modes=['standard', 'enterprise'],
    ),
    'deliver': StageDefinition(
        key='deliver',
        name='交付部署',
        description='最终交付产物部署和文档整理',
        agents=['llm', 'deploy'],
        required_for_modes=['standard', 'enterprise'],
    ),
}

# 模式定义
PIPELINE_MODE_DEFINITIONS: Dict[str, PipelineModeDefinition] = {
    'flash': PipelineModeDefinition(
        key='flash',
        name='快速修复',
        description='适用于简单、快速的修复任务，如 Bug 修复、配置调整等',
        stages=['execute'],
        max_duration_minutes=30,
        max_retries=1,
        quality_threshold=5.0,
    ),
    'standard': PipelineModeDefinition(
        key='standard',
        name='标准开发',
        description='适用于常规功能开发，包含分析、规划、执行、审查四个阶段',
        stages=['analyze', 'plan', 'execute', 'review'],
        max_duration_minutes=180,
        max_retries=2,
        quality_threshold=6.0,
    ),
    'enterprise': PipelineModeDefinition(
        key='enterprise',
        name='企业关键',
        description='适用于关键业务系统，包含完整的分析、设计、执行、测试、审查流程',
        stages=['analyze', 'plan', 'design', 'execute', 'test', 'review'],
        max_duration_minutes=480,
        max_retries=3,
        quality_threshold=7.0,
    ),
}


def detect_complexity(user_request: str) -> PipelineMode:
    """
    根据用户请求自动检测并返回合适的流水线复杂度模式

    检测逻辑:
    1. 首先检查是否匹配快速修复关键词 → flash
    2. 然后检查是否包含高复杂度关键词 → enterprise
    3. 最后检查是否包含中等复杂度关键词 → standard
    4. 默认返回 standard

    Args:
        user_request: 用户的需求描述文本

    Returns:
        PipelineMode: 建议的流水线模式
    """
    text = user_request.lower()
    words = set(re.findall(r'\b\w+\b', text))

    # 检查快速修复场景
    flash_score = sum(1 for kw in FLASH_KEYWORDS if kw in text)
    if flash_score >= 2 or (len(user_request) < 200 and flash_score >= 1):
        logger.info("检测为 flash 模式 (快速修复)")
        return PipelineMode.FLASH

    # 检查企业关键场景
    enterprise_score = sum(1 for kw in HIGH_COMPLEXITY_KEYWORDS if kw in text)
    if enterprise_score >= 2 or (enterprise_score >= 1 and len(user_request) > 500):
        logger.info("检测为 enterprise 模式 (企业关键)")
        return PipelineMode.ENTERPRISE

    # 检查标准开发场景
    medium_score = sum(1 for kw in MEDIUM_COMPLEXITY_KEYWORDS if kw in text)
    if medium_score >= 2 or len(user_request) > 300:
        logger.info("检测为 standard 模式 (标准开发)")
        return PipelineMode.STANDARD

    # 默认标准模式
    logger.info("使用默认 standard 模式")
    return PipelineMode.STANDARD


def get_stages_for_mode(mode: PipelineMode) -> List[str]:
    """
    获取指定模式对应的流水线阶段列表

    Args:
        mode: 流水线模式

    Returns:
        阶段 key 列表
    """
    definition = PIPELINE_MODE_DEFINITIONS.get(mode.value)
    if definition:
        return definition.stages
    return PIPELINE_MODE_DEFINITIONS['standard'].stages


def get_stage_definition(stage_key: str) -> Optional[StageDefinition]:
    """获取阶段定义"""
    return STAGE_DEFINITIONS.get(stage_key)


def get_mode_definition(mode: PipelineMode) -> PipelineModeDefinition:
    """获取模式定义"""
    return PIPELINE_MODE_DEFINITIONS.get(mode.value, PIPELINE_MODE_DEFINITIONS['standard'])


def get_all_agents_for_mode(mode: PipelineMode) -> List[str]:
    """
    获取指定模式下所有可能用到的 Agent 类型列表

    Args:
        mode: 流水线模式

    Returns:
        Agent 类型列表
    """
    stages = get_stages_for_mode(mode)
    agents_set = set()
    for stage_key in stages:
        stage_def = get_stage_definition(stage_key)
        if stage_def:
            agents_set.update(stage_def.agents)
    return list(agents_set)


def estimate_task_duration(user_request: str, mode: PipelineMode) -> int:
    """
    估算任务预计耗时（分钟）

    Args:
        user_request: 用户需求
        mode: 流水线模式

    Returns:
        预计耗时（分钟）
    """
    base = PIPELINE_MODE_DEFINITIONS.get(mode.value, PIPELINE_MODE_DEFINITIONS['standard']).max_duration_minutes

    # 根据文本长度调整
    length_factor = len(user_request) / 500
    if length_factor > 1:
        base = int(base * min(length_factor, 3))

    return base


def should_require_human_review(mode: PipelineMode, score: float) -> bool:
    """
    判断是否需要人工介入审查

    Args:
        mode: 流水线模式
        score: 当前评分

    Returns:
        是否需要人工介入
    """
    threshold = PIPELINE_MODE_DEFINITIONS.get(mode.value, PIPELINE_MODE_DEFINITIONS['standard']).quality_threshold
    return score < threshold


def get_next_stage(current_stage: str, mode: PipelineMode) -> Optional[str]:
    """
    获取下一阶段

    Args:
        current_stage: 当前阶段
        mode: 流水线模式

    Returns:
        下一阶段 key，如果已是最后阶段则返回 None
    """
    stages = get_stages_for_mode(mode)
    try:
        idx = stages.index(current_stage)
        if idx + 1 < len(stages):
            return stages[idx + 1]
    except ValueError:
        pass
    return None


def get_stage_index(stage_key: str, mode: PipelineMode) -> int:
    """获取阶段在模式中的索引位置"""
    stages = get_stages_for_mode(mode)
    try:
        return stages.index(stage_key)
    except ValueError:
        return -1


def format_stage_transition(from_stage: Optional[str], to_stage: Optional[str]) -> str:
    """格式化阶段切换提示文本"""
    if from_stage and to_stage:
        from_def = STAGE_DEFINITIONS.get(from_stage)
        to_def = STAGE_DEFINITIONS.get(to_stage)
        from_name = from_def.name if from_def else from_stage
        to_name = to_def.name if to_def else to_stage
        return f"🔄 阶段切换：{from_name} → {to_name}"
    elif to_stage:
        to_def = STAGE_DEFINITIONS.get(to_stage)
        to_name = to_def.name if to_def else to_stage
        return f"🚀 开始阶段：{to_name}"
    return ""
