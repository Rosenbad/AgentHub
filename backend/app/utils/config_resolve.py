"""
统一的 Agent 配置解析逻辑。

优先级: override_cfg > AgentModelBinding > 有 API Key 的 ModelService > 第一个 ModelService > 全局默认
"""
import logging
from typing import Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_service import AgentModelBinding, ModelService
from app.config import settings

logger = logging.getLogger("agenthub.config_resolve")


async def resolve_agent_config(
    agent_type: str,
    db: AsyncSession,
    override_cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    从数据库解析指定 agent 的 LLM 配置。

    Args:
        agent_type: Agent 类型标识（如 "llm", "code", "research"）
        db: 数据库会话
        override_cfg: 外部覆盖配置（如 session 级配置），优先级最高

    Returns:
        合并后的配置字典，包含 service_type, base_url, api_key, model 等字段
    """
    cfg = override_cfg or {}

    # 如果外部配置已完整，直接用
    if cfg.get("base_url") and cfg.get("model"):
        return cfg

    try:
        # 0. 如果 session 指定了 model_service_id，直接查该服务
        if cfg.get("model_service_id"):
            svc_result = await db.execute(
                select(ModelService).where(ModelService.id == cfg["model_service_id"])
            )
            service = svc_result.scalar_one_or_none()
            if service:
                merged = {
                    "service_type": service.service_type,
                    "base_url": service.base_url,
                    "api_key": service.api_key or "",
                    "model": cfg.get("override_model") or service.default_model or "",
                }
                logger.info("Agent %s 使用 session 指定的服务: %s / %s", agent_type, service.name, merged["model"])
                return merged

        # 1. 查 AgentModelBinding
        result = await db.execute(
            select(AgentModelBinding).where(AgentModelBinding.agent_type == agent_type)
        )
        binding = result.scalar_one_or_none()

        service = None
        if binding:
            svc_result = await db.execute(
                select(ModelService).where(ModelService.id == binding.model_service_id)
            )
            service = svc_result.scalar_one_or_none()

        # 2. 没有绑定时，优先用有 API Key 的服务，否则用第一个
        if service is None:
            svc_result = await db.execute(select(ModelService))
            all_services = svc_result.scalars().all()
            if all_services:
                with_key = [s for s in all_services if s.api_key]
                service = with_key[0] if with_key else all_services[0]

        if service is None:
            return _fallback_config(cfg)

        # 3. 构建配置
        merged = {
            "service_type": service.service_type,
            "base_url": service.base_url,
            "api_key": service.api_key or "",
            "model": (
                (binding.override_model if binding and binding.override_model else None)
                or service.default_model
                or ""
            ),
        }
        if binding and binding.override_temperature is not None:
            merged["temperature"] = binding.override_temperature
        if binding and binding.override_max_tokens is not None:
            merged["max_tokens"] = binding.override_max_tokens

        # 用 override_cfg 补充未覆盖的字段
        for k, v in cfg.items():
            if k not in merged or not merged[k]:
                merged[k] = v

        return merged

    except Exception as e:
        logger.warning("从 DB 解析 Agent %s 配置失败: %s", agent_type, e)
        return _fallback_config(cfg)


async def resolve_default_llm_config(db: AsyncSession) -> Dict[str, Any]:
    """解析默认 LLM 配置（不指定 agent_type 时使用）"""
    try:
        result = await db.execute(select(ModelService))
        all_services = result.scalars().all()
        if all_services:
            with_key = [s for s in all_services if s.api_key]
            service = with_key[0] if with_key else all_services[0]
            return {
                "service_type": service.service_type,
                "base_url": service.base_url,
                "api_key": service.api_key or "",
                "model": service.default_model or "",
            }
    except Exception as e:
        logger.warning("从 DB 解析默认 LLM 配置失败: %s", e)
    return _fallback_config({})


def _fallback_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """全局默认配置回退"""
    fallback = {
        "base_url": settings.llm_base_url,
        "model": settings.llm_model,
        "api_key": settings.llm_api_key or "",
    }
    fallback.update(cfg)
    return fallback
