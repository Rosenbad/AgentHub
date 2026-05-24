"""
代码审查流水线

负责调度和协调多个审查 Agent 执行完整的代码审查，
支持并行执行、自定义审查模式、结果聚合等功能。
"""

import asyncio
import time
import logging
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field

from app.agents.review.base_reviewer import BaseReviewer
from app.agents.review.security_reviewer import SecurityReviewer
from app.agents.review.performance_reviewer import PerformanceReviewer
from app.agents.review.style_reviewer import StyleReviewer
from app.agents.review.test_coverage_reviewer import TestCoverageReviewer
from app.agents.review.severity import (
    SeverityLevel,
    ReviewIssue,
    ReviewResult,
    FullReviewResult,
    FixResult,
)

logger = logging.getLogger("agenthub.agents.review.pipeline")


@dataclass
class ReviewProgress:
    """
    审查进度信息

    用于跟踪审查流水线的执行进度，
    支持实时更新和前端轮询。
    """
    status: str = "pending"  # pending, running, completed, failed
    current_reviewer: str = ""
    reviewers_completed: List[str] = field(default_factory=list)
    reviewers_total: int = 0
    progress_percent: float = 0.0
    message: str = ""
    started_at: float = field(default_factory=time.time)

    def update(self, reviewer_name: str, completed: bool = False):
        """更新进度"""
        self.current_reviewer = reviewer_name
        if completed and reviewer_name not in self.reviewers_completed:
            self.reviewers_completed.append(reviewer_name)
        self.progress_percent = len(self.reviewers_completed) / max(1, self.reviewers_total) * 100

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "status": self.status,
            "current_reviewer": self.current_reviewer,
            "reviewers_completed": self.reviewers_completed,
            "reviewers_total": self.reviewers_total,
            "progress_percent": self.progress_percent,
            "message": self.message,
            "elapsed_seconds": time.time() - self.started_at,
        }


class ReviewPipeline:
    """
    代码审查流水线

    自动调度多个审查 Agent 并行或串行执行代码审查，
    聚合所有审查结果，生成综合报告。

    使用示例:
        pipeline = ReviewPipeline()
        result = await pipeline.run_full_review(
            code="def hello(): print('world')",
            language="python",
            context={}
        )
    """

    # 支持的审查模式
    MODES = {
        "security": SecurityReviewer,
        "performance": PerformanceReviewer,
        "style": StyleReviewer,
        "coverage": TestCoverageReviewer,
    }

    # 模式别名
    MODE_ALIASES = {
        "critical": ["security", "performance"],  # 快速模式：安全 + 性能
        "full": ["security", "performance", "style", "coverage"],  # 完整模式
        "quick": ["security"],  # 仅安全审查
        "all": ["security", "performance", "style", "coverage"],  # 所有模式
    }

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化审查流水线

        Args:
            config: 可选的全局配置，会传递给各个审查器
        """
        self.config = config or {}
        self.reviewers: Dict[str, BaseReviewer] = {}
        self._init_reviewers()

    def _init_reviewers(self):
        """初始化所有审查器实例"""
        for mode, reviewer_class in self.MODES.items():
            if mode == "style":
                self.reviewers[mode] = reviewer_class(self.config.get("style_config", {}))
            else:
                self.reviewers[mode] = reviewer_class()

    def get_available_modes(self) -> List[str]:
        """获取所有可用的审查模式"""
        return list(self.MODES.keys())

    def _resolve_modes(self, modes: Optional[List[str]]) -> List[str]:
        """
        解析模式列表，处理别名

        Args:
            modes: 模式列表，可能包含别名

        Returns:
            解析后的具体模式列表
        """
        if not modes:
            return list(self.MODES.keys())

        resolved = []
        for mode in modes:
            if mode in self.MODE_ALIASES:
                resolved.extend(self.MODE_ALIASES[mode])
            elif mode in self.MODES:
                resolved.append(mode)

        # 去重并保持顺序
        seen = set()
        unique = []
        for m in resolved:
            if m not in seen:
                seen.add(m)
                unique.append(m)

        return unique

    async def run_full_review(
        self,
        code: str,
        language: str,
        context: Optional[Dict[str, Any]] = None,
        modes: Optional[List[str]] = None,
        parallel: bool = True,
    ) -> FullReviewResult:
        """
        运行完整代码审查

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 附加上下文信息（包含 file_path 等）
            modes: 审查模式列表，默认全部
            parallel: 是否并行执行审查器

        Returns:
            完整审查结果
        """
        start_time = time.time()
        context = context or {}

        # 解析模式
        resolved_modes = self._resolve_modes(modes)
        logger.info("开始审查，模式: %s, 语言: %s", resolved_modes, language)

        results: List[ReviewResult] = []
        errors: List[str] = []

        if parallel and len(resolved_modes) > 1:
            # 并行执行所有审查器
            tasks = []
            for mode in resolved_modes:
                reviewer = self.reviewers.get(mode)
                if reviewer:
                    tasks.append(self._run_reviewer(reviewer, code, language, context, mode))
                else:
                    errors.append(f"未找到审查器: {mode}")

            task_results = await asyncio.gather(*tasks, return_exceptions=True)

            for mode, result in zip(resolved_modes, task_results):
                if isinstance(result, Exception):
                    logger.error("审查器 %s 执行失败: %s", mode, str(result))
                    errors.append(f"{mode}: {str(result)}")
                else:
                    results.append(result)

        else:
            # 串行执行
            for mode in resolved_modes:
                reviewer = self.reviewers.get(mode)
                if reviewer:
                    try:
                        result = await asyncio.to_thread(
                            reviewer.review, code, language, context
                        )
                        results.append(result)
                    except Exception as e:
                        logger.error("审查器 %s 执行失败: %s", mode, str(e))
                        errors.append(f"{mode}: {str(e)}")
                else:
                    errors.append(f"未找到审查器: {mode}")

        total_time = (time.time() - start_time) * 1000

        full_result = FullReviewResult(
            results=results,
            total_execution_time_ms=total_time,
            language=language,
            file_path=context.get("file_path", ""),
        )

        logger.info(
            "审查完成，发现 %d 个问题，耗时 %.2fms",
            sum(r.issue_count for r in results),
            total_time
        )

        return full_result

    async def run_critical_only(
        self,
        code: str,
        language: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> FullReviewResult:
        """
        仅运行安全 + 性能审查（快速模式）

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 附加上下文信息

        Returns:
            审查结果
        """
        return await self.run_full_review(
            code=code,
            language=language,
            context=context,
            modes=["security", "performance"],
            parallel=True,
        )

    async def _run_reviewer(
        self,
        reviewer: BaseReviewer,
        code: str,
        language: str,
        context: Dict[str, Any],
        mode: str,
    ) -> ReviewResult:
        """在独立线程中运行审查器"""
        logger.info("启动审查器: %s", mode)
        return await asyncio.to_thread(reviewer.review, code, language, context)

    def generate_summary(self, result: FullReviewResult) -> str:
        """
        生成审查摘要

        Args:
            result: 审查结果

        Returns:
            格式化的摘要文本
        """
        lines = []
        lines.append("=" * 60)
        lines.append("📋 代码审查报告")
        lines.append("=" * 60)
        lines.append("")

        # 基本信息
        lines.append(f"📁 文件: {result.file_path or '未指定'}")
        lines.append(f"🔤 语言: {result.language}")
        lines.append(f"⏱️  耗时: {result.total_execution_time_ms:.2f}ms")
        lines.append("")

        # 问题统计
        all_issues = result.get_all_issues()
        if not all_issues:
            lines.append("✅ 审查通过，未发现问题")
        else:
            lines.append(f"🚨 共发现 {len(all_issues)} 个问题")
            lines.append("")

            # 按严重级别统计
            severity_stats = {
                SeverityLevel.CRITICAL: ("🔴 致命", sum(1 for i in all_issues if i.severity == SeverityLevel.CRITICAL)),
                SeverityLevel.HIGH: ("🟠 高危", sum(1 for i in all_issues if i.severity == SeverityLevel.HIGH)),
                SeverityLevel.MEDIUM: ("🟡 中等", sum(1 for i in all_issues if i.severity == SeverityLevel.MEDIUM)),
                SeverityLevel.LOW: ("🔵 低", sum(1 for i in all_issues if i.severity == SeverityLevel.LOW)),
                SeverityLevel.INFO: ("⚪ 建议", sum(1 for i in all_issues if i.severity == SeverityLevel.INFO)),
            }

            for severity, (label, count) in severity_stats.items():
                if count > 0:
                    lines.append(f"   {label}: {count}")

            lines.append("")

            # 按类别统计
            category_stats = {}
            for issue in all_issues:
                category_stats[issue.category] = category_stats.get(issue.category, 0) + 1

            lines.append("📊 按类别分布:")
            for category, count in sorted(category_stats.items()):
                lines.append(f"   • {category}: {count}")

        lines.append("")
        lines.append("=" * 60)

        return "\n".join(lines)

    def generate_fix_prompt(
        self,
        result: FullReviewResult,
        max_severity: SeverityLevel = SeverityLevel.MEDIUM,
        include_auto_fixable_only: bool = True,
    ) -> str:
        """
        生成用于自动修复的 LLM prompt

        Args:
            result: 审查结果
            max_severity: 仅包含严重级别 <= 该值的问题
            include_auto_fixable_only: 仅包含可自动修复的问题

        Returns:
            格式化的问题列表和修复提示
        """
        issues = result.get_all_issues()

        # 过滤问题
        filtered_issues = []
        for issue in issues:
            if issue.severity > max_severity:
                continue
            if include_auto_fixable_only and not issue.auto_fixable:
                continue
            filtered_issues.append(issue)

        if not filtered_issues:
            return "没有需要修复的问题。"

        lines = []
        lines.append("请修复以下代码问题：\n")

        for i, issue in enumerate(filtered_issues, 1):
            severity_label = {
                SeverityLevel.CRITICAL: "致命",
                SeverityLevel.HIGH: "高危",
                SeverityLevel.MEDIUM: "中等",
                SeverityLevel.LOW: "低",
                SeverityLevel.INFO: "建议",
            }.get(issue.severity, "未知")

            lines.append(f"{i}. [{severity_label}] {issue.title}")
            lines.append(f"   位置: {issue.file_path}:{issue.line_start}-{issue.line_end}")
            lines.append(f"   描述: {issue.description}")

            if issue.code_snippet:
                lines.append(f"   问题代码:")
                lines.append("   ```")
                for line in issue.code_snippet.split('\n'):
                    lines.append(f"   {line}")
                lines.append("   ```")

            if issue.suggestion:
                lines.append(f"   修复建议: {issue.suggestion}")

            lines.append("")

        lines.append("\n请直接输出修复后的完整代码，保持原有的代码结构和风格。")
        lines.append("只修改有问题的部分，不要改动其他代码。")

        return "\n".join(lines)

    def get_review_progress(
        self,
        modes: List[str],
    ) -> ReviewProgress:
        """
        创建审查进度对象

        Args:
            modes: 要执行的审查模式列表

        Returns:
            进度对象
        """
        return ReviewProgress(
            reviewers_total=len(modes),
            message=f"将执行 {len(modes)} 个审查器",
        )

    async def review_with_progress(
        self,
        code: str,
        language: str,
        context: Optional[Dict[str, Any]] = None,
        modes: Optional[List[str]] = None,
        progress_callback: Optional[callable] = None,
    ) -> FullReviewResult:
        """
        带进度回调的审查

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 附加上下文信息
            modes: 审查模式列表
            progress_callback: 进度回调函数，会定期调用

        Returns:
            审查结果
        """
        resolved_modes = self._resolve_modes(modes)
        progress = self.get_review_progress(resolved_modes)

        async def update_progress(reviewer_name: str, completed: bool = False):
            progress.update(reviewer_name, completed)
            progress.status = "running"
            if completed:
                progress.message = f"已完成 {reviewer_name}"
            else:
                progress.message = f"正在运行 {reviewer_name}"

            if progress_callback:
                await progress_callback(progress)

        # 并行执行并更新进度
        tasks = []
        for mode in resolved_modes:
            reviewer = self.reviewers.get(mode)
            if reviewer:
                async def run_with_progress(r, m):
                    await update_progress(m, False)
                    result = await asyncio.to_thread(r.review, code, language, context or {})
                    await update_progress(m, True)
                    return result

                tasks.append(run_with_progress(reviewer, mode))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            progress.status = "completed"
            progress.progress_percent = 100.0
            progress.message = "审查完成"

            if progress_callback:
                await progress_callback(progress)

            # 过滤异常结果
            valid_results = [r for r in results if isinstance(r, ReviewResult)]
            return FullReviewResult(
                results=valid_results,
                total_execution_time_ms=sum(r.execution_time_ms for r in valid_results),
                language=language,
                file_path=context.get("file_path", "") if context else "",
            )

        progress.status = "failed"
        progress.message = "没有可执行的审查器"
        return FullReviewResult(language=language)


class AutoFixer:
    """
    自动修复器

    使用 LLM 根据审查结果自动修复代码问题。
    """

    def __init__(self, llm_adapter=None):
        """
        初始化自动修复器

        Args:
            llm_adapter: LLM 适配器实例，如果为 None 则使用模拟模式
        """
        self.llm_adapter = llm_adapter

    async def fix_issues(
        self,
        original_code: str,
        issues: List[ReviewIssue],
        language: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> FixResult:
        """
        修复指定的问题

        Args:
            original_code: 原始代码
            issues: 要修复的问题列表
            language: 编程语言
            context: 附加上下文

        Returns:
            修复结果
        """
        if not issues:
            return FixResult(
                original_code=original_code,
                fixed_code=original_code,
            )

        context = context or {}

        # 构建修复 prompt
        fix_prompt = self._build_fix_prompt(original_code, issues, language)

        if self.llm_adapter:
            # 使用真实 LLM 修复
            try:
                messages = [
                    {"role": "system", "content": self._get_fix_system_prompt(language)},
                    {"role": "user", "content": fix_prompt},
                ]

                fixed_code = await self.llm_adapter.chat(messages)
                model_name = self.llm_adapter.model if hasattr(self.llm_adapter, 'model') else "unknown"

                return FixResult(
                    original_code=original_code,
                    fixed_code=fixed_code,
                    fixed_issues=[issue.id for issue in issues],
                    model_used=model_name,
                )

            except Exception as e:
                logger.error("LLM 修复失败: %s", str(e))
                return FixResult(
                    original_code=original_code,
                    fixed_code=original_code,
                    failed_issues=[issue.id for issue in issues],
                    error_message=str(e),
                )
        else:
            # 模拟模式：直接返回原代码
            logger.info("自动修复器运行在模拟模式")
            return FixResult(
                original_code=original_code,
                fixed_code=self._simulate_fix(original_code, issues),
                fixed_issues=[issue.id for issue in issues],
                model_used="simulation",
            )

    def _build_fix_prompt(
        self,
        original_code: str,
        issues: List[ReviewIssue],
        language: str,
    ) -> str:
        """构建修复提示"""
        lines = [
            f"请修复以下 {language} 代码中的问题：",
            "",
            "原始代码：",
            "```" + language,
            original_code,
            "```",
            "",
            "需要修复的问题：",
        ]

        for i, issue in enumerate(issues, 1):
            lines.append(f"\n{i}. {issue.title}")
            lines.append(f"   行号: {issue.line_start}-{issue.line_end}")
            lines.append(f"   描述: {issue.description}")
            if issue.suggestion:
                lines.append(f"   建议: {issue.suggestion}")

        lines.extend([
            "",
            "请直接输出修复后的完整代码，只修改有问题的部分。",
            "不要添加任何解释说明。",
        ])

        return "\n".join(lines)

    def _get_fix_system_prompt(self, language: str) -> str:
        """获取修复系统提示"""
        return f"""你是一个资深的 {language} 开发者，专注于代码质量和安全性。
你的任务是修复代码中发现的问题。
- 只修改有问题的部分，保持其他代码不变
- 保持原有的代码风格和结构
- 如果无法修复某个问题，请跳过它
- 直接输出修复后的代码，不要添加任何解释"""

    def _simulate_fix(self, original_code: str, issues: List[ReviewIssue]) -> str:
        """
        模拟修复

        在没有 LLM 的情况下，简单地移除或标记问题代码。
        实际生产中应该使用真实的 LLM。
        """
        lines = original_code.splitlines()

        # 按行号降序排序，这样移除行时不会影响其他行号
        sorted_issues = sorted(issues, key=lambda x: x.line_start, reverse=True)

        for issue in sorted_issues:
            # 这里只是演示，实际应该根据 issue 类型进行真正的修复
            # 简单地在问题行后添加注释标记
            if issue.line_start > 0 and issue.line_start <= len(lines):
                line_idx = issue.line_start - 1
                # 在行尾添加 TODO 注释
                lines[line_idx] = lines[line_idx] + f"  # TODO: {issue.title}"

        return "\n".join(lines)
