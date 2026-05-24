"""
系统 Agent 扫描器

扫描系统中已安装的 AI 工具，如 Claude Code、Codex、Ollama 等。
"""
import os
import shutil
import subprocess
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger("agenthub.scanner")


class SystemAgentScanner:
    """扫描系统中可用的 AI Agent"""

    def __init__(self):
        self.scanned_agents: List[Dict[str, Any]] = []

    def scan_all(self) -> List[Dict[str, Any]]:
        """扫描所有可用的 AI Agent"""
        self.scanned_agents = []

        # 扫描 Claude Code
        claude = self._scan_claude_code()
        if claude:
            self.scanned_agents.append(claude)

        # 扫描 Codex
        codex = self._scan_codex()
        if codex:
            self.scanned_agents.append(codex)

        # 扫描 Ollama
        ollama = self._scan_ollama()
        if ollama:
            self.scanned_agents.append(ollama)

        # 扫描其他常见 AI 工具
        other_tools = self._scan_other_tools()
        self.scanned_agents.extend(other_tools)

        return self.scanned_agents

    def _scan_claude_code(self) -> Optional[Dict[str, Any]]:
        """扫描 Claude Code"""
        # 检查常见路径
        claude_paths = [
            os.path.expanduser("~/.claude/bin/claude"),
            "/usr/local/bin/claude",
            "/usr/bin/claude",
        ]

        # 检查 PATH
        claude_in_path = shutil.which("claude")
        if claude_in_path:
            claude_paths.insert(0, claude_in_path)

        for path in claude_paths:
            if os.path.exists(path):
                try:
                    # 获取版本
                    result = subprocess.run(
                        [path, "--version"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    version = result.stdout.strip() if result.returncode == 0 else "unknown"

                    return {
                        "id": "claude-code",
                        "name": "Claude Code",
                        "type": "cli",
                        "path": path,
                        "version": version,
                        "status": "available",
                        "description": "Anthropic 的 Claude Code CLI 工具",
                        "capabilities": ["code", "chat", "analysis"],
                    }
                except (subprocess.TimeoutExpired, Exception) as e:
                    logger.debug("Failed to get Claude Code version: %s", e)
                    return {
                        "id": "claude-code",
                        "name": "Claude Code",
                        "type": "cli",
                        "path": path,
                        "version": "unknown",
                        "status": "available",
                        "description": "Anthropic 的 Claude Code CLI 工具",
                        "capabilities": ["code", "chat", "analysis"],
                    }

        return None

    def _scan_codex(self) -> Optional[Dict[str, Any]]:
        """扫描 Codex (OpenAI)"""
        codex_paths = [
            os.path.expanduser("~/.codex/bin/codex"),
            "/usr/local/bin/codex",
        ]

        codex_in_path = shutil.which("codex")
        if codex_in_path:
            codex_paths.insert(0, codex_in_path)

        for path in codex_paths:
            if os.path.exists(path):
                try:
                    result = subprocess.run(
                        [path, "--version"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    version = result.stdout.strip() if result.returncode == 0 else "unknown"

                    return {
                        "id": "codex",
                        "name": "Codex",
                        "type": "cli",
                        "path": path,
                        "version": version,
                        "status": "available",
                        "description": "OpenAI 的 Codex CLI 工具",
                        "capabilities": ["code", "chat"],
                    }
                except (subprocess.TimeoutExpired, Exception):
                    return {
                        "id": "codex",
                        "name": "Codex",
                        "type": "cli",
                        "path": path,
                        "version": "unknown",
                        "status": "available",
                        "description": "OpenAI 的 Codex CLI 工具",
                        "capabilities": ["code", "chat"],
                    }

        return None

    def _scan_ollama(self) -> Optional[Dict[str, Any]]:
        """扫描 Ollama"""
        ollama_in_path = shutil.which("ollama")

        if ollama_in_path:
            try:
                # 获取模型列表
                result = subprocess.run(
                    ["ollama", "list"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                models = []
                if result.returncode == 0:
                    for line in result.stdout.strip().split("\n")[1:]:  # 跳过标题行
                        if line.strip():
                            parts = line.split()
                            if parts:
                                models.append(parts[0])

                return {
                    "id": "ollama",
                    "name": "Ollama",
                    "type": "service",
                    "path": ollama_in_path,
                    "version": "installed",
                    "status": "available",
                    "description": "本地 LLM 服务",
                    "capabilities": ["chat", "code", "analysis"],
                    "models": models,
                }
            except (subprocess.TimeoutExpired, Exception):
                return {
                    "id": "ollama",
                    "name": "Ollama",
                    "type": "service",
                    "path": ollama_in_path,
                    "version": "installed",
                    "status": "available",
                    "description": "本地 LLM 服务",
                    "capabilities": ["chat", "code", "analysis"],
                    "models": [],
                }

        return None

    def _scan_other_tools(self) -> List[Dict[str, Any]]:
        """扫描其他常见 AI 工具"""
        tools = []

        # 检查 Node.js/npm 全局包
        npm_global_tools = [
            ("@anthropic-ai/claude-code", "Claude Code (npm)", "cli"),
            ("@openai/codex", "Codex (npm)", "cli"),
        ]

        npm_path = shutil.which("npm")
        if npm_path:
            try:
                result = subprocess.run(
                    ["npm", "list", "-g", "--depth=0"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    for pkg_id, name, tool_type in npm_global_tools:
                        if pkg_id in result.stdout:
                            tools.append({
                                "id": pkg_id.split("/")[-1],
                                "name": name,
                                "type": tool_type,
                                "path": npm_path,
                                "version": "installed",
                                "status": "available",
                                "description": f"通过 npm 安装的 {name}",
                                "capabilities": ["code", "chat"],
                            })
            except (subprocess.TimeoutExpired, Exception):
                pass

        # 检查 pip 全局包
        pip_global_tools = [
            ("crewai", "CrewAI", "framework"),
            ("langchain", "LangChain", "framework"),
            ("autogen", "AutoGen", "framework"),
        ]

        pip_path = shutil.which("pip") or shutil.which("pip3")
        if pip_path:
            try:
                result = subprocess.run(
                    [pip_path, "list"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    for pkg_id, name, tool_type in pip_global_tools:
                        if pkg_id in result.stdout.lower():
                            tools.append({
                                "id": pkg_id,
                                "name": name,
                                "type": tool_type,
                                "path": pip_path,
                                "version": "installed",
                                "status": "available",
                                "description": f"通过 pip 安装的 {name}",
                                "capabilities": ["orchestration", "agent"],
                            })
            except (subprocess.TimeoutExpired, Exception):
                pass

        return tools


# 全局单例
_scanner: Optional[SystemAgentScanner] = None


def get_scanner() -> SystemAgentScanner:
    """获取全局扫描器单例"""
    global _scanner
    if _scanner is None:
        _scanner = SystemAgentScanner()
    return _scanner


def scan_system_agents() -> List[Dict[str, Any]]:
    """扫描系统中可用的 AI Agent"""
    return get_scanner().scan_all()
