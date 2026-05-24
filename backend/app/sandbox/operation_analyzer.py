"""
操作分析器模块
在执行前分析代码中的危险操作
"""
import re
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import IntEnum

from .config import RiskLevel

logger = logging.getLogger("agenthub.sandbox.analyzer")

# 风险检测模式配置
RISK_PATTERNS: Dict[RiskLevel, List[str]] = {
    RiskLevel.CRITICAL: [
        r"os\.system\s*\(",
        r"subprocess\.call\s*\(",
        r"subprocess\.run\s*\([^)]*shell\s*=\s*True",
        r"subprocess\.Popen\s*\([^)]*shell\s*=\s*True",
        r"eval\s*\(",
        r"exec\s*\(",
        r"__import__\s*\(",
        r"importlib\.import_module",
        r"os\.popen",
        r"os\.spawn",
        r"pty\.spawn",
    ],
    RiskLevel.HIGH: [
        r"open\s*\([^)]*['\"][rwa]['\"]",  # 文件读写操作
        r"with\s+open\s*\(",
        r"shutil\.rmtree",
        r"shutil\.copytree",
        r"shutil\.move",
        r"shutil\.chown",
        r"os\.remove",
        r"os\.unlink",
        r"os\.rmdir",
        r"pathlib\.Path\([^)]+\)\.unlink\(",
        r"pathlib\.Path\([^)]+\)\.rmdir\(",
        r"pathlib\.Path\([^)]+\)\.touch\(",
        r"\.delete\(",
        r"DELETE\s+FROM",
        r"DROP\s+TABLE",
        r"DROP\s+DATABASE",
        r"os\.chmod",
        r"os\.chown",
        r"os\.makedirs",
        r"os\.mkdir",
        r"chmod\s+",
        r"chown\s+",
    ],
    RiskLevel.MEDIUM: [
        r"requests\.(get|post|put|delete|patch)\s*\(",
        r"urllib\.request",
        r"httpx\.(get|post|put|delete|patch)",
        r"fetch\s*\(",
        r"axios\.",
        r"http\.request",
        r"curl_easy_perform",
        r"socket\.connect",
        r"smtplib\.",
        r"telnetlib\.",
        r"paramiko\.",
    ],
}

# 危险模式的黑名单关键词
DANGEROUS_KEYWORDS = [
    "rm -rf",
    "del /f /s /q",
    "format c:",
    "dd if=",
    "> /dev/null",
    "| sh",
    "| bash",
    "eval $",
    "$( ",
    "` ",
]

# 操作类型映射
OPERATION_TYPE_MAP = {
    RiskLevel.CRITICAL: "system_command",
    RiskLevel.HIGH: "file_write",
    RiskLevel.MEDIUM: "network_request",
}


@dataclass
class OperationPreview:
    """
    操作预览数据类
    表示代码中检测到的单个操作
    """
    operation_type: str  # 操作类型: file_read, file_write, system_command, network_request, data_delete
    code_snippet: str  # 代码片段
    line_number: int  # 行号
    risk_level: RiskLevel  # 风险级别
    requires_confirmation: bool  # 是否需要用户确认
    description: str  # 操作描述
    safe_alternative: Optional[str] = None  # 安全替代方案
    matched_pattern: str = ""  # 匹配到的模式
    context_lines: str = ""  # 上下文代码行


@dataclass
class AnalysisResult:
    """
    分析结果数据类
    """
    total_operations: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    operations: List[OperationPreview] = field(default_factory=list)
    overall_risk_level: RiskLevel = RiskLevel.LOW
    can_auto_execute: bool = True  # 是否可以自动执行（无危险操作）
    warnings: List[str] = field(default_factory=list)


class OperationAnalyzer:
    """
    操作分析器
    在执行前分析代码中的危险操作，返回操作预览
    """

    def __init__(self):
        # 编译正则表达式以提高性能
        self._compiled_patterns: Dict[RiskLevel, List[re.Pattern]] = {}
        for level, patterns in RISK_PATTERNS.items():
            self._compiled_patterns[level] = [
                re.compile(pattern, re.IGNORECASE) for pattern in patterns
            ]

    def analyze_code(
        self,
        code: str,
        language: str = "python"
    ) -> AnalysisResult:
        """
        分析代码中的所有操作

        Args:
            code: 要分析的代码
            language: 代码语言 (python, javascript, etc.)

        Returns:
            AnalysisResult: 分析结果
        """
        result = AnalysisResult()
        lines = code.split('\n')

        for line_num, line in enumerate(lines, start=1):
            # 跳过注释行
            if self._is_comment_line(line, language):
                continue

            # 检测危险关键词
            dangerous_matches = self._check_dangerous_keywords(line)
            for match in dangerous_matches:
                result.warnings.append(f"第 {line_num} 行: 危险命令 '{match}'")

            # 使用正则模式检测
            for risk_level, patterns in self._compiled_patterns.items():
                for pattern in patterns:
                    match = pattern.search(line)
                    if match:
                        operation = self._create_operation_preview(
                            line=line,
                            line_num=line_num,
                            risk_level=risk_level,
                            matched_pattern=pattern.pattern,
                            language=language
                        )
                        result.operations.append(operation)
                        break  # 一行只匹配一个模式

        # 统计结果
        result.total_operations = len(result.operations)
        for op in result.operations:
            if op.risk_level == RiskLevel.CRITICAL:
                result.critical_count += 1
                op.requires_confirmation = True
            elif op.risk_level == RiskLevel.HIGH:
                result.high_count += 1
                op.requires_confirmation = True
            elif op.risk_level == RiskLevel.MEDIUM:
                result.medium_count += 1
                op.requires_confirmation = True
            else:
                result.low_count += 1

        # 判断整体风险级别
        if result.critical_count > 0:
            result.overall_risk_level = RiskLevel.CRITICAL
            result.can_auto_execute = False
        elif result.high_count > 0:
            result.overall_risk_level = RiskLevel.HIGH
            result.can_auto_execute = False
        elif result.medium_count > 0:
            result.overall_risk_level = RiskLevel.MEDIUM

        logger.info(
            f"代码分析完成: {result.total_operations} 个操作, "
            f"风险级别 {result.overall_risk_level.name}, "
            f"可自动执行: {result.can_auto_execute}"
        )

        return result

    def _is_comment_line(self, line: str, language: str) -> bool:
        """检查是否为注释行"""
        stripped = line.strip()
        if language == "python":
            return stripped.startswith('#') or stripped.startswith('"""') or stripped.startswith("'''")
        elif language in ("javascript", "typescript"):
            return stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*')
        elif language in ("java", "c", "cpp", "go", "rust"):
            return stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*')
        return False

    def _check_dangerous_keywords(self, line: str) -> List[str]:
        """检查危险关键词"""
        matches = []
        for keyword in DANGEROUS_KEYWORDS:
            if keyword.lower() in line.lower():
                matches.append(keyword)
        return matches

    def _create_operation_preview(
        self,
        line: str,
        line_num: int,
        risk_level: RiskLevel,
        matched_pattern: str,
        language: str
    ) -> OperationPreview:
        """创建操作预览对象"""
        operation_type = OPERATION_TYPE_MAP.get(risk_level, "unknown")
        description = self._get_operation_description(line, operation_type, risk_level)
        safe_alternative = self._get_safe_alternative(line, operation_type)

        return OperationPreview(
            operation_type=operation_type,
            code_snippet=line.strip(),
            line_number=line_num,
            risk_level=risk_level,
            requires_confirmation=risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH, RiskLevel.MEDIUM),
            description=description,
            safe_alternative=safe_alternative,
            matched_pattern=matched_pattern,
            context_lines=line.strip()
        )

    def _get_operation_description(
        self,
        line: str,
        operation_type: str,
        risk_level: RiskLevel
    ) -> str:
        """获取操作描述"""
        descriptions = {
            "system_command": "系统命令执行",
            "file_write": "文件写入操作",
            "network_request": "网络请求",
            "file_read": "文件读取",
            "data_delete": "数据删除",
        }

        base_desc = descriptions.get(operation_type, "未知操作")

        if risk_level == RiskLevel.CRITICAL:
            if "eval" in line:
                return f"{base_desc} - 动态代码执行，可能执行任意恶意代码"
            elif "exec" in line:
                return f"{base_desc} - exec 动态执行，存在代码注入风险"
            elif "subprocess" in line and "shell=True" in line:
                return f"{base_desc} - Shell 命令注入风险"
            elif "__import__" in line:
                return f"{base_desc} - 动态模块加载，可用于加载恶意模块"

        return base_desc

    def _get_safe_alternative(
        self,
        line: str,
        operation_type: str
    ) -> Optional[str]:
        """获取安全替代方案"""
        alternatives = {
            "system_command": "使用专门的 API 或工具函数代替直接系统调用",
            "file_write": "先备份文件，使用事务写入，或使用沙箱路径",
            "network_request": "使用预定义的 API 端点，配置白名单域名",
        }
        return alternatives.get(operation_type)

    def classify_risk(self, operation: OperationPreview) -> RiskLevel:
        """
        分类风险级别（用于外部调用）

        Args:
            operation: 操作预览对象

        Returns:
            RiskLevel: 风险级别
        """
        return operation.risk_level

    def analyze_json(self, data: dict) -> List[str]:
        """
        分析 JSON 配置中的危险内容

        Args:
            data: 要分析的 JSON 数据

        Returns:
            List[str]: 警告列表
        """
        warnings = []

        def recursive_check(obj, path=""):
            if isinstance(obj, str):
                for keyword in DANGEROUS_KEYWORDS:
                    if keyword in obj:
                        warnings.append(f"路径 {path} 包含危险关键词: {keyword}")
            elif isinstance(obj, dict):
                for key, value in obj.items():
                    recursive_check(value, f"{path}.{key}")
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    recursive_check(item, f"{path}[{i}]")

        recursive_check(data)
        return warnings


# 全局单例
analyzer = OperationAnalyzer()
