"""
Adapter Layer: 统一适配器抽象层

将 LLM 调用逻辑从 Agent 中剥离，支持:
- Ollama (本地)
- OpenAI-compatible API (DeepSeek / 通义千问 / 任何 OpenAI 兼容接口)
- Claude Code CLI
- Codex CLI

用法:
    from app.adapters import create_adapter

    adapter = create_adapter({"model": "qwen3.5:9b"})
    reply = await adapter.chat([{"role": "user", "content": "你好"}])
"""

from app.adapters.base import BaseAdapter
from app.adapters.ollama import OllamaAdapter
from app.adapters.openai_compatible import OpenAICompatibleAdapter
from app.adapters.anthropic import AnthropicAdapter
from app.adapters.cli_base import CLIAdapter
from app.adapters.claude_code import ClaudeCodeAdapter
from app.adapters.codex import CodexAdapter
from app.adapters.factory import create_adapter

__all__ = [
    "BaseAdapter",
    "OllamaAdapter",
    "OpenAICompatibleAdapter",
    "AnthropicAdapter",
    "CLIAdapter",
    "ClaudeCodeAdapter",
    "CodexAdapter",
    "create_adapter",
]