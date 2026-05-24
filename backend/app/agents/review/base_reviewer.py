"""
代码审查 Agent 基类

定义所有审查 Agent 的公共接口和通用功能，
包括代码解析、问题定位、结果格式化等。
"""

import re
import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field

from app.agents.review.severity import (
    SeverityLevel,
    ReviewIssue,
    ReviewResult,
)

logger = logging.getLogger("agenthub.agents.review.base")


@dataclass
class CodeLocation:
    """
    代码位置信息

    用于精确标识代码问题所在位置。
    """
    line_start: int
    line_end: int
    column_start: int = 0
    column_end: int = 0
    file_path: str = ""


class BaseReviewer(ABC):
    """
    所有审查 Agent 的抽象基类

    提供通用的代码解析、问题检测和结果格式化功能。
    子类需要实现 _scan 方法定义具体的审查逻辑。
    """

    # 审查器名称，子类必须定义
    name: str = "BaseReviewer"

    # 审查重点领域列表
    focus_areas: List[str] = []

    # 严重程度定义
    severity_levels: Dict[str, int] = {}

    def __init__(self):
        """初始化审查器"""
        self._issues: List[ReviewIssue] = []

    @abstractmethod
    def _scan(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """
        核心扫描方法，子类必须实现

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 附加上下文信息

        Returns:
            发现的问题列表
        """
        pass

    def review(
        self,
        code: str,
        language: str,
        context: Optional[Dict[str, Any]] = None
    ) -> ReviewResult:
        """
        执行代码审查的入口方法

        解析代码行号，调用子类扫描方法，返回审查结果。

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 附加上下文信息

        Returns:
            审查结果
        """
        if context is None:
            context = {}

        start_time = time.time()
        try:
            issues = self._scan(code, language, context)
            for issue in issues:
                if not issue.line_start:
                    issue.line_start = self._guess_line_from_code(code, issue.code_snippet)
                if not issue.line_end:
                    issue.line_end = issue.line_start
                if not issue.file_path and context.get("file_path"):
                    issue.file_path = context["file_path"]

            execution_time = (time.time() - start_time) * 1000
            code_lines = len(code.splitlines())

            return ReviewResult(
                reviewer_name=self.name,
                issues=issues,
                execution_time_ms=execution_time,
                code_lines=code_lines,
            )

        except Exception as e:
            logger.error("审查器 %s 执行失败: %s", self.name, str(e))
            return ReviewResult(
                reviewer_name=self.name,
                issues=[],
                execution_time_ms=(time.time() - start_time) * 1000,
                error_message=str(e),
            )

    def _guess_line_from_code(self, code: str, snippet: str) -> int:
        """
        根据代码片段猜测行号

        Args:
            code: 完整代码
            snippet: 代码片段

        Returns:
            猜测的行号（1-based）
        """
        if not snippet or not code:
            return 1

        lines = code.splitlines()
        snippet_lines = snippet.splitlines()

        if len(snippet_lines) > 1:
            first_line = snippet_lines[0].strip()
        else:
            first_line = snippet.strip()

        if not first_line:
            return 1

        for i, line in enumerate(lines):
            if first_line in line:
                return i + 1

        return 1

    def _extract_code_around(
        self,
        code: str,
        line: int,
        context_lines: int = 2
    ) -> str:
        """
        提取指定行周围的代码片段

        Args:
            code: 完整代码
            line: 目标行号（1-based）
            context_lines: 上下文行数

        Returns:
            代码片段
        """
        lines = code.splitlines()
        start = max(0, line - 1 - context_lines)
        end = min(len(lines), line + context_lines)
        return "\n".join(lines[start:end])

    def _find_pattern_in_code(
        self,
        code: str,
        pattern: str,
        flags: int = 0
    ) -> List[Tuple[str, int]]:
        """
        在代码中查找匹配的模式

        Args:
            code: 完整代码
            pattern: 正则表达式模式
            flags: 正则标志

        Returns:
            匹配结果列表 [(匹配文本, 行号), ...]
        """
        results = []
        lines = code.splitlines()

        try:
            regex = re.compile(pattern, flags)
        except re.error:
            logger.warning("无效的正则表达式: %s", pattern)
            return results

        for i, line in enumerate(lines, 1):
            matches = regex.finditer(line)
            for match in matches:
                results.append((match.group(), i))

        return results

    def _check_code_metrics(
        self,
        code: str,
        language: str
    ) -> Dict[str, Any]:
        """
        计算代码度量指标

        Args:
            code: 代码内容
            language: 编程语言

        Returns:
            度量指标字典
        """
        lines = code.splitlines()
        non_empty_lines = [l for l in lines if l.strip()]

        return {
            "total_lines": len(lines),
            "code_lines": len(non_empty_lines),
            "comment_lines": len([l for l in lines if l.strip().startswith(('#', '//', '/*', '*'))]),
            "blank_lines": len(lines) - len(non_empty_lines),
            "avg_line_length": sum(len(l) for l in non_empty_lines) / max(1, len(non_empty_lines)),
            "max_line_length": max(len(l) for l in lines) if lines else 0,
        }

    def format_finding(self, issue: ReviewIssue) -> str:
        """
        格式化单个问题的输出

        Args:
            issue: 审查问题

        Returns:
            格式化后的文本
        """
        location = f"{issue.file_path}:{issue.line_start}"
        if issue.line_end > issue.line_start:
            location += f"-{issue.line_end}"

        severity_label = {
            SeverityLevel.CRITICAL: "🔴 致命",
            SeverityLevel.HIGH: "🟠 高危",
            SeverityLevel.MEDIUM: "🟡 中等",
            SeverityLevel.LOW: "🔵 低",
            SeverityLevel.INFO: "⚪ 建议",
        }.get(issue.severity, "⚪ 未知")

        lines = [
            f"{severity_label} [{issue.category}] {issue.title}",
            f"位置: {location}",
            f"",
            f"问题描述:",
            f"{issue.description}",
        ]

        if issue.code_snippet:
            lines.extend([
                f"",
                f"问题代码:",
                f"```",
                f"{issue.code_snippet}",
                f"```",
            ])

        if issue.suggestion:
            lines.extend([
                f"",
                f"修复建议:",
                f"{issue.suggestion}",
            ])

        return "\n".join(lines)

    def get_language_extensions(self, language: str) -> List[str]:
        """
        获取语言对应的文件扩展名

        Args:
            language: 语言名称

        Returns:
            扩展名列表
        """
        extensions = {
            "python": [".py"],
            "javascript": [".js", ".jsx", ".mjs"],
            "typescript": [".ts", ".tsx"],
            "java": [".java"],
            "csharp": [".cs"],
            "cpp": [".cpp", ".cc", ".cxx", ".h", ".hpp"],
            "c": [".c", ".h"],
            "go": [".go"],
            "rust": [".rs"],
            "ruby": [".rb"],
            "php": [".php"],
            "swift": [".swift"],
            "kotlin": [".kt", ".kts"],
            "sql": [".sql"],
            "html": [".html", ".htm"],
            "css": [".css", ".scss", ".sass", ".less"],
            "json": [".json"],
            "yaml": [".yaml", ".yml"],
            "markdown": [".md"],
        }

        return extensions.get(language.lower(), [".txt"])

    def is_relevant_file(self, file_path: str, language: str) -> bool:
        """
        检查文件是否与当前审查器相关

        Args:
            file_path: 文件路径
            language: 期望的语言

        Returns:
            是否相关
        """
        import os
        _, ext = os.path.splitext(file_path)
        relevant_extensions = self.get_language_extensions(language)
        return ext.lower() in [e.lower() for e in relevant_extensions]
