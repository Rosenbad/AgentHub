"""
Claude Code CLI 适配器

通过 claude -p "prompt" 调用 Claude Code CLI。
"""
import json
import logging
from typing import Any, Dict, List, Optional

from app.adapters.cli_base import CLIAdapter

logger = logging.getLogger("agenthub.adapters.claude_code")


class ClaudeCodeAdapter(CLIAdapter):
    """Claude Code CLI 适配器。"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        if not self.cli_path:
            self.cli_path = "claude"

    def _messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        system = ""
        user_parts = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            elif m["role"] == "user":
                user_parts.append(m["content"])
            elif m["role"] == "assistant":
                user_parts.append("[助手回复]: {}".format(m["content"]))
        prompt = "\n\n".join(user_parts) if user_parts else "Hello"
        if system:
            prompt = "System: {}\n\nUser: {}".format(system, prompt)
        return prompt

    def _build_command(self, prompt: str, **kwargs) -> List[str]:
        cmd = [self.cli_path, "-p", prompt]
        # 尝试 JSON 输出格式，不支持时 CLI 会忽略
        cmd.extend(["--output-format", "json"])
        return cmd

    def _parse_output(self, stdout: str, stderr: str) -> str:
        if not stdout.strip():
            return "[Claude Code 无输出] {}".format(stderr) if stderr else "[无输出]"
        try:
            data = json.loads(stdout)
            return data.get("result", data.get("content", stdout.strip()))
        except json.JSONDecodeError:
            return stdout.strip()

    def _parse_stream_line(self, line: str) -> Optional[str]:
        if not line:
            return None
        try:
            data = json.loads(line)
            # Claude Code JSON 流格式
            if "delta" in data:
                return data["delta"]
            if "content" in data:
                return data["content"]
            if "result" in data:
                return data["result"]
            # type=content_block_delta 等
            if data.get("type") == "content_block_delta":
                return data.get("delta", {}).get("text", "")
            return None
        except json.JSONDecodeError:
            # 非 JSON 行，直接返回
            return line
