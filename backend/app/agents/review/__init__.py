"""
代码审查模块

提供多角色自动代码审查流水线，包括：
- 安全审查 Agent
- 性能审查 Agent
- 代码风格审查 Agent
- 测试覆盖审查 Agent
"""

from app.agents.review.severity import (
    SeverityLevel,
    SEVERITY_COLORS,
    SEVERITY_LABELS,
    ReviewIssue,
    ReviewResult,
    FullReviewResult,
    FixResult,
)
from app.agents.review.base_reviewer import BaseReviewer
from app.agents.review.security_reviewer import SecurityReviewer
from app.agents.review.performance_reviewer import PerformanceReviewer
from app.agents.review.style_reviewer import StyleReviewer
from app.agents.review.test_coverage_reviewer import TestCoverageReviewer
from app.agents.review.pipeline import ReviewPipeline, AutoFixer, ReviewProgress

__all__ = [
    # 严重级别
    "SeverityLevel",
    "SEVERITY_COLORS",
    "SEVERITY_LABELS",
    # 数据类
    "ReviewIssue",
    "ReviewResult",
    "FullReviewResult",
    "FixResult",
    # 审查器
    "BaseReviewer",
    "SecurityReviewer",
    "PerformanceReviewer",
    "StyleReviewer",
    "TestCoverageReviewer",
    # 流水线
    "ReviewPipeline",
    "AutoFixer",
    "ReviewProgress",
]
