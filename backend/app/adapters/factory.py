"""
适配器工厂: 根据配置自动选择合适的适配器
"""
from typing import Dict, Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.adapters.base import BaseAdapter
from app.adapters.ollama import OllamaAdapter
from app.adapters.openai_compatible import OpenAICompatibleAdapter
from app.adapters.anthropic import AnthropicAdapter
from app.adapters.claude_code import ClaudeCodeAdapter
from app.adapters.codex import CodexAdapter


def create_adapter(config: Optional[Dict[str, Any]] = None) -> BaseAdapter:
    """
    根据配置自动创建适配器。

    判断逻辑:
    1. 如果 config 指定了 service_type，则按指定类型创建
    2. 如果 base_url 包含 localhost:11434 或 127.0.0.1:11434 → OllamaAdapter
    3. 其他情况 → OpenAICompatibleAdapter

    Args:
        config: 适配器配置，可为 None（使用全局 settings 默认值）

    Returns:
        BaseAdapter 实例
    """
    config = config or {}

    # 填充默认值（config 传入 > settings > 硬编码兜底）
    base_url = (
        config.get("base_url")
        or settings.llm_base_url
        or ""
    ).rstrip("/")

    model = (
        config.get("model")
        or settings.llm_model
        or "qwen3.5:9b"
    )

    api_key = (
        config.get("api_key")
        or settings.llm_api_key
        or ""
    )

    adapter_config = {
        "model": model,
        "base_url": base_url,
        "api_key": api_key,
        "temperature": config.get("temperature", 0.7),
        "max_tokens": config.get("max_tokens", 8192),
        "timeout": config.get("timeout", 300),
        "cli_path": config.get("cli_path", ""),
        "working_dir": config.get("working_dir", ""),
        "env_vars": config.get("env_vars", {}),
    }

    # 按 service_type 强制选择
    service_type = config.get("service_type", "")
    if service_type == "ollama":
        if not base_url:
            adapter_config["base_url"] = "http://localhost:11434"
        return OllamaAdapter(adapter_config)
    elif service_type == "openai_compatible":
        return OpenAICompatibleAdapter(adapter_config)
    elif service_type == "anthropic":
        return AnthropicAdapter(adapter_config)
    elif service_type == "claude_code":
        return ClaudeCodeAdapter(adapter_config)
    elif service_type == "codex":
        return CodexAdapter(adapter_config)

    # 自动检测
    is_ollama = "localhost:11434" in base_url or "127.0.0.1:11434" in base_url
    is_anthropic = "anthropic" in base_url.lower()

    if is_anthropic:
        return AnthropicAdapter(adapter_config)
    if is_ollama or not base_url:
        if not base_url:
            adapter_config["base_url"] = "http://localhost:11434"
        return OllamaAdapter(adapter_config)

    return OpenAICompatibleAdapter(adapter_config)


async def create_adapter_from_db(agent_type: str, db: AsyncSession) -> BaseAdapter:
    """
    从数据库加载 Agent 的模型服务绑定，创建适配器。
    如果没有绑定，回退到全局默认配置。
    """
    from app.models.model_service import AgentModelBinding, ModelService

    result = await db.execute(
        select(AgentModelBinding).where(AgentModelBinding.agent_type == agent_type)
    )
    binding = result.scalar_one_or_none()

    if binding is None:
        return create_adapter()

    svc_result = await db.execute(select(ModelService).where(ModelService.id == binding.model_service_id))
    service = svc_result.scalar_one_or_none()
    if service is None:
        return create_adapter()

    config = {
        "service_type": service.service_type,
        "base_url": service.base_url,
        "api_key": service.api_key or "",
        "model": binding.override_model or service.default_model,
    }
    if binding.override_temperature is not None:
        config["temperature"] = binding.override_temperature
    if binding.override_max_tokens is not None:
        config["max_tokens"] = binding.override_max_tokens

    return create_adapter(config)