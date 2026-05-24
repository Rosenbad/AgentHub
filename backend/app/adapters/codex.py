"""
OpenAI Codex CLI 适配器

通过 codex CLI 调用 OpenAI Codex 模型。
"""
import json
import logging
from typing import Any, Dict, List, Optional

from app.adapters.cli_base import CLIAdapter

logger = logging.getLogger("agenthub.adapters.codex")


class CodexAdapter(CLIAdapter):
    """OpenAI Codex CLI 适配器。"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        if not self.cli_path:
            self.cli_path = "codex"

    def _messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        system = ""
        user_parts = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            elif m["role"] == "user":
                user_parts.append(m["content"])
            elif m["role"] == "assistant":
                user_parts.append("[Assistant]: {}".format(m["content"]))
        prompt = "\n\n".join(user_parts) if user_parts else "Hello"
        if system:
            prompt = "System: {}\n\nUser: {}".format(system, prompt)
        return prompt

    def _build_command(self, prompt: str, **kwargs) -> List[str]:
        cmd = [self.cli_path, "--prompt", prompt, "--quiet"]
        if self.model:
            cmd.extend(["--model", self.model])
        return cmd

    def _build_env(self) -> Dict[str, str]:
        env = super()._build_env()
        if self.api_key:
            env["OPENAI_API_KEY"] = self.api_key
        return env

    def _parse_output(self, stdout: str, stderr: str) -> str:
        if not stdout.strip():
            return "[Codex 无输出] {}".format(stderr) if stderr else "[无输出]"
        try:
            data = json.loads(stdout)
            return data.get("output", data.get("result", stdout.strip()))
        except json.JSONDecodeError:
            return stdout.strip()

    def _parse_stream_line(self, line: str) -> Optional[str]:
        if not line:
            return None
        try:
            data = json.loads(line)
            if "output" in data:
                return data["output"]
            if "delta" in data:
                return data["delta"]
            if "result" in data:
                return data["result"]
            return None
        except json.JSONDecodeError:
            return line
