"""
代码风格审查 Agent

检测代码风格、可维护性和最佳实践问题。
包括：命名规范、函数长度、代码重复、注释质量、导入组织、错误处理等。
"""
from __future__ import annotations

import re
import logging
from typing import Dict, List, Any, Tuple

from app.agents.review.base_reviewer import BaseReviewer
from app.agents.review.severity import SeverityLevel, ReviewIssue

logger = logging.getLogger("agenthub.agents.review.style")


class StyleReviewer(BaseReviewer):
    """
    代码风格审查 Agent

    检测代码中的风格问题、可维护性问题和最佳实践违规。
    支持可配置的代码规范（从项目配置读取）。
    """

    name = "StyleReviewer"
    focus_areas = [
        "naming_convention",
        "function_length",
        "code_duplication",
        "comment_quality",
        "import_organization",
        "error_handling",
        "magic_numbers",
        "complexity",
        "dead_code",
    ]

    # 可配置的参数默认值
    DEFAULT_MAX_FUNCTION_LENGTH = 50
    DEFAULT_MAX_COMPLEXITY = 10
    DEFAULT_NAMING_CONVENTION = "snake_case"  # snake_case, camelCase, PascalCase

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__()
        config = config or {}
        self.max_function_length = config.get("max_function_length", self.DEFAULT_MAX_FUNCTION_LENGTH)
        self.max_complexity = config.get("max_complexity", self.DEFAULT_MAX_COMPLEXITY)
        self.naming_convention = config.get("naming_convention", self.DEFAULT_NAMING_CONVENTION)
        self.check_magic_numbers = config.get("check_magic_numbers", True)
        self.check_dead_code = config.get("check_dead_code", True)

    # 命名规范检查
    NAMING_PATTERNS = {
        "python": {
            "function": r'def\s+([a-z_][a-z0-9_]*)\s*\(',
            "class": r'class\s+([A-Z][a-zA-Z0-9]*)\s*[:\(]',
            "variable": r'([a-z_][a-z0-9_]*)\s*=',
            "constant": r'([A-Z_][A-Z0-9_]*)\s*=',
            "private": r'__([a-z_][a-z0-9_]*)',
        },
        "javascript": {
            "function": r'function\s+([a-z_][a-zA-Z0-9]*)\s*\(',
            "const": r'const\s+([a-z_][a-zA-Z0-9]*)\s*=',
            "let": r'let\s+([a-z_][a-zA-Z0-9]*)\s*=',
            "class": r'class\s+([A-Z][a-zA-Z0-9]*)',
            "method": r'([a-z_][a-zA-Z0-9]*)\s*\([^)]*\)\s*\{',
        },
        "java": {
            "method": r'([a-z][a-zA-Z0-9]*)\s*\([^)]*\)\s*\{',
            "class": r'class\s+([A-Z][a-zA-Z0-9]*)',
            "variable": r'([a-z][a-zA-Z0-9]*)\s+([a-z_][a-zA-Z0-9]*)\s*=',
            "constant": r'static\s+final\s+([A-Z_][A-Z0-9_]*)',
        },
    }

    # 魔法数字检测
    MAGIC_NUMBER_PATTERNS = [
        (r'for\s+.*\s+in\s+range\s*\(\s*(\d+)\s*\)', "检测到魔法数字: {num}，建议定义为常量"),
        (r'if\s+.*\s*==\s*(\d+)\s*(?!\s*[+\-*/])', "检测到魔法数字: {num}，建议定义为常量"),
        (r'slice\s*\(\s*(\d+)\s*,', "检测到数组切片魔法数字: {num}，建议定义为常量"),
        (r'limit\s*=\s*(\d+)', "检测到分页魔法数字: {num}，建议定义为常量"),
        (r'timeout\s*=\s*(\d+)', "检测到超时魔法数字: {num}，建议定义为常量"),
    ]

    # 代码重复检测（简化的相似代码块检测）
    DUPLICATION_PATTERNS = [
        # 重复的 import
        (r'^import\s+\w+(\s+as\s+\w+)?\s*$', "重复导入检测"),
    ]

    # 注释质量检测
    COMMENT_PATTERNS = [
        # TODO 注释
        (r'#\s*TODO', "存在 TODO 注释"),
        (r'//\s*TODO', "存在 TODO 注释"),
        (r'/\*\s*TODO', "存在 TODO 注释"),
        # FIXME 注释
        (r'#\s*FIXME', "存在 FIXME 注释"),
        (r'//\s*FIXME', "存在 FIXME 注释"),
        # XXX 注释
        (r'#\s*XXX', "存在 XXX 注释"),
        (r'//\s*XXX', "存在 XXX 注释"),
    ]

    # 错误处理检测
    ERROR_HANDLING_PATTERNS = [
        # 空的 except 块
        (r'except\s*[:\w]*:\s*(?:#.*)?\s*$', "检测到空的异常处理块"),
        (r'except\s*[:\w]*:\s*\n\s*pass', "检测到只包含 pass 的异常处理"),
        # Bare except
        (r'except\s*:', "检测到 Bare except，建议指定具体异常类型"),
        # 只记录日志但不抛出
        (r'except[^:]*:\s*\n\s+log', "异常处理中只记录日志，建议根据情况决定是否需要重新抛出"),
    ]

    def _scan(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """执行代码风格扫描"""
        issues = []

        # 根据语言选择扫描规则
        lang_key = self._get_language_key(language)
        if lang_key:
            issues.extend(self._scan_naming(code, lang_key))
            issues.extend(self._scan_functions(code, lang_key))
            issues.extend(self._scan_imports(code, lang_key))

        # 通用扫描
        if self.check_magic_numbers:
            issues.extend(self._scan_magic_numbers(code, language))
        issues.extend(self._scan_comments(code, language))
        issues.extend(self._scan_error_handling(code, language))
        if self.check_dead_code:
            issues.extend(self._scan_dead_code(code, language))
        issues.extend(self._scan_complexity(code, language))

        return issues

    def _get_language_key(self, language: str) -> str:
        """获取语言对应的配置键"""
        mapping = {
            "python": "python", "py": "python",
            "javascript": "javascript", "js": "javascript",
            "typescript": "javascript", "ts": "javascript",
            "java": "java",
        }
        return mapping.get(language.lower(), "")

    def _scan_naming(self, code: str, lang_key: str) -> List[ReviewIssue]:
        """扫描命名规范"""
        issues = []
        naming_config = self.NAMING_PATTERNS.get(lang_key, {})

        if not naming_config:
            return issues

        lines = code.splitlines()
        for line_num, line in enumerate(lines, 1):
            for pattern_type, pattern in naming_config.items():
                matches = re.finditer(pattern, line)
                for match in matches:
                    name = match.group(1) if match.groups() else ""

                    # 检查是否违反命名规范
                    violation = self._check_naming_violation(name, pattern_type, lang_key)
                    if violation:
                        issue = ReviewIssue(
                            severity=SeverityLevel.LOW,
                            category="style",
                            title=f"命名规范: {violation['title']}",
                            description=violation['description'],
                            line_start=line_num,
                            line_end=line_num,
                            code_snippet=line.strip(),
                            suggestion=violation['suggestion'],
                            auto_fixable=False,
                            rule_id=f"STYLE-NAME-{pattern_type.upper()[:4]}-001",
                        )
                        issues.append(issue)

        return issues

    def _check_naming_violation(
        self,
        name: str,
        pattern_type: str,
        lang_key: str
    ) -> Dict[str, str] | None:
        """检查命名违规"""
        if not name:
            return None

        violations = []

        # Python 函数命名检查
        if lang_key == "python" and pattern_type == "function":
            if name[0].isupper():
                return {
                    "title": "函数名不应使用 PascalCase",
                    "description": f"函数名 '{name}' 使用了 PascalCase，应使用 snake_case",
                    "suggestion": f"建议改为: {self._to_snake_case(name)}",
                }

        # Python 类名检查
        if lang_key == "python" and pattern_type == "class":
            if not name[0].isupper():
                return {
                    "title": "类名应使用 PascalCase",
                    "description": f"类名 '{name}' 未使用 PascalCase",
                    "suggestion": f"建议改为: {self._to_pascal_case(name)}",
                }

        # JavaScript 函数命名检查
        if lang_key == "javascript" and pattern_type == "function":
            if '_' in name and name[0] != '_':
                return {
                    "title": "函数名建议使用 camelCase",
                    "description": f"函数名 '{name}' 包含下划线，建议使用 camelCase",
                    "suggestion": f"建议改为: {self._to_camel_case(name)}",
                }

        # 常量检查
        if pattern_type in ["constant", "const"] and name.islower():
            return {
                "title": "常量名应使用大写",
                "description": f"常量名 '{name}' 使用了小写，应使用 UPPER_SNAKE_CASE",
                "suggestion": f"建议改为: {name.upper()}",
            }

        return None

    def _to_snake_case(self, name: str) -> str:
        """转换为 snake_case"""
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()

    def _to_camel_case(self, name: str) -> str:
        """转换为 camelCase"""
        components = name.split('_')
        return components[0].lower() + ''.join(x.title() for x in components[1:])

    def _to_pascal_case(self, name: str) -> str:
        """转换为 PascalCase"""
        components = name.split('_')
        return ''.join(x.title() for x in components)

    def _scan_functions(self, code: str, lang_key: str) -> List[ReviewIssue]:
        """扫描函数长度问题"""
        issues = []

        if lang_key == "python":
            # 检测函数定义和缩进
            lines = code.splitlines()
            in_function = False
            function_start = 0
            function_indent = 0
            function_lines = []
            function_name = ""

            for i, line in enumerate(lines, 1):
                stripped = line.strip()

                # 函数定义
                func_match = re.match(r'(def|async\s+def)\s+(\w+)\s*\(', stripped)
                if func_match:
                    if in_function and len(function_lines) > self.max_function_length:
                        issue = ReviewIssue(
                            severity=SeverityLevel.MEDIUM,
                            category="style",
                            title=f"函数过长: {function_name}",
                            description=f"函数 {function_name} 包含 {len(function_lines)} 行代码，超过建议的 {self.max_function_length} 行",
                            line_start=function_start,
                            line_end=i - 1,
                            code_snippet=f"def {function_name}(...): # {len(function_lines)} lines",
                            suggestion="建议将函数拆分为更小的、单一职责的函数",
                            auto_fixable=False,
                            rule_id="STYLE-FUNC-LEN-001",
                        )
                        issues.append(issue)

                    in_function = True
                    function_start = i
                    function_indent = len(line) - len(line.lstrip())
                    function_lines = [stripped]
                    function_name = func_match.group(2)
                    continue

                if in_function:
                    # 检查是否仍在函数内
                    current_indent = len(line) - len(line.lstrip())
                    if stripped and current_indent <= function_indent and not stripped.startswith('#'):
                        # 函数结束
                        if len(function_lines) > self.max_function_length:
                            issue = ReviewIssue(
                                severity=SeverityLevel.MEDIUM,
                                category="style",
                                title=f"函数过长: {function_name}",
                                description=f"函数 {function_name} 包含 {len(function_lines)} 行代码，超过建议的 {self.max_function_length} 行",
                                line_start=function_start,
                                line_end=i - 1,
                                code_snippet=f"def {function_name}(...): # {len(function_lines)} lines",
                                suggestion="建议将函数拆分为更小的、单一职责的函数",
                                auto_fixable=False,
                                rule_id="STYLE-FUNC-LEN-001",
                            )
                            issues.append(issue)
                        in_function = False

                    if in_function or (not stripped and i < len(lines)):
                        function_lines.append(stripped)

            # 检查最后一个函数
            if in_function and len(function_lines) > self.max_function_length:
                issue = ReviewIssue(
                    severity=SeverityLevel.MEDIUM,
                    category="style",
                    title=f"函数过长: {function_name}",
                    description=f"函数 {function_name} 包含 {len(function_lines)} 行代码，超过建议的 {self.max_function_length} 行",
                    line_start=function_start,
                    line_end=function_start + len(function_lines) - 1,
                    code_snippet=f"def {function_name}(...): # {len(function_lines)} lines",
                    suggestion="建议将函数拆分为更小的、单一职责的函数",
                    auto_fixable=False,
                    rule_id="STYLE-FUNC-LEN-001",
                )
                issues.append(issue)

        return issues

    def _scan_imports(self, code: str, lang_key: str) -> List[ReviewIssue]:
        """扫描导入语句组织问题"""
        issues = []

        if lang_key == "python":
            lines = code.splitlines()
            import_lines = []
            in_docstring = False

            for i, line in enumerate(lines, 1):
                # 跳过文档字符串
                if '"""' in line or "'''" in line:
                    in_docstring = not in_docstring
                    continue
                if in_docstring:
                    continue

                # 检测 import 语句
                if re.match(r'^\s*(import|from)\s+', line):
                    import_lines.append((i, line.strip()))

            # 检查重复导入
            seen_imports = set()
            for line_num, import_line in import_lines:
                # 规范化 import 语句
                normalized = import_line.replace('import ', '').split(' as ')[0].split('.')[-1].strip()
                if normalized in seen_imports:
                    issue = ReviewIssue(
                        severity=SeverityLevel.LOW,
                        category="style",
                        title="重复导入",
                        description=f"检测到重复的导入: {import_line}",
                        line_start=line_num,
                        line_end=line_num,
                        code_snippet=import_line,
                        suggestion="移除重复的导入语句",
                        auto_fixable=True,
                        rule_id="STYLE-IMPORT-001",
                    )
                    issues.append(issue)
                seen_imports.add(normalized)

        return issues

    def _scan_magic_numbers(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描魔法数字"""
        issues = []

        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            # 跳过注释行
            if line.strip().startswith(('#', '//')):
                continue

            for pattern, description_template in self.MAGIC_NUMBER_PATTERNS:
                matches = re.finditer(pattern, line)
                for match in matches:
                    if match.groups():
                        num = match.group(1)
                        # 排除一些常见的非魔法数字
                        if num in ['0', '1', '2', '100', '1000'] and 'offset' not in line.lower():
                            continue
                        if int(num) > 1000 and 'id' in line.lower():
                            continue

                        description = description_template.format(num=num)
                        issue = ReviewIssue(
                            severity=SeverityLevel.LOW,
                            category="style",
                            title="魔法数字",
                            description=f"{description}。数字: {num}",
                            line_start=i,
                            line_end=i,
                            code_snippet=line.strip(),
                            suggestion="建议将数字定义为有意义的常量，提高代码可读性和可维护性",
                            auto_fixable=False,
                            rule_id="STYLE-MAGIC-001",
                        )
                        issues.append(issue)

        return issues

    def _scan_comments(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描注释质量问题"""
        issues = []

        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            for pattern, description in self.COMMENT_PATTERNS:
                if re.search(pattern, line, re.IGNORECASE):
                    severity = SeverityLevel.INFO
                    if 'FIXME' in line.upper():
                        severity = SeverityLevel.MEDIUM

                    issue = ReviewIssue(
                        severity=severity,
                        category="style",
                        title="注释标记",
                        description=f"{description}，行 {i}",
                        line_start=i,
                        line_end=i,
                        code_snippet=line.strip(),
                        suggestion="请及时处理 TODO/FIXME 注释，或将其转换为正式的问题跟踪",
                        auto_fixable=False,
                        rule_id="STYLE-COMMENT-001",
                    )
                    issues.append(issue)

        return issues

    def _scan_error_handling(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描错误处理问题"""
        issues = []

        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            for pattern, description in self.ERROR_HANDLING_PATTERNS:
                if re.search(pattern, line, re.IGNORECASE):
                    severity = SeverityLevel.MEDIUM
                    if 'pass' in line:
                        severity = SeverityLevel.HIGH

                    issue = ReviewIssue(
                        severity=severity,
                        category="style",
                        title="错误处理问题",
                        description=f"{description}，行 {i}",
                        line_start=i,
                        line_end=i,
                        code_snippet=line.strip(),
                        suggestion=self._get_error_handling_suggestion(pattern),
                        auto_fixable=False,
                        rule_id="STYLE-ERROR-001",
                    )
                    issues.append(issue)

        return issues

    def _get_error_handling_suggestion(self, pattern: str) -> str:
        """获取错误处理的修复建议"""
        suggestions = {
            r'except\s*[:\w]*:\s*(?:#.*)?\s*$': "空异常处理可能导致问题被静默忽略。建议至少记录异常日志。",
            r'except\s*[:\w]*:\s*\n\s*pass': "只包含 pass 的异常处理会静默忽略错误。建议添加适当的错误处理逻辑。",
            r'except\s*:': "Bare except 会捕获所有异常，包括 KeyboardInterrupt。建议指定具体的异常类型。",
        }

        for p, suggestion in suggestions.items():
            if re.search(p, pattern):
                return suggestion

        return "请改进错误处理逻辑。"

    def _scan_dead_code(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描死代码"""
        issues = []

        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            # 检测未使用的变量
            unused_var = re.match(r'^\s*_?\w+\s*=\s*.+$', line)
            if unused_var and not line.strip().startswith(('#', '//')):
                var_name = unused_var.group(1)
                # 排除常见的使用下划线前缀表示"有意未使用"的变量
                if not var_name.startswith('_'):
                    # 简化检测：后续行中没有使用该变量
                    remaining_lines = '\n'.join(lines[i:])
                    if var_name not in remaining_lines:
                        issue = ReviewIssue(
                            severity=SeverityLevel.INFO,
                            category="style",
                            title="可能的未使用变量",
                            description=f"变量 '{var_name}' 声明后似乎未使用",
                            line_start=i,
                            line_end=i,
                            code_snippet=line.strip(),
                            suggestion="如果确实未使用，可以删除该变量；如果是有意保留以备后用，使用 _ 或 __ 前缀",
                            auto_fixable=False,
                            rule_id="STYLE-DEAD-001",
                        )
                        issues.append(issue)

        return issues

    def _scan_complexity(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描代码复杂度"""
        issues = []

        lines = code.splitlines()
        if language.lower() in ["python", "py"]:
            # 简单嵌套深度检测
            max_depth = 0
            current_depth = 0
            depth_start_line = 0

            for i, line in enumerate(lines, 1):
                stripped = line.strip()
                if not stripped or stripped.startswith('#'):
                    continue

                # 计算缩进级别
                indent = len(line) - len(line.lstrip())

                # 检测嵌套控制流
                if any(kw in stripped for kw in ['if ', 'elif ', 'for ', 'while ', 'with ']):
                    if current_depth == 0:
                        depth_start_line = i
                    current_depth += 1
                    if current_depth > max_depth:
                        max_depth = current_depth

                # 减少深度（简化检测）
                if stripped and not any(kw in stripped for kw in ['if ', 'elif ', 'for ', 'while ', 'with ']):
                    if indent == 0 and current_depth > 0:
                        if current_depth > 3:  # 嵌套超过 3 层
                            issue = ReviewIssue(
                                severity=SeverityLevel.MEDIUM,
                                category="style",
                                title="嵌套过深",
                                description=f"代码嵌套深度达到 {max_depth} 层，超过建议的 3 层限制",
                                line_start=depth_start_line,
                                line_end=i - 1,
                                code_snippet="...",
                                suggestion="建议使用以下方法降低嵌套深度：\n"
                                         "1. 提取为独立函数\n"
                                         "2. 使用 early return\n"
                                         "3. 使用卫语句 (guard clause)\n"
                                         "4. 考虑策略模式或状态模式",
                                auto_fixable=False,
                                rule_id="STYLE-COMPLEX-001",
                            )
                            issues.append(issue)
                        max_depth = 0
                        current_depth = 0

        return issues
