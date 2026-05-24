"""
测试覆盖审查 Agent

检测代码的测试覆盖情况，包括：
- 缺失单元测试
- 边缘情况覆盖
- 集成测试缺口
- Mock 过度使用
"""

import re
import logging
from typing import Dict, List, Any, Tuple

from app.agents.review.base_reviewer import BaseReviewer
from app.agents.review.severity import SeverityLevel, ReviewIssue

logger = logging.getLogger("agenthub.agents.review.test_coverage")


class TestCoverageReviewer(BaseReviewer):
    """
    测试覆盖审查 Agent

    分析代码的测试覆盖情况，识别测试缺口和改进建议。
    该 Agent 主要基于静态分析，提供测试覆盖的初步评估。
    """

    name = "TestCoverageReviewer"
    focus_areas = [
        "missing_unit_tests",
        "edge_case_coverage",
        "integration_test_gaps",
        "mock_overuse",
        "test_naming",
        "assertion_quality",
    ]

    # 需要测试的关键代码模式
    CRITICAL_PATTERNS = [
        # 异常处理
        (r'try\s*:\s*\n\s+.*except', "异常处理代码应包含测试"),
        # 条件分支
        (r'if\s+.*:\s*\n\s+.*\n\s+else:', "if-else 分支应包含测试覆盖"),
        # 循环
        (r'for\s+.*:\s*\n\s+.*', "循环逻辑应包含测试覆盖空循环和边界情况"),
        # 异步操作
        (r'async\s+def\s+', "异步函数应包含异步测试"),
    ]

    # 建议测试的内容模式
    NEED_TEST_PATTERNS = [
        # 数据库操作
        (r'\.(query|execute|insert|update|delete)\s*\(', "数据库操作应包含测试"),
        # API 调用
        (r'requests\.(get|post|put|patch|delete)\s*\(', "HTTP 请求应包含测试"),
        (r'fetch\s*\(', "API 调用应包含测试"),
        # 文件操作
        (r'open\s*\(', "文件操作应包含测试"),
        (r'read|write', "I/O 操作应包含测试"),
    ]

    # Mock 过度使用模式
    MOCK_OVERUSE_PATTERNS = [
        # 过度依赖 mock
        (r'mock\.patch\s*\([^)]*\.patch\s*\(', "嵌套 mock 使用过多"),
        (r'@\s*patch.*\n.*@\s*patch', "多个 patch 堆叠，考虑简化测试"),
        # Mock 所有东西
        (r'mock\.MagicMock\s*\(\s*\)', "注意：创建 MagicMock 对象，确保是合理的 mock 而非真实对象"),
    ]

    def _scan(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """
        执行测试覆盖扫描

        注意：该审查器主要分析代码模式，
        真正的测试覆盖率需要使用 coverage.py 等工具运行测试后获得。

        Args:
            code: 待分析的代码
            language: 编程语言
            context: 上下文信息，可能包含关联的测试文件路径

        Returns:
            测试覆盖相关的问题和建议列表
        """
        issues = []

        # 首先检查这是否是测试文件
        if self._is_test_file(context.get("file_path", "")):
            issues.extend(self._scan_test_file(code, language))
        else:
            # 分析源代码，提供测试建议
            issues.extend(self._analyze_code_for_test_coverage(code, language, context))

        return issues

    def _is_test_file(self, file_path: str) -> bool:
        """检查是否是测试文件"""
        test_indicators = [
            "test_", "_test.py", "_tests.py",
            ".test.", ".tests.", "spec_", "_spec.py",
        ]
        return any(indicator in file_path.lower() for indicator in test_indicators)

    def _scan_test_file(self, code: str, language: str) -> List[ReviewIssue]:
        """扫描测试文件本身的问题"""
        issues = []

        # 检查测试命名
        issues.extend(self._check_test_naming(code, language))

        # 检查断言质量
        issues.extend(self._check_assertion_quality(code, language))

        # 检查 Mock 使用
        issues.extend(self._check_mock_usage(code, language))

        return issues

    def _analyze_code_for_test_coverage(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """分析源代码，识别需要测试的代码"""
        issues = []

        # 检查是否有对应的测试文件
        has_test_file = self._check_for_test_file(context)
        if not has_test_file:
            issue = ReviewIssue(
                severity=SeverityLevel.INFO,
                category="coverage",
                title="缺少测试文件",
                description=f"未找到与 {context.get('file_path', '当前文件')} 对应的测试文件",
                file_path=context.get("file_path", ""),
                line_start=0,
                line_end=0,
                code_snippet="",
                suggestion=self._generate_test_file_suggestion(context.get("file_path", ""), language),
                auto_fixable=False,
                rule_id="COV-TEST-001",
            )
            issues.append(issue)

        # 分析关键代码模式
        issues.extend(self._analyze_critical_patterns(code, language))

        return issues

    def _check_for_test_file(self, context: Dict[str, Any]) -> bool:
        """检查是否存在对应的测试文件"""
        file_path = context.get("file_path", "")

        # 简化检测：如果指定了测试文件列表
        test_files = context.get("test_files", [])
        if test_files:
            return bool(test_files)

        # 如果是源代码文件，检查同目录下是否有测试文件
        # 这里简化处理，实际应该检查文件系统
        return False

    def _check_test_naming(self, code: str, language: str) -> List[ReviewIssue]:
        """检查测试命名规范"""
        issues = []

        lines = code.splitlines()
        test_functions = []

        if language.lower() in ["python", "py"]:
            for i, line in enumerate(lines, 1):
                match = re.match(r'\s*def\s+(test_\w+)\s*\(', line)
                if match:
                    test_functions.append((i, match.group(1), line.strip()))

        # 检查测试函数命名
        for line_num, func_name, full_line in test_functions:
            if not func_name.startswith("test_"):
                issue = ReviewIssue(
                    severity=SeverityLevel.LOW,
                    category="coverage",
                    title="测试函数命名不规范",
                    description=f"测试函数应使用 test_ 前缀，当前: {func_name}",
                    line_start=line_num,
                    line_end=line_num,
                    code_snippet=full_line,
                    suggestion="使用 test_ 前缀命名测试函数，如: test_function_name_scenario",
                    auto_fixable=True,
                    rule_id="COV-NAME-001",
                )
                issues.append(issue)

        # 检查测试文件是否包含测试
        if "def test_" not in code and "it(" not in code:
            issue = ReviewIssue(
                severity=SeverityLevel.INFO,
                category="coverage",
                title="测试文件为空",
                description="测试文件中没有找到任何测试函数",
                line_start=0,
                line_end=0,
                code_snippet="",
                suggestion="添加测试函数来验证代码行为",
                auto_fixable=False,
                rule_id="COV-NAME-002",
            )
            issues.append(issue)

        return issues

    def _check_assertion_quality(self, code: str, language: str) -> List[ReviewIssue]:
        """检查断言质量"""
        issues = []

        lines = code.splitlines()
        test_functions = []
        current_test = None

        for i, line in enumerate(lines, 1):
            # 找到测试函数
            if language.lower() in ["python", "py"]:
                match = re.match(r'\s*def\s+(test_\w+)\s*\(', line)
                if match:
                    if current_test:
                        test_functions.append(current_test)
                    current_test = {"name": match.group(1), "start": i, "lines": []}
            elif language.lower() in ["javascript", "typescript"]:
                if "it(" in line or "test(" in line:
                    match = re.search(r'["\'](.+)["\']', line)
                    if match:
                        name = match.group(1)
                        if current_test:
                            test_functions.append(current_test)
                        current_test = {"name": name, "start": i, "lines": []}

            if current_test:
                current_test["lines"].append(line)

        if current_test:
            test_functions.append(current_test)

        # 检查每个测试的断言数量
        for test in test_functions:
            test_content = '\n'.join(test["lines"])
            assert_count = len(re.findall(r'\bassert\b|\.toBe\(|\.toEqual\(|\.toHaveBeenCalled', test_content))

            if assert_count == 0:
                issue = ReviewIssue(
                    severity=SeverityLevel.HIGH,
                    category="coverage",
                    title=f"测试缺少断言: {test['name']}",
                    description=f"测试函数 '{test['name']}' 没有包含任何断言",
                    line_start=test["start"],
                    line_end=test["start"] + len(test["lines"]) - 1,
                    code_snippet=f"def {test['name']}(...):",
                    suggestion="添加断言来验证预期结果，如: assert result == expected",
                    auto_fixable=False,
                    rule_id="COV-ASSERT-001",
                )
                issues.append(issue)
            elif assert_count == 1:
                issue = ReviewIssue(
                    severity=SeverityLevel.INFO,
                    category="coverage",
                    title=f"测试断言较少: {test['name']}",
                    description=f"测试函数 '{test['name']}' 只包含 {assert_count} 个断言，建议增加更多断言来充分验证功能",
                    line_start=test["start"],
                    line_end=test["start"] + len(test["lines"]) - 1,
                    code_snippet=f"def {test['name']}(...): # {assert_count} assertions",
                    suggestion="建议添加更多断言来验证不同的方面：\n"
                             "- 正常情况的结果\n"
                             "- 边界条件\n"
                             "- 错误情况",
                    auto_fixable=False,
                    rule_id="COV-ASSERT-002",
                )
                issues.append(issue)

        return issues

    def _check_mock_usage(self, code: str, language: str) -> List[ReviewIssue]:
        """检查 Mock 使用情况"""
        issues = []

        # 计算 mock 使用比例
        lines = code.splitlines()
        mock_lines = 0
        total_lines = 0

        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                total_lines += 1
                if any(x in stripped for x in ['mock', 'Mock', 'stub', 'spy']):
                    mock_lines += 1

        if total_lines > 0:
            mock_ratio = mock_lines / total_lines
            if mock_ratio > 0.5:
                issue = ReviewIssue(
                    severity=SeverityLevel.INFO,
                    category="coverage",
                    title="Mock 使用比例较高",
                    description=f"测试代码中约 {mock_ratio:.0%} 的代码与 Mock 相关，可能过度依赖 Mock",
                    line_start=0,
                    line_end=0,
                    code_snippet="",
                    suggestion="建议:\n"
                             "1. 优先使用真实对象而非 Mock\n"
                             "2. 对于简单的依赖，考虑使用真实的轻量级实现\n"
                             "3. Mock 应主要用于外部依赖（数据库、网络请求等）",
                    auto_fixable=False,
                    rule_id="COV-MOCK-001",
                )
                issues.append(issue)

        # 检查未验证的 mock 调用
        if 'mock' in code.lower() or 'jest.fn()' in code:
            issue = ReviewIssue(
                severity=SeverityLevel.INFO,
                category="coverage",
                title="使用 Mock 进行测试",
                description="检测到测试中使用了 Mock，请确保正确验证 Mock 的调用",
                line_start=0,
                line_end=0,
                code_snippet="",
                suggestion="最佳实践:\n"
                         "1. 使用 toHaveBeenCalledTimes() 验证调用次数\n"
                         "2. 使用 toHaveBeenCalledWith() 验证调用参数\n"
                         "3. 避免过度 Mock，保持测试的真实感",
                auto_fixable=False,
                rule_id="COV-MOCK-002",
            )
            issues.append(issue)

        return issues

    def _analyze_critical_patterns(self, code: str, language: str) -> List[ReviewIssue]:
        """分析需要测试的关键代码模式"""
        issues = []

        lines = code.splitlines()

        for i, line in enumerate(lines, 1):
            for pattern, description in self.CRITICAL_PATTERNS:
                if re.search(pattern, line):
                    issue = ReviewIssue(
                        severity=SeverityLevel.INFO,
                        category="coverage",
                        title="建议添加测试覆盖",
                        description=f"{description}",
                        line_start=i,
                        line_end=i,
                        code_snippet=line.strip(),
                        suggestion=self._get_test_suggestion(pattern, language),
                        auto_fixable=False,
                        rule_id="COV-PATTERN-001",
                    )
                    issues.append(issue)

        return issues

    def _get_test_suggestion(self, pattern: str, language: str) -> str:
        """根据代码模式生成测试建议"""
        suggestions = {
            r'try\s*:\s*\n\s+.*except': "测试建议:\n"
                                       "- 测试正常执行路径\n"
                                       "- 测试异常发生时的行为\n"
                                       "- 使用 pytest.raises() 或 @pytest.mark.parametrize 测试异常\n\n"
                                       "示例:\n"
                                       "with pytest.raises(ValueError):\n"
                                       "    function_under_test(invalid_input)",
            r'if\s+.*:\s*\n\s+.*\n\s+else:': "测试建议:\n"
                                                   "- 测试 if 分支\n"
                                                   "- 测试 else 分支\n"
                                                   "- 使用 @pytest.mark.parametrize 测试多种条件",
            r'for\s+.*:\s*\n\s+.*': "测试建议:\n"
                                    "- 测试空集合情况\n"
                                    "- 测试单个元素\n"
                                    "- 测试多个元素\n"
                                    "- 测试边界情况（如列表开头和结尾）",
            r'async\s+def\s+': "测试建议:\n"
                              "- 使用 pytest-asyncio 或 unittest.IsolatedAsyncioTestCase\n"
                              "- 测试异步函数的正常返回\n"
                              "- 测试异步函数的异常情况\n\n"
                              "示例:\n"
                              "@pytest.mark.asyncio\n"
                              "async def test_async_function():\n"
                              "    result = await async_function()\n"
                              "    assert result == expected",
        }

        for p, suggestion in suggestions.items():
            if re.search(p, pattern):
                return suggestion

        return "请为该代码添加适当的测试覆盖。"

    def _generate_test_file_suggestion(self, source_file: str, language: str) -> str:
        """生成创建测试文件的建议"""
        file_basename = source_file.split('/')[-1].split('\\')[-1].split('.')[0]

        if language.lower() in ["python", "py"]:
            test_filename = f"test_{file_basename}.py"
            return f"""建议创建测试文件: {test_filename}

示例测试文件结构:
```python
import pytest
from {file_basename} import ...

class Test{file_basename.title().replace('_', '')}:
    def test_basic_functionality(self):
        # 测试基本功能
        pass

    def test_edge_cases(self):
        # 测试边界情况
        pass

    @pytest.mark.parametrize("input,expected", [
        (value1, expected1),
        (value2, expected2),
    ])
    def test_parametrized(self, input, expected):
        # 参数化测试
        pass
```

运行测试:
```bash
pytest {test_filename} -v
```"""

        elif language.lower() in ["javascript", "typescript", "js", "ts"]:
            test_filename = f"{file_basename}.test.ts"
            return f"""建议创建测试文件: {test_filename}

示例测试文件结构:
```typescript
describe('{file_basename}', () => {{
    it('should handle basic functionality', () => {{
        // 测试基本功能
    }});

    it('should handle edge cases', () => {{
        // 测试边界情况
    }});
}});
```

运行测试:
```bash
npm test
```"""

        return "请为该模块创建相应的测试文件。"
