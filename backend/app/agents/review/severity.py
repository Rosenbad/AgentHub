"""
代码审查问题严重级别定义

该模块定义了代码审查中发现的问题的严重级别体系，
采用 OWASP、CWE 等国际标准进行分级。
"""

from enum import IntEnum
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
import uuid


class SeverityLevel(IntEnum):
    """
    问题严重级别枚举

    采用整数枚举确保可以自然排序：
    - CRITICAL (1): 致命问题，必须立即修复
    - HIGH (2): 高危问题，紧急修复
    - MEDIUM (3): 中等问题，常规修复
    - LOW (4): 低问题，建议改进
    - INFO (5): 信息性建议，最佳实践
    """
    CRITICAL = 1   # 致命：安全漏洞、数据丢失风险、系统崩溃
    HIGH = 2       # 高危：严重性能问题、关键错误处理缺失
    MEDIUM = 3     # 中等：代码风格、可维护性问题、一般错误
    LOW = 4        # 低：代码规范、微优化建议
    INFO = 5       # 信息：最佳实践建议、代码改进提示


# 严重级别颜色映射（用于前端展示）
SEVERITY_COLORS: Dict[SeverityLevel, str] = {
    SeverityLevel.CRITICAL: "#d03050",  # 红色
    SeverityLevel.HIGH: "#e66a20",       # 橙色
    SeverityLevel.MEDIUM: "#e8c547",     # 黄色
    SeverityLevel.LOW: "#50a8e0",        # 蓝色
    SeverityLevel.INFO: "#909399",       # 灰色
}

# 严重级别中文描述
SEVERITY_LABELS: Dict[SeverityLevel, str] = {
    SeverityLevel.CRITICAL: "致命",
    SeverityLevel.HIGH: "高危",
    SeverityLevel.MEDIUM: "中等",
    SeverityLevel.LOW: "低",
    SeverityLevel.INFO: "建议",
}


@dataclass
class ReviewIssue:
    """
    代码审查问题的数据结构

    包含问题的完整信息，包括位置、描述、修复建议等。
    支持自动修复和 LLM 辅助修复。
    """
    severity: SeverityLevel
    category: str  # "security", "performance", "style", "coverage"
    title: str
    description: str
    _id: str = field(default="", init=False)  # 内部 ID 存储
    file_path: str = ""
    line_start: int = 0
    line_end: int = 0
    code_snippet: str = ""
    suggestion: str = ""
    auto_fixable: bool = False
    llm_fix_prompt: str = ""  # 用于 LLM 自动修复的提示词
    rule_id: str = ""  # 触发该问题的规则 ID
    cwe_id: str = ""  # 关联的 CWE 编号（安全漏洞）
    owasp_category: str = ""  # OWASP 分类

    def __post_init__(self):
        """生成唯一 ID"""
        if not self._id:
            self._id = str(uuid.uuid4())[:8]

    @property
    def id(self) -> str:
        """获取问题 ID"""
        return self._id

    @id.setter
    def id(self, value: str):
        """设置问题 ID"""
        self._id = value

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于序列化和 API 返回"""
        return {
            "id": self._id,
            "severity": int(self.severity),
            "severity_label": SEVERITY_LABELS.get(self.severity, "未知"),
            "severity_color": SEVERITY_COLORS.get(self.severity, "#909399"),
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "code_snippet": self.code_snippet,
            "suggestion": self.suggestion,
            "auto_fixable": self.auto_fixable,
            "llm_fix_prompt": self.llm_fix_prompt,
            "rule_id": self.rule_id,
            "cwe_id": self.cwe_id,
            "owasp_category": self.owasp_category,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReviewIssue":
        """从字典创建实例"""
        issue = cls(
            severity=SeverityLevel(data.get("severity", 5)),
            category=data.get("category", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            file_path=data.get("file_path", ""),
            line_start=data.get("line_start", 0),
            line_end=data.get("line_end", 0),
            code_snippet=data.get("code_snippet", ""),
            suggestion=data.get("suggestion", ""),
            auto_fixable=data.get("auto_fixable", False),
            llm_fix_prompt=data.get("llm_fix_prompt", ""),
            rule_id=data.get("rule_id", ""),
            cwe_id=data.get("cwe_id", ""),
            owasp_category=data.get("owasp_category", ""),
        )
        issue._id = data.get("id", str(uuid.uuid4())[:8])
        return issue


@dataclass
class ReviewResult:
    """
    单个审查 Agent 的审查结果

    包含该 Agent 发现的所有问题，以及审查统计信息。
    """
    reviewer_name: str
    issues: List[ReviewIssue] = field(default_factory=list)
    execution_time_ms: float = 0.0
    code_lines: int = 0
    error_message: str = ""

    @property
    def issue_count(self) -> int:
        """问题总数"""
        return len(self.issues)

    @property
    def critical_count(self) -> int:
        """致命问题数"""
        return sum(1 for i in self.issues if i.severity == SeverityLevel.CRITICAL)

    @property
    def high_count(self) -> int:
        """高危问题数"""
        return sum(1 for i in self.issues if i.severity == SeverityLevel.HIGH)

    @property
    def medium_count(self) -> int:
        """中等问题数"""
        return sum(1 for i in self.issues if i.severity == SeverityLevel.MEDIUM)

    @property
    def low_count(self) -> int:
        """低问题数"""
        return sum(1 for i in self.issues if i.severity == SeverityLevel.LOW)

    @property
    def info_count(self) -> int:
        """建议数"""
        return sum(1 for i in self.issues if i.severity == SeverityLevel.INFO)

    @property
    def auto_fixable_count(self) -> int:
        """可自动修复的问题数"""
        return sum(1 for i in self.issues if i.auto_fixable)

    def get_issues_by_severity(self, severity: SeverityLevel) -> List[ReviewIssue]:
        """按严重级别筛选问题"""
        return [i for i in self.issues if i.severity == severity]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "reviewer_name": self.reviewer_name,
            "issues": [i.to_dict() for i in self.issues],
            "execution_time_ms": self.execution_time_ms,
            "code_lines": self.code_lines,
            "error_message": self.error_message,
            "stats": {
                "total": self.issue_count,
                "critical": self.critical_count,
                "high": self.high_count,
                "medium": self.medium_count,
                "low": self.low_count,
                "info": self.info_count,
                "auto_fixable": self.auto_fixable_count,
            }
        }


@dataclass
class FullReviewResult:
    """
    完整审查结果

    包含所有审查 Agent 的结果，以及综合评分和摘要。
    """
    results: List[ReviewResult] = field(default_factory=list)
    total_execution_time_ms: float = 0.0
    language: str = ""
    file_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "results": [r.to_dict() for r in self.results],
            "total_execution_time_ms": self.total_execution_time_ms,
            "language": self.language,
            "file_path": self.file_path,
            "summary": self.generate_summary(),
            "scores": self.calculate_scores(),
        }

    def generate_summary(self) -> str:
        """生成审查摘要文本"""
        total_issues = sum(r.issue_count for r in self.results)
        critical = sum(r.critical_count for r in self.results)
        high = sum(r.high_count for r in self.results)
        auto_fixable = sum(r.auto_fixable_count for r in self.results)

        summary_parts = []
        if total_issues == 0:
            summary_parts.append("代码审查通过，未发现问题")
        else:
            summary_parts.append(f"共发现 {total_issues} 个问题")
            if critical > 0:
                summary_parts.append(f"其中 {critical} 个致命问题")
            if high > 0:
                summary_parts.append(f"{high} 个高危问题")
            if auto_fixable > 0:
                summary_parts.append(f"{auto_fixable} 个可自动修复")

        return "，".join(summary_parts)

    def calculate_scores(self) -> Dict[str, float]:
        """
        计算各维度评分（0-100）

        评分逻辑：
        - 每个严重级别对应扣分权重
        - CRITICAL: -25, HIGH: -15, MEDIUM: -5, LOW: -2, INFO: 0
        - 最终分数 = 100 - 总扣分（最低 0）
        """
        weights = {
            SeverityLevel.CRITICAL: 25,
            SeverityLevel.HIGH: 15,
            SeverityLevel.MEDIUM: 5,
            SeverityLevel.LOW: 2,
            SeverityLevel.INFO: 0,
        }

        category_scores = {}
        for result in self.results:
            if not result.issues:
                category_scores[result.reviewer_name] = 100.0
                continue

            deductions = sum(weights.get(i.severity, 0) for i in result.issues)
            score = max(0, 100 - deductions)
            category_scores[result.reviewer_name] = score

        return category_scores

    def get_all_issues(self) -> List[ReviewIssue]:
        """获取所有问题"""
        all_issues = []
        for result in self.results:
            all_issues.extend(result.issues)
        return sorted(all_issues, key=lambda x: x.severity)

    def get_auto_fixable_issues(self, max_severity: SeverityLevel = SeverityLevel.MEDIUM) -> List[ReviewIssue]:
        """
        获取可自动修复的问题

        Args:
            max_severity: 仅返回严重级别 <= 该值的问题
        """
        return [
            i for i in self.get_all_issues()
            if i.auto_fixable and i.severity <= max_severity
        ]


@dataclass
class FixResult:
    """
    自动修复结果

    包含修复后的代码和修复状态信息。
    """
    original_code: str
    fixed_code: str
    fixed_issues: List[str] = field(default_factory=list)  # 修复的问题 ID 列表
    failed_issues: List[str] = field(default_factory=list)  # 失败的问题 ID 列表
    error_message: str = ""
    model_used: str = ""

    @property
    def success(self) -> bool:
        """是否成功修复"""
        return bool(self.fixed_issues) and not self.error_message

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "original_code": self.original_code,
            "fixed_code": self.fixed_code,
            "fixed_issues": self.fixed_issues,
            "failed_issues": self.failed_issues,
            "error_message": self.error_message,
            "model_used": self.model_used,
        }
