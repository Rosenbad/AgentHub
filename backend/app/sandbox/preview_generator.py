"""
预览生成模块
生成用户确认卡片内容
"""
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import IntEnum

from .config import RiskLevel
from .operation_analyzer import OperationPreview, AnalysisResult

logger = logging.getLogger("agenthub.sandbox.preview")


@dataclass
class RiskBadge:
    """
    风险徽章数据类
    """
    level: RiskLevel
    label: str
    color: str
    bg_color: str
    icon: str

    @staticmethod
    def from_level(level: RiskLevel) -> "RiskBadge":
        """根据风险级别获取徽章信息"""
        badges = {
            RiskLevel.CRITICAL: RiskBadge(
                level=RiskLevel.CRITICAL,
                label="🔴 致命",
                color="#DC2626",
                bg_color="#FEE2E2",
                icon="skull"
            ),
            RiskLevel.HIGH: RiskBadge(
                level=RiskLevel.HIGH,
                label="🟠 高危",
                color="#EA580C",
                bg_color="#FFEDD5",
                icon="alert-triangle"
            ),
            RiskLevel.MEDIUM: RiskBadge(
                level=RiskLevel.MEDIUM,
                label="🟡 中等",
                color="#CA8A04",
                bg_color="#FEF9C3",
                icon="alert-circle"
            ),
            RiskLevel.LOW: RiskBadge(
                level=RiskLevel.LOW,
                label="🟢 低风险",
                color="#16A34A",
                bg_color="#DCFCE7",
                icon="check-circle"
            ),
        }
        return badges.get(level, badges[RiskLevel.LOW])


@dataclass
class OperationCard:
    """
    单个操作卡片数据类
    """
    id: str
    operation_type: str
    risk_badge: RiskBadge
    code_snippet: str
    line_number: int
    description: str
    safe_alternative: Optional[str]
    requires_confirmation: bool
    is_confirmed: bool = False


@dataclass
class OperationPreviewCard:
    """
    操作预览卡片数据类
    包含所有需要展示给用户的信息
    """
    # 整体统计
    total_operations: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int

    # 风险评估
    overall_risk_level: RiskLevel
    overall_risk_badge: RiskBadge
    can_auto_execute: bool

    # 操作列表（按风险级别分组）
    critical_operations: List[OperationCard] = field(default_factory=list)
    high_operations: List[OperationCard] = field(default_factory=list)
    medium_operations: List[OperationCard] = field(default_factory=list)
    low_operations: List[OperationCard] = field(default_factory=list)

    # 警告信息
    warnings: List[str] = field(default_factory=list)

    # UI 显示信息
    title: str = ""
    subtitle: str = ""
    confirm_button_text: str = "执行代码"
    cancel_button_text: str = "取消"
    requires_review: bool = False

    # 执行信息
    execution_summary: str = ""
    confirmed_count: int = 0
    unconfirmed_count: int = 0


class PreviewGenerator:
    """
    预览生成器
    根据分析结果生成用户确认卡片内容
    """

    def __init__(self):
        self._operation_id_counter = 0

    def generate_preview(
        self,
        operations: List[OperationPreview],
        analysis_result: Optional[AnalysisResult] = None
    ) -> OperationPreviewCard:
        """
        生成用户确认卡片内容

        Args:
            operations: 操作预览列表
            analysis_result: 可选的分析结果

        Returns:
            OperationPreviewCard: 预览卡片
        """
        if analysis_result is None:
            analysis_result = self._create_default_analysis_result(operations)

        card = OperationPreviewCard(
            total_operations=analysis_result.total_operations,
            critical_count=analysis_result.critical_count,
            high_count=analysis_result.high_count,
            medium_count=analysis_result.medium_count,
            low_count=analysis_result.low_count,
            overall_risk_level=analysis_result.overall_risk_level,
            overall_risk_badge=RiskBadge.from_level(analysis_result.overall_risk_level),
            can_auto_execute=analysis_result.can_auto_execute,
            warnings=analysis_result.warnings,
        )

        # 分组操作
        for op in operations:
            op_card = self._create_operation_card(op)
            if op.risk_level == RiskLevel.CRITICAL:
                card.critical_operations.append(op_card)
            elif op.risk_level == RiskLevel.HIGH:
                card.high_operations.append(op_card)
            elif op.risk_level == RiskLevel.MEDIUM:
                card.medium_operations.append(op_card)
            else:
                card.low_operations.append(op_card)

        # 生成 UI 信息
        self._generate_ui_info(card)

        # 统计确认状态
        card.confirmed_count = sum(
            1 for op in operations if not op.requires_confirmation or op.requires_confirmation
        )
        card.unconfirmed_count = sum(1 for op in operations if op.requires_confirmation)

        logger.info(
            f"生成预览卡片: {card.total_operations} 个操作, "
            f"{card.confirmed_count} 已确认, {card.unconfirmed_count} 待确认"
        )

        return card

    def _create_default_analysis_result(
        self,
        operations: List[OperationPreview]
    ) -> AnalysisResult:
        """从操作列表创建默认分析结果"""
        result = AnalysisResult(total_operations=len(operations))

        for op in operations:
            if op.risk_level == RiskLevel.CRITICAL:
                result.critical_count += 1
            elif op.risk_level == RiskLevel.HIGH:
                result.high_count += 1
            elif op.risk_level == RiskLevel.MEDIUM:
                result.medium_count += 1
            else:
                result.low_count += 1

        if result.critical_count > 0:
            result.overall_risk_level = RiskLevel.CRITICAL
            result.can_auto_execute = False
        elif result.high_count > 0:
            result.overall_risk_level = RiskLevel.HIGH
            result.can_auto_execute = False
        elif result.medium_count > 0:
            result.overall_risk_level = RiskLevel.MEDIUM

        result.operations = operations
        return result

    def _create_operation_card(self, operation: OperationPreview) -> OperationCard:
        """创建操作卡片"""
        self._operation_id_counter += 1
        op_id = f"op_{self._operation_id_counter}"

        return OperationCard(
            id=op_id,
            operation_type=operation.operation_type,
            risk_badge=RiskBadge.from_level(operation.risk_level),
            code_snippet=self._highlight_code(operation.code_snippet),
            line_number=operation.line_number,
            description=operation.description,
            safe_alternative=operation.safe_alternative,
            requires_confirmation=operation.requires_confirmation,
        )

    def _highlight_code(self, code: str) -> str:
        """
        高亮代码中的关键词
        返回带有 HTML 高亮的代码
        """
        # 需要高亮的关键词
        keywords = [
            "os.system", "subprocess", "eval", "exec", "__import__",
            "open", "shutil", "requests", "urllib", "fetch",
            "rm -rf", "delete", "drop"
        ]

        highlighted = code
        for keyword in keywords:
            if keyword in highlighted.lower():
                # 简单的高亮处理
                highlighted = highlighted.replace(
                    keyword,
                    f'<span class="code-highlight">{keyword}</span>'
                )

        return highlighted

    def _generate_ui_info(self, card: OperationPreviewCard) -> None:
        """生成 UI 显示信息"""
        # 标题
        if card.critical_count > 0:
            card.title = "⚠️ 检测到致命风险操作"
            card.subtitle = "代码包含可能导致系统损坏的操作，请仔细审查"
            card.confirm_button_text = "仍要执行（危险）"
            card.requires_review = True
        elif card.high_count > 0:
            card.title = "⚠️ 检测到高危操作"
            card.subtitle = "代码包含可能修改系统状态的操作"
            card.confirm_button_text = "确认执行"
            card.requires_review = True
        elif card.medium_count > 0:
            card.title = "⚡ 检测到网络请求"
            card.subtitle = "代码包含网络通信操作"
            card.confirm_button_text = "允许执行"
            card.requires_review = True
        elif card.total_operations > 0:
            card.title = "📋 操作预览"
            card.subtitle = "代码执行前的操作总览"
            card.confirm_button_text = "执行代码"
            card.requires_review = False
        else:
            card.title = "✅ 安全代码"
            card.subtitle = "未检测到危险操作"
            card.confirm_button_text = "执行代码"
            card.requires_review = False

        # 执行摘要
        if card.total_operations == 0:
            card.execution_summary = "代码不包含任何可执行操作"
        else:
            parts = []
            if card.critical_count > 0:
                parts.append(f"{card.critical_count} 个致命操作")
            if card.high_count > 0:
                parts.append(f"{card.high_count} 个高危操作")
            if card.medium_count > 0:
                parts.append(f"{card.medium_count} 个中等风险操作")
            if card.low_count > 0:
                parts.append(f"{card.low_count} 个低风险操作")
            card.execution_summary = f"将执行 {card.total_operations} 个操作: " + ", ".join(parts)

    def generate_json_output(self, card: OperationPreviewCard) -> dict:
        """
        生成 JSON 输出格式

        Args:
            card: 预览卡片

        Returns:
            dict: JSON 格式的数据
        """
        return {
            "title": card.title,
            "subtitle": card.subtitle,
            "summary": {
                "total_operations": card.total_operations,
                "risk_breakdown": {
                    "critical": card.critical_count,
                    "high": card.high_count,
                    "medium": card.medium_count,
                    "low": card.low_count,
                },
                "overall_risk_level": card.overall_risk_level.name,
                "can_auto_execute": card.can_auto_execute,
            },
            "execution_summary": card.execution_summary,
            "operations": {
                "critical": [self._card_to_dict(op) for op in card.critical_operations],
                "high": [self._card_to_dict(op) for op in card.high_operations],
                "medium": [self._card_to_dict(op) for op in card.medium_operations],
                "low": [self._card_to_dict(op) for op in card.low_operations],
            },
            "warnings": card.warnings,
            "ui": {
                "confirm_button_text": card.confirm_button_text,
                "cancel_button_text": card.cancel_button_text,
                "requires_review": card.requires_review,
            }
        }

    def _card_to_dict(self, card: OperationCard) -> dict:
        """将操作卡片转换为字典"""
        return {
            "id": card.id,
            "type": card.operation_type,
            "risk_level": card.risk_badge.level.name,
            "risk_label": card.risk_badge.label,
            "code_snippet": card.code_snippet,
            "line_number": card.line_number,
            "description": card.description,
            "safe_alternative": card.safe_alternative,
            "requires_confirmation": card.requires_confirmation,
        }


# 全局单例
preview_generator = PreviewGenerator()
