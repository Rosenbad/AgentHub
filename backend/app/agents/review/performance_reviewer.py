"""
性能审查 Agent

检测常见的性能问题，包括：
- N+1 查询问题
- 内存泄漏
- 低效循环
- 不必要的重复计算
- 阻塞操作
- 大数据处理问题
"""

import re
import logging
from typing import Dict, List, Any, Tuple

from app.agents.review.base_reviewer import BaseReviewer
from app.agents.review.severity import SeverityLevel, ReviewIssue

logger = logging.getLogger("agenthub.agents.review.performance")


class PerformanceReviewer(BaseReviewer):
    """
    性能审查 Agent

    检测代码中的性能瓶颈和反模式，
    帮助优化应用响应速度和资源使用。
    """

    name = "PerformanceReviewer"
    focus_areas = [
        "n_plus_1_query",
        "memory_leak",
        "inefficient_loop",
        "unnecessary_recalculation",
        "blocking_operation",
        "large_data_handling",
        "string_concatenation",
        "regex_in_loop",
        "database_query",
        "network_request",
    ]

    # N+1 查询模式（ORM 使用中的常见问题）
    N_PLUS_1_PATTERNS = [
        # 在循环中查询数据库
        (r'for\s+.*:\s*\n\s+.*\.query\s*\(', "可能的 N+1 查询：在循环中执行数据库查询"),
        (r'for\s+.*:\s*\n\s+.*\.get\s*\(', "可能的 N+1 查询：在循环中执行单条查询"),
        (r'for\s+.*:\s*\n\s+.*\.filter\s*\(', "可能的 N+1 查询：在循环中执行过滤查询"),
        (r'for\s+.*:\s*\n\s+.*\.all\s*\(\)', "可能的 N+1 查询：在循环中查询所有记录"),
        # JavaScript 中的 N+1
        (r'forEach\s*\(.*=>\s*\{[^}]*await.*find', "可能的 N+1 查询：forEach 中执行异步查询"),
        (r'for\s*\([^)]*\)\s*\{[^}]*await.*find', "可能的 N+1 查询：for 循环中执行异步查询"),
        (r'\.map\s*\([^)]*=>\s*[^)]*\.find\s*\(', "可能的 N+1 查询：map 中执行查询"),
    ]

    # 内存泄漏模式
    MEMORY_LEAK_PATTERNS = [
        # 全局变量累积
        (r'^global\s+\w+', "可能的内存泄漏：全局变量"),
        # 事件监听器未移除
        (r'\.addEventListener\s*\([^,)]+,[^)]+\)', "可能的内存泄漏：添加事件监听器"),
        # 定时器未清理
        (r'setInterval\s*\(', "可能的内存泄漏：setInterval 未清理"),
        # 大对象缓存
        (r'cache\s*=\s*\{', "可能的内存泄漏：大对象缓存"),
        (r'@\s*lru_cache\s*\(', "注意：使用 LRU 缓存，请确保大小限制合理"),
        # Python 中的全局变量存储
        (r'^\s*\w+\s*=\s*\[\s*\]', "可能的内存泄漏：全局列表持续增长"),
        (r'^\s*\w+\s*=\s*\{\s*\}', "可能的内存泄漏：全局字典持续增长"),
    ]

    # 低效循环模式
    INEFFICIENT_LOOP_PATTERNS = [
        # 嵌套循环
        (r'for\s+[^:]+:\s*\n\s+for\s+[^:]+:', "性能问题：嵌套循环，可能导致 O(n²) 复杂度"),
        # 在循环中进行字符串拼接
        (r'for\s+[^:]+:\s*\n\s+.*\+=', "性能问题：在循环中拼接字符串"),
        # 在循环中进行 I/O 操作
        (r'for\s+[^:]+:\s*\n\s+.*\.write\s*\(', "性能问题：在循环中执行写操作"),
        # 重复计算
        (r'while\s+[^:]+:\s*\n\s+.*\.append\s*\(', "注意：循环中 append 操作"),
    ]

    # 不必要的重复计算模式
    RECALCULATION_PATTERNS = [
        # 在循环中计算长度
        (r'for\s+.*len\s*\([^)]+\)', "性能问题：在循环条件中重复计算长度"),
        # 重复调用函数
        (r'len\s*\([^)]+\)\s+for\s+', "注意：列表推导式中计算长度"),
        # 重复的方法调用
        (r'\.get\s*\([^)]+\)\s*\.\s*get\s*\(', "可能的重复计算：链式 get 调用"),
        # 在循环中创建相同的对象
        (r'for\s+[^:]+:\s*\n\s+.*Config\s*\(', "注意：在循环中重复创建配置对象"),
    ]

    # 阻塞操作模式
    BLOCKING_OPERATION_PATTERNS = [
        # 同步文件 I/O
        (r'open\s*\([^)]*\)\s*(?!\s*as)', "注意：同步文件打开操作"),
        (r'with\s+open\s*\([^)]*\)', "注意：同步文件读取操作"),
        # 同步 HTTP 请求
        (r'requests\.(get|post)\s*\(', "性能问题：使用同步 HTTP 请求"),
        (r'http\.client\.HTTPConnection\s*\(', "性能问题：同步 HTTP 连接"),
        # 同步数据库操作
        (r'\.execute\s*\([^)]*\)\.fetchall\s*\(', "注意：同步数据库查询获取所有结果"),
        # 同步 sleep
        (r'time\.sleep\s*\(', "注意：同步阻塞等待"),
        # 大文件同步读取
        (r'\.read\s*\(\s*\)', "注意：读取整个文件内容"),
        (r'\.readlines\s*\(\s*\)', "注意：读取所有行为列表"),
    ]

    # 大数据处理问题
    LARGE_DATA_PATTERNS = [
        # 一次性加载大文件
        (r'json\.load\s*\([^)]*file[^)]*\)', "注意：一次性加载 JSON 文件到内存"),
        (r'yaml\.load\s*\([^)]*file[^)]*\)', "注意：一次性加载 YAML 文件到内存"),
        (r'pandas\.read_csv\s*\(', "注意：读取 CSV 文件，请注意文件大小"),
        # 大列表操作
        (r'\*\*\s*\d+\s*(?=\s*[,\)\]])', "注意：列表重复展开操作"),
        # 笛卡尔积
        (r'itertools\.product\s*\(', "注意：笛卡尔积可能导致大量组合"),
    ]

    # 字符串拼接问题
    STRING_CONCAT_PATTERNS = [
        # 在循环中用 += 拼接字符串
        (r'for\s+[^:]+:\s*\n\s+.*\+\s*=', "性能问题：循环中使用 += 拼接字符串，应使用 list 或 join"),
        # 使用 + 拼接多个字符串
        (r'["\'][^"\']+["\']\s*\+\s*["\'][^"\']+["\']\s*\+\s*["\'][^"\']+["\']', "建议：使用 f-string 或 join 替代多字符串拼接"),
    ]

    # 正则表达式问题
    REGEX_IN_LOOP_PATTERNS = [
        # 在循环中编译正则
        (r'for\s+[^:]+:\s*\n\s+re\.compile\s*\(', "性能问题：在循环中重复编译正则表达式"),
        (r'for\s+[^:]+:\s*\n\s+re\.match\s*\(', "性能问题：在循环中重复调用正则匹配"),
        (r'for\s+[^:]+:\s*\n\s+re\.search\s*\(', "性能问题：在循环中重复调用正则搜索"),
        # 在列表推导式中使用正则
        (r'\[.*re\.(match|search|findall)\s*\(', "注意：列表推导式中使用正则表达式"),
    ]

    def _scan(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """执行性能扫描"""
        issues = []

        # 根据语言选择扫描规则
        if language.lower() in ["python", "py"]:
            issues.extend(self._scan_python(code, context))
        elif language.lower() in ["javascript", "typescript", "js", "ts", "jsx", "tsx"]:
            issues.extend(self._scan_javascript(code, context))
        elif language.lower() in ["java"]:
            issues.extend(self._scan_java(code, context))

        # 通用性能问题扫描
        issues.extend(self._scan_string_operations(code, context))
        issues.extend(self._scan_regex_operations(code, context))

        return issues

    def _scan_python(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """Python 特定性能扫描"""
        issues = []

        # N+1 查询检测
        issues.extend(self._check_patterns(code, self.N_PLUS_1_PATTERNS, "n_plus_1_query", {
            "severity": SeverityLevel.HIGH,
        }))

        # 阻塞操作
        blocking_patterns = [
            (r'requests\.(get|post|put|delete)\s*\(', "性能问题：使用同步 requests 库，建议使用 aiohttp 或 httpx"),
            (r'time\.sleep\s*\(', "注意：同步阻塞等待，考虑使用 asyncio.sleep"),
            (r'with\s+open\s*\([^)]*\)', "注意：同步文件操作，考虑使用异步文件操作"),
            (r'json\.load\s*\([^)]*\)', "注意：同步 JSON 加载，考虑流式解析"),
        ]
        issues.extend(self._check_patterns(code, blocking_patterns, "blocking_operation", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 字符串拼接
        issues.extend(self._check_patterns(code, self.STRING_CONCAT_PATTERNS, "string_concatenation", {
            "severity": SeverityLevel.LOW,
        }))

        # 正则表达式问题
        issues.extend(self._check_patterns(code, self.REGEX_IN_LOOP_PATTERNS, "regex_in_loop", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 大数据处理
        issues.extend(self._check_patterns(code, self.LARGE_DATA_PATTERNS, "large_data_handling", {
            "severity": SeverityLevel.LOW,
        }))

        # 低效循环
        issues.extend(self._check_patterns(code, self.INEFFICIENT_LOOP_PATTERNS, "inefficient_loop", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 内存泄漏
        memory_patterns = [
            (r'@\s*lru_cache\s*\(', "注意：LRU 缓存可能占用大量内存，建议设置 maxsize"),
            (r'def\s+\w+\s*\([^)]*\):\s*\n\s+.*cache\s*=\s*\{', "可能的内存泄漏：自定义缓存未设置大小限制"),
        ]
        issues.extend(self._check_patterns(code, memory_patterns, "memory_leak", {
            "severity": SeverityLevel.LOW,
        }))

        return issues

    def _scan_javascript(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """JavaScript/TypeScript 特定性能扫描"""
        issues = []

        # N+1 查询检测
        issues.extend(self._check_patterns(code, self.N_PLUS_1_PATTERNS, "n_plus_1_query", {
            "severity": SeverityLevel.HIGH,
        }))

        # 内存泄漏
        memory_patterns = [
            (r'addEventListener\s*\([^,)]+,\s*\(\s*\)\s*=>\s*\{[^}]*\baddEventListener', "可能的内存泄漏：嵌套事件监听器"),
            (r'addEventListener\s*\([^,)]+,[^)]+\)', "注意：添加事件监听器，确保在适当时机移除"),
            (r'setInterval\s*\(', "可能的内存泄漏：setInterval 需要在组件卸载时清理"),
            (r'global\.\w+\s*=', "注意：全局变量可能导致内存泄漏"),
            (r'window\.\w+\s*=', "注意：window 对象属性赋值可能导致内存泄漏"),
        ]
        issues.extend(self._check_patterns(code, memory_patterns, "memory_leak", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 阻塞操作
        blocking_patterns = [
            (r'fetch\s*\([^)]*\)\.then\s*\(', "注意：使用 Promise，建议使用 async/await 配合"),
            (r'XMLHttpRequest\s*\(', "性能问题：使用 XMLHttpRequest，建议使用 fetch"),
            (r'await\s+fs\.readFileSync', "性能问题：使用同步文件读取，考虑使用 fs.promises"),
        ]
        issues.extend(self._check_patterns(code, blocking_patterns, "blocking_operation", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 低效循环
        issues.extend(self._check_patterns(code, self.INEFFICIENT_LOOP_PATTERNS, "inefficient_loop", {
            "severity": SeverityLevel.MEDIUM,
        }))

        # 字符串拼接
        issues.extend(self._check_patterns(code, self.STRING_CONCAT_PATTERNS, "string_concatenation", {
            "severity": SeverityLevel.LOW,
        }))

        return issues

    def _scan_java(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """Java 特定性能扫描"""
        issues = []

        # N+1 查询
        n_plus_1_patterns = [
            (r'for\s*\([^)]*\)\s*\{[^}]*\.getJdbcTemplate\(\)', "可能的 N+1 查询：循环中执行 JDBC 查询"),
            (r'for\s*\([^)]*\)\s*\{[^}]*entityManager\.find', "可能的 N+1 查询：循环中执行 JPA 查询"),
        ]
        issues.extend(self._check_patterns(code, n_plus_1_patterns, "n_plus_1_query", {
            "severity": SeverityLevel.HIGH,
        }))

        # 字符串拼接
        string_patterns = [
            (r'String\s+\w+\s*=\s*".*"\s*\+\s*".*"', "建议：使用 StringBuilder 进行字符串拼接"),
        ]
        issues.extend(self._check_patterns(code, string_patterns, "string_concatenation", {
            "severity": SeverityLevel.LOW,
        }))

        return issues

    def _scan_string_operations(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """扫描字符串操作性能问题"""
        issues = []

        # 检测大字符串拼接
        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            # 检测连续多个 + 拼接
            plus_count = line.count('+')
            if plus_count >= 3 and ('"' in line or "'" in line):
                issue = ReviewIssue(
                    severity=SeverityLevel.LOW,
                    category="performance",
                    title="建议优化字符串拼接",
                    description=f"检测到连续 {plus_count} 次字符串拼接操作，使用 f-string 或 join 方法可能更高效。",
                    line_start=i,
                    line_end=i,
                    code_snippet=line.strip(),
                    suggestion="Python: 使用 f-string 或 str.join()\n"
                             "JavaScript: 使用模板字符串或字符串数组 join()",
                    auto_fixable=False,
                    rule_id="PERF-STR-001",
                )
                issues.append(issue)

        return issues

    def _scan_regex_operations(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """扫描正则表达式性能问题"""
        issues = []

        # 检测未编译的正则重复使用
        if language.lower() in ["python", "py"]:
            # 检查是否有重复的 re.match/re.search 调用
            lines = code.splitlines()
            regex_calls = []
            for i, line in enumerate(lines, 1):
                if re.search(r're\.(match|search|findall|sub)\s*\(', line):
                    regex_calls.append((i, line))

            # 如果有多次调用但没有预编译，给出建议
            if len(regex_calls) >= 3:
                issue = ReviewIssue(
                    severity=SeverityLevel.INFO,
                    category="performance",
                    title="建议预编译正则表达式",
                    description=f"检测到 {len(regex_calls)} 处正则表达式调用，建议预编译以提高性能。",
                    line_start=regex_calls[0][0],
                    line_end=regex_calls[-1][0],
                    code_snippet="\n".join([l[1] for l in regex_calls[:5]]),
                    suggestion="预编译正则表达式：\n"
                              "pattern = re.compile(r'your_pattern')\n"
                              "pattern.match(text)",
                    auto_fixable=True,
                    rule_id="PERF-REGEX-001",
                )
                issues.append(issue)

        return issues

    def _check_patterns(
        self,
        code: str,
        patterns: List[Tuple[str, str]],
        category: str,
        defaults: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """检查代码中的模式匹配"""
        issues = []
        lines = code.splitlines()

        for pattern, description in patterns:
            try:
                regex = re.compile(pattern, re.MULTILINE)
            except re.error:
                logger.warning("无效的正则表达式: %s", pattern)
                continue

            matches = regex.finditer(code)
            for match in matches:
                line_num = code[:match.start()].count('\n') + 1
                line_content = lines[line_num - 1] if line_num <= len(lines) else ""

                issue = ReviewIssue(
                    severity=defaults.get("severity", SeverityLevel.MEDIUM),
                    category="performance",
                    title=f"性能问题: {description}",
                    description=self._generate_performance_description(
                        category, description, match.group()
                    ),
                    line_start=line_num,
                    line_end=line_num,
                    code_snippet=line_content.strip(),
                    suggestion=self._generate_performance_fix(category, match.group()),
                    auto_fixable=self._is_auto_fixable(category),
                    rule_id=f"PERF-{category.upper()[:4]}-001",
                )
                issues.append(issue)

        return issues

    def _generate_performance_description(
        self,
        category: str,
        description: str,
        match_text: str
    ) -> str:
        """生成性能问题的详细描述"""
        descriptions = {
            "n_plus_1_query": f"检测到 N+1 查询问题。在循环中执行数据库查询会导致大量数据库往返。\n"
                             f"匹配代码: {match_text[:50]}...\n"
                             f"建议使用批量查询或 JOIN 操作替代循环查询。",

            "memory_leak": f"检测到可能的内存泄漏模式。\n"
                          f"匹配代码: {match_text[:50]}...\n"
                          f"请确保对象在不再需要时被正确释放。",

            "inefficient_loop": f"检测到低效的循环模式。\n"
                               f"匹配代码: {match_text[:50]}...\n"
                               f"考虑优化算法复杂度或使用更高效的实现方式。",

            "blocking_operation": f"检测到阻塞操作。\n"
                                f"匹配代码: {match_text[:50]}...\n"
                                f"同步阻塞操作会影响系统并发能力，建议使用异步方式。",

            "string_concatenation": f"检测到低效的字符串拼接方式。\n"
                                   f"匹配代码: {match_text[:50]}...\n"
                                   f"使用 join() 或列表方式拼接更高效。",

            "large_data_handling": f"检测到大数据处理模式。\n"
                                 f"匹配代码: {match_text[:50]}...\n"
                                 f"请考虑使用流式处理或分批操作来降低内存压力。",

            "regex_in_loop": f"检测到循环中使用正则表达式。\n"
                            f"匹配代码: {match_text[:50]}...\n"
                            f"正则表达式应该预编译后再使用，避免重复编译开销。",
        }

        return descriptions.get(category, description)

    def _generate_performance_fix(self, category: str, match_text: str) -> str:
        """生成性能问题的修复建议"""
        fixes = {
            "n_plus_1_query": "优化方案：\n"
                            "1. 使用批量查询替代循环查询\n"
                            "2. 使用 JOIN 将多表查询合并\n"
                            "3. 使用 ORM 的 eager loading 功能\n"
                            "示例: session.query(User).options(joinedload(User.posts)).all()",

            "memory_leak": "优化方案：\n"
                          "1. 及时清理事件监听器\n"
                          "2. 使用弱引用存储对象\n"
                          "3. 设置合理的缓存大小限制\n"
                          "4. 使用对象池管理频繁创建的对象",

            "inefficient_loop": "优化方案：\n"
                               "1. 考虑使用列表推导式或内置函数\n"
                               "2. 优化算法复杂度\n"
                               "3. 使用生成器代替列表\n"
                               "4. 避免嵌套循环",

            "blocking_operation": "优化方案：\n"
                                "1. Python: 使用 asyncio 或 threading\n"
                                "2. JavaScript: 使用 async/await\n"
                                "3. Java: 使用 CompletableFuture\n"
                                "4. 使用消息队列解耦耗时操作",

            "string_concatenation": "优化方案：\n"
                                  "Python: 使用 f-string 或 str.join()\n"
                                  "parts = ['a', 'b', 'c']\n"
                                  "result = ''.join(parts)\n\n"
                                  "JavaScript: 使用模板字符串\n"
                                  "const result = `${a}${b}${c}`",

            "large_data_handling": "优化方案：\n"
                                 "1. 使用流式读取（readline）\n"
                                 "2. 分批处理数据\n"
                                 "3. 使用生成器逐步返回\n"
                                 "4. 考虑数据库游标查询",

            "regex_in_loop": "优化方案：\n"
                            "预编译正则表达式：\n"
                            "pattern = re.compile(r'your_pattern')\n"
                            "for text in texts:\n"
                            "    match = pattern.match(text)",
        }

        return fixes.get(category, "请根据具体情况进行性能优化。")

    def _is_auto_fixable(self, category: str) -> bool:
        """判断性能问题是否可自动修复"""
        auto_fixable_categories = {
            "string_concatenation",  # 某些字符串拼接可以自动转换
            "regex_in_loop",         # 正则预编译可以自动添加
        }
        return category in auto_fixable_categories
