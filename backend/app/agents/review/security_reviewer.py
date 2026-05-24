"""
安全审查 Agent

基于 OWASP Top 10 和常见安全漏洞模式进行代码审查。
支持检测：SQL 注入、XSS、CSRF、认证绕过、敏感数据泄露等安全问题。
"""

import re
import logging
from typing import Dict, List, Any, Tuple, Optional

from app.agents.review.base_reviewer import BaseReviewer, CodeLocation
from app.agents.review.severity import SeverityLevel, ReviewIssue

logger = logging.getLogger("agenthub.agents.review.security")


class SecurityReviewer(BaseReviewer):
    """
    安全审查 Agent

    检查常见的安全漏洞，包括但不限于：
    - SQL 注入
    - 跨站脚本 (XSS)
    - 跨站请求伪造 (CSRF)
    - 认证/授权绕过
    - 敏感数据泄露
    - 不安全的直接对象引用 (IDOR)
    - 服务器端请求伪造 (SSRF)
    - 远程代码执行 (RCE)
    """

    name = "SecurityReviewer"
    focus_areas = [
        "sql_injection",
        "xss",
        "csrf",
        "auth_bypass",
        "sensitive_data_exposure",
        "idor",
        "ssrf",
        "rce",
        "path_traversal",
        "deserialization",
        "crypto_weak",
    ]

    # OWASP Top 10 2021 分类
    OWASP_CATEGORIES = {
        "A01": "Broken Access Control",
        "A02": "Cryptographic Failures",
        "A03": "Injection",
        "A04": "Insecure Design",
        "A05": "Security Misconfiguration",
        "A06": "Vulnerable Components",
        "A07": "Authentication Failures",
        "A08": "Software and Data Integrity Failures",
        "A09": "Security Logging Failures",
        "A10": "Server-Side Request Forgery",
    }

    # SQL 注入检测模式
    SQL_INJECTION_PATTERNS = [
        # 字符串拼接 SQL
        (r'execute\s*\(\s*f["\'].*\{.*\}.*', "可能的 SQL 注入：f-string 中包含变量"),
        (r'execute\s*\(\s*["\'].*%s.*["\'].*%.*\)', "可能的 SQL 注入：使用 % 格式化拼接 SQL"),
        (r'execute\s*\(\s*["\'].*\+.*["\'].*\)', "可能的 SQL 注入：使用 + 号拼接 SQL"),
        # cursor.execute 直接执行
        (r'cursor\.execute\s*\(\s*f["\'].*\{', "可能的 SQL 注入：cursor.execute 中使用 f-string"),
        (r'cursor\.execute\s*\(\s*["\'].*\%.*\%', "可能的 SQL 注入：cursor.execute 使用 % 格式化"),
        (r'cursor\.execute\s*\(\s*["\'].*\+.*\)', "可能的 SQL 注入：cursor.execute 使用 + 拼接"),
        # raw SQL without parameterized query
        (r'select\s+.*from\s+.*\+', "可能的 SQL 注入：SELECT 语句中使用 + 拼接"),
        (r'insert\s+into\s+.*\+', "可能的 SQL 注入：INSERT 语句中使用 + 拼接"),
        (r'update\s+.*set\s+.*\+', "可能的 SQL 注入：UPDATE 语句中使用 + 拼接"),
        (r'delete\s+from\s+.*\+', "可能的 SQL 注入：DELETE 语句中使用 + 拼接"),
    ]

    # XSS 检测模式
    XSS_PATTERNS = [
        # 直接输出用户输入
        (r'render_template\s*\([^)]*\|safe', "可能的 XSS：模板使用 safe 过滤器"),
        (r'<iframe\s+src\s*=\s*["\']?\s*\{', "可能的 XSS：iframe src 动态拼接"),
        (r'innerHTML\s*=', "可能的 XSS：使用 innerHTML 直接赋值"),
        (r'outerHTML\s*=', "可能的 XSS：使用 outerHTML 直接赋值"),
        (r'document\.write\s*\(', "可能的 XSS：使用 document.write"),
        (r'\.html\s*\(\s*\w+\s*\)', "可能的 XSS：jQuery html() 传入变量"),
        (r'react.*dangerouslySetInnerHTML', "可能的 XSS：React dangerouslySetInnerHTML"),
        # 缺少转义
        (r'response\.write\s*\([^)]*\+', "可能的 XSS：response.write 拼接字符串"),
        (r'echo\s+<?php\s+[^>]*\$_', "可能的 XSS：PHP 直接输出用户输入"),
        (r'<%=\s*[^>]*%>.*without.*escape', "可能的 XSS：EJS 未转义输出"),
    ]

    # 认证绕过模式
    AUTH_BYPASS_PATTERNS = [
        # 硬编码凭证
        (r'password\s*=\s*["\'][^"\']{8,}["\']', "可能的硬编码密码"),
        (r'api[_-]?key\s*=\s*["\'][^"\']+["\']', "可能的硬编码 API Key"),
        (r'secret\s*=\s*["\'][^"\']+["\']', "可能的硬编码密钥"),
        (r'token\s*=\s*["\'][^"\']{20,}["\']', "可能的硬编码 Token"),
        # 弱认证
        (r'if\s*\(\s*user\s*==\s*["\']admin["\']', "可能的弱认证：硬编码管理员检查"),
        (r'\.check\(["\']password["\']\s*==\s*["\']', "可能的弱认证：密码明文比较"),
        # 缺失权限检查
        (r'@app\.route\s*\([^)]*\)\s*(?!\s*@login_required)', "可能的缺失登录验证"),
        (r'async\s+def\s+\w+\s*\([^)]*\):\s*(?!\s*.*require.*auth)', "可能的缺失认证检查"),
    ]

    # 敏感数据泄露模式
    SENSITIVE_DATA_PATTERNS = [
        # 日志记录敏感信息
        (r'print\s*\([^)]*password', "可能的敏感数据泄露：日志中记录密码"),
        (r'print\s*\([^)]*token', "可能的敏感数据泄露：日志中记录 Token"),
        (r'print\s*\([^)]*secret', "可能的敏感数据泄露：日志中记录密钥"),
        (r'print\s*\([^)]*key', "可能的敏感数据泄露：日志中记录密钥"),
        (r'logging\.\w+\s*\([^)]*password', "可能的敏感数据泄露：日志中记录密码"),
        (r'logging\.\w+\s*\([^)]*token', "可能的敏感数据泄露：日志中记录 Token"),
        # 调试模式泄露
        (r'debug\s*=\s*True', "可能的敏感数据泄露：调试模式开启"),
        (r'DEBUG\s*=\s*True', "可能的敏感数据泄露：调试模式开启"),
        # 错误信息泄露
        (r'except.*:.*raise.*traceback', "可能的敏感数据泄露：异常中暴露堆栈"),
        (r'traceback\.print_exc\s*\(\s*\)', "可能的敏感数据泄露：打印完整堆栈跟踪"),
    ]

    # 路径遍历模式
    PATH_TRAVERSAL_PATTERNS = [
        (r'open\s*\([^)]*\+.*path', "可能的路径遍历：动态拼接文件路径"),
        (r'os\.path\.join\s*\([^)]*\+', "可能的路径遍历：动态拼接路径"),
        (r'read\s*\([^)]*request\.', "可能的路径遍历：用户输入作为文件路径"),
        (r'send_file\s*\([^)]*request\.', "可能的路径遍历：用户输入作为文件路径"),
    ]

    # 不安全反序列化模式
    DESERIALIZATION_PATTERNS = [
        (r'pickle\.loads?\s*\(', "不安全的反序列化：使用 pickle"),
        (r'yaml\.load\s*\([^)]*(?!Loader=', "不安全的反序列化：YAML 未使用安全 Loader"),
        (r'marshal\.loads?\s*\(', "不安全的反序列化：使用 marshal"),
        (r'unserialize\s*\([^)]*\$_', "可能的 PHP 不安全反序列化"),
    ]

    # SSRF 模式
    SSRF_PATTERNS = [
        (r'requests\.(get|post)\s*\([^)]*url\s*=', "可能的 SSRF：用户输入作为请求 URL"),
        (r'urllib\.(request\.)?urlopen\s*\([^)]*url\s*=', "可能的 SSRF：用户输入作为请求 URL"),
        (r'fetch\s*\([^)]*url\s*:', "可能的 SSRF：用户输入作为 fetch URL"),
    ]

    # 命令注入模式
    COMMAND_INJECTION_PATTERNS = [
        (r'os\.system\s*\([^)]*\+', "可能的命令注入：os.system 拼接命令"),
        (r'subprocess\.(call|run|Popen)\s*\([^)]*shell\s*=\s*True', "可能的命令注入：subprocess shell=True"),
        (r'os\.popen\s*\([^)]*\+', "可能的命令注入：os.popen 拼接命令"),
        (r'exec\s*\([^)]*\+', "可能的代码注入：exec 拼接代码"),
        (r'eval\s*\([^)]*\+', "可能的代码注入：eval 拼接表达式"),
        (r'child_process\.exec\s*\(', "可能的命令注入：Node.js child_process.exec"),
    ]

    # 加密相关弱算法
    CRYPTO_WEAK_PATTERNS = [
        (r'hashlib\.md5\s*\(', "弱加密：使用 MD5 哈希算法"),
        (r'hashlib\.sha1\s*\(', "弱加密：使用 SHA-1 哈希算法"),
        (r'DES\.new\s*\(', "弱加密：使用 DES 加密算法"),
        (r'RC4\.new\s*\(', "弱加密：使用 RC4 加密算法"),
    ]

    # 规则到 CWE 的映射
    CWE_MAPPING = {
        "sql_injection": "CWE-89",
        "xss": "CWE-79",
        "csrf": "CWE-352",
        "auth_bypass": "CWE-287",
        "sensitive_data": "CWE-200",
        "idor": "CWE-639",
        "ssrf": "CWE-918",
        "rce": "CWE-94",
        "path_traversal": "CWE-22",
        "deserialization": "CWE-502",
        "command_injection": "CWE-78",
        "crypto_weak": "CWE-327",
    }

    def _scan(
        self,
        code: str,
        language: str,
        context: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """
        执行安全扫描

        Args:
            code: 待审查的代码
            language: 编程语言
            context: 上下文信息

        Returns:
            发现的安全问题列表
        """
        issues = []

        # 根据语言选择扫描规则
        if language.lower() in ["python", "py"]:
            issues.extend(self._scan_python(code, context))
        elif language.lower() in ["javascript", "typescript", "js", "ts", "jsx", "tsx"]:
            issues.extend(self._scan_javascript(code, context))
        elif language.lower() in ["java"]:
            issues.extend(self._scan_java(code, context))
        elif language.lower() in ["php"]:
            issues.extend(self._scan_php(code, context))

        # 通用安全扫描（适用于所有语言）
        issues.extend(self._scan_sensitive_data(code, context))
        issues.extend(self._scan_command_injection(code, context))

        return issues

    def _scan_python(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """Python 特定的安全扫描"""
        issues = []

        # SQL 注入检测
        issues.extend(self._check_patterns(code, self.SQL_INJECTION_PATTERNS, "sql_injection", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        # 反序列化漏洞
        issues.extend(self._check_patterns(code, self.DESERIALIZATION_PATTERNS, "deserialization", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        # 路径遍历
        issues.extend(self._check_patterns(code, self.PATH_TRAVERSAL_PATTERNS, "path_traversal", {
            "severity": SeverityLevel.HIGH,
            "owasp_category": "A01: Broken Access Control",
        }))

        # 硬编码凭证
        issues.extend(self._check_patterns(code, self.AUTH_BYPASS_PATTERNS, "auth_bypass", {
            "severity": SeverityLevel.HIGH,
            "owasp_category": "A07: Authentication Failures",
        }))

        # 弱加密
        issues.extend(self._check_patterns(code, self.CRYPTO_WEAK_PATTERNS, "crypto_weak", {
            "severity": SeverityLevel.MEDIUM,
            "owasp_category": "A02: Cryptographic Failures",
        }))

        return issues

    def _scan_javascript(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """JavaScript/TypeScript 特定的安全扫描"""
        issues = []

        # XSS 检测
        issues.extend(self._check_patterns(code, self.XSS_PATTERNS, "xss", {
            "severity": SeverityLevel.HIGH,
            "owasp_category": "A03: Injection",
        }))

        # SSRF 检测
        issues.extend(self._check_patterns(code, self.SSRF_PATTERNS, "ssrf", {
            "severity": SeverityLevel.HIGH,
            "owasp_category": "A10: Server-Side Request Forgery",
        }))

        # 命令注入
        issues.extend(self._check_patterns(code, self.COMMAND_INJECTION_PATTERNS, "command_injection", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        # 反序列化
        issues.extend(self._check_patterns(code, self.DESERIALIZATION_PATTERNS, "deserialization", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        return issues

    def _scan_java(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """Java 特定的安全扫描"""
        issues = []

        # SQL 注入
        sql_patterns = [
            (r'Statement\s*\.\s*execute\s*\([^)]*\+', "可能的 SQL 注入：Statement.execute 拼接 SQL"),
            (r'String\s+\w+\s*=\s*"[^"]*\+[^"]*\+[^"]*"', "可能的 SQL 注入：字符串拼接"),
        ]
        issues.extend(self._check_patterns(code, sql_patterns, "sql_injection", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        # 反序列化
        deser_patterns = [
            (r'ObjectInputStream\s*\(', "不安全的反序列化：ObjectInputStream"),
            (r'XMLDecoder\s*\(', "不安全的反序列化：XMLDecoder"),
        ]
        issues.extend(self._check_patterns(code, deser_patterns, "deserialization", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        return issues

    def _scan_php(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """PHP 特定的安全扫描"""
        issues = []

        # SQL 注入
        sql_patterns = [
            (r'mysqli_query\s*\([^)]*\.\s*\)', "可能的 SQL 注入：字符串拼接 SQL"),
            (r'PDO::query\s*\([^)]*\.\s*\)', "可能的 SQL 注入：PDO query 拼接 SQL"),
        ]
        issues.extend(self._check_patterns(code, sql_patterns, "sql_injection", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        # XSS
        xss_patterns = [
            (r'echo\s+\$_', "可能的 XSS：直接输出用户输入"),
            (r'print\s+\$_', "可能的 XSS：直接打印用户输入"),
        ]
        issues.extend(self._check_patterns(code, xss_patterns, "xss", {
            "severity": SeverityLevel.HIGH,
            "owasp_category": "A03: Injection",
        }))

        return issues

    def _scan_sensitive_data(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """检测敏感数据泄露"""
        issues = []

        # 日志记录敏感信息
        log_patterns = [
            (r'console\.log\s*\([^)]*(?:password|passwd|pwd|secret|token|key|api_key)', "敏感数据泄露：日志中记录敏感信息"),
            (r'logger\.\w+\s*\([^)]*(?:password|passwd|pwd|secret|token|key|api_key)', "敏感数据泄露：日志中记录敏感信息"),
            (r'log\.\w+\s*\([^)]*(?:password|passwd|pwd|secret|token|key|api_key)', "敏感数据泄露：日志中记录敏感信息"),
            (r'System\.out\.print.*(?:password|token|secret)', "敏感数据泄露：标准输出记录敏感信息"),
        ]
        issues.extend(self._check_patterns(code, log_patterns, "sensitive_data", {
            "severity": SeverityLevel.MEDIUM,
            "owasp_category": "A02: Cryptographic Failures",
        }))

        return issues

    def _scan_command_injection(self, code: str, context: Dict[str, Any]) -> List[ReviewIssue]:
        """检测命令注入漏洞"""
        issues = []

        issues.extend(self._check_patterns(code, self.COMMAND_INJECTION_PATTERNS, "command_injection", {
            "severity": SeverityLevel.CRITICAL,
            "owasp_category": "A03: Injection",
        }))

        return issues

    def _check_patterns(
        self,
        code: str,
        patterns: List[Tuple[str, str]],
        category: str,
        defaults: Dict[str, Any]
    ) -> List[ReviewIssue]:
        """
        检查代码中的模式匹配

        Args:
            code: 代码内容
            patterns: 模式列表 [(正则, 描述), ...]
            category: 问题分类
            defaults: 默认属性

        Returns:
            发现的问题列表
        """
        issues = []
        lines = code.splitlines()

        for pattern, description in patterns:
            try:
                regex = re.compile(pattern, re.IGNORECASE)
            except re.error:
                logger.warning("无效的正则表达式: %s", pattern)
                continue

            for line_num, line in enumerate(lines, 1):
                matches = regex.finditer(line)
                for match in matches:
                    severity = defaults.get("severity", SeverityLevel.MEDIUM)
                    cwe_id = self.CWE_MAPPING.get(category, "")
                    owasp = defaults.get("owasp_category", "")

                    # 根据具体问题调整严重级别
                    severity = self._adjust_severity(severity, category, match.group(), line)

                    issue = ReviewIssue(
                        severity=severity,
                        category="security",
                        title=f"安全漏洞: {description}",
                        description=self._generate_security_description(
                            category, description, match.group(), line
                        ),
                        line_start=line_num,
                        line_end=line_num,
                        code_snippet=line.strip(),
                        suggestion=self._generate_security_fix(category, match.group()),
                        auto_fixable=self._is_auto_fixable(category),
                        rule_id=f"SEC-{category.upper()[:4]}-001",
                        cwe_id=cwe_id,
                        owasp_category=owasp,
                    )
                    issues.append(issue)

        return issues

    def _adjust_severity(
        self,
        base_severity: SeverityLevel,
        category: str,
        match_text: str,
        line: str
    ) -> SeverityLevel:
        """
        根据上下文调整严重级别

        Args:
            base_severity: 基础严重级别
            category: 问题分类
            match_text: 匹配的文本
            line: 完整行内容

        Returns:
            调整后的严重级别
        """
        match_lower = match_text.lower()
        line_lower = line.lower()

        # 如果在注释中出现，降低严重级别
        if '#' in line[:line.index(match_text) if match_text in line else len(line)]:
            if category in ["sql_injection", "xss", "command_injection"]:
                return SeverityLevel.INFO

        # 如果有参数化查询标记，降低严重级别
        if 'param' in line_lower or 'bind' in line_lower:
            return SeverityLevel.LOW

        # 硬编码密码在测试代码中可以降低
        if 'test' in line_lower or 'mock' in line_lower:
            if category == "auth_bypass" and 'password' in match_lower:
                return SeverityLevel.LOW

        return base_severity

    def _generate_security_description(
        self,
        category: str,
        description: str,
        match_text: str,
        line: str
    ) -> str:
        """生成安全问题的详细描述"""
        descriptions = {
            "sql_injection": f"检测到可能的 SQL 注入漏洞。拼接的 SQL 语句可能导致数据库被攻击者控制。\n"
                            f"匹配代码: {match_text}\n"
                            f"建议使用参数化查询或 ORM 来避免注入风险。",

            "xss": f"检测到可能的跨站脚本 (XSS) 漏洞。用户输入可能被当作 HTML/JS 执行。\n"
                  f"匹配代码: {match_text}\n"
                  f"建议对用户输入进行适当的转义或使用安全框架的输出编码功能。",

            "command_injection": f"检测到可能的命令注入漏洞。用户输入可能被拼接到系统命令中执行。\n"
                               f"匹配代码: {match_text}\n"
                               f"这是一个严重的安全漏洞，可能导致服务器被完全控制。",

            "auth_bypass": f"检测到可能的认证绕过问题。\n"
                          f"匹配代码: {match_text}\n"
                          f"硬编码凭证是严重的安全风险，请使用安全的认证机制。",

            "sensitive_data": f"检测到可能的敏感数据泄露。敏感信息不应被记录到日志中。\n"
                            f"匹配代码: {match_text}\n"
                            f"请确保日志中不包含密码、Token、密钥等敏感信息。",

            "deserialization": f"检测到不安全的反序列化操作。\n"
                              f"匹配代码: {match_text}\n"
                              f"不安全的反序列化可能导致远程代码执行。",

            "path_traversal": f"检测到可能的路径遍历漏洞。\n"
                            f"匹配代码: {match_text}\n"
                            f"用户输入作为文件路径可能导致目录遍历攻击。",

            "ssrf": f"检测到可能的服务器端请求伪造 (SSRF) 漏洞。\n"
                   f"匹配代码: {match_text}\n"
                   f"攻击者可能利用此漏洞访问内部系统。",

            "crypto_weak": f"检测到弱加密算法的使用。\n"
                         f"匹配代码: {match_text}\n"
                         f"建议使用更安全的加密算法，如 SHA-256、AES 等。",
        }

        return descriptions.get(category, description)

    def _generate_security_fix(self, category: str, match_text: str) -> str:
        """生成安全问题的修复建议"""
        fixes = {
            "sql_injection": "使用参数化查询替代字符串拼接。\n"
                           f"示例: cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))",

            "xss": "对用户输入进行 HTML 转义，或使用框架的安全输出函数。\n"
                  "Python: 使用 markupsafe 或 jinja2 的自动转义\n"
                  "JavaScript: 使用 textContent 而非 innerHTML",

            "command_injection": "避免使用 shell=True，或使用 shlex.quote() 转义用户输入。\n"
                               "推荐使用 subprocess.run([...]) 列表参数形式。",

            "auth_bypass": "使用环境变量或安全的密钥管理服务存储凭证。\n"
                          "不要将敏感信息硬编码在源代码中。",

            "sensitive_data": "使用专门的日志库配置敏感字段过滤。\n"
                            "Python: 使用 logging 的 filter 功能\n"
                            "JavaScript: 使用 winston 或 pino 的掩码功能",

            "deserialization": "使用安全的序列化格式，如 JSON。\n"
                             "如果必须使用 pickle，确保数据来源可信。",

            "path_traversal": "对用户输入的路径进行验证和规范化。\n"
                            f"使用 os.path.realpath() 和白名单验证。",

            "ssrf": "对用户输入的 URL 进行验证，使用 URL 白名单。\n"
                   "禁止访问内网 IP 地址段。",

            "crypto_weak": "使用更安全的加密算法：\n"
                          "哈希: SHA-256 或更强的算法\n"
                          "加密: AES-256-GCM\n"
                          "Python: hashlib.sha256, cryptography 库",
        }

        return fixes.get(category, "请根据具体情况进行修复。")

    def _is_auto_fixable(self, category: str) -> bool:
        """判断安全问题是否可自动修复"""
        auto_fixable_categories = {
            "sensitive_data",  # 日志中的敏感信息可以自动脱敏
            "crypto_weak",     # 某些弱加密可以自动升级
        }
        return category in auto_fixable_categories
