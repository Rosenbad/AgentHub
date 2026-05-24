"""
模型服务管理路由：模型服务 CRUD + Agent 绑定
"""
import logging
from typing import List

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.model_service import ModelService, AgentModelBinding
from app.schemas import (
    ModelServiceCreate,
    ModelServiceUpdate,
    ModelServiceResponse,
    AgentModelBindingCreate,
    AgentModelBindingResponse,
)

logger = logging.getLogger("agenthub.settings")
settings_router = APIRouter()


# ========== Agent 绑定（路径不与 /model-services/{id} 冲突）==========

@settings_router.get("/agent-bindings", response_model=List[AgentModelBindingResponse])
async def list_agent_bindings(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AgentModelBinding, ModelService.display_name)
        .join(ModelService, AgentModelBinding.model_service_id == ModelService.id)
    )
    rows = result.all()
    return [
        AgentModelBindingResponse(
            id=binding.id,
            agent_type=binding.agent_type,
            model_service_id=binding.model_service_id,
            model_service_name=service_name,
            override_model=binding.override_model,
            override_temperature=binding.override_temperature,
            override_max_tokens=binding.override_max_tokens,
            created_at=binding.created_at,
        )
        for binding, service_name in rows
    ]


@settings_router.put("/agent-bindings/{agent_type}", response_model=AgentModelBindingResponse)
async def upsert_agent_binding(agent_type: str, body: AgentModelBindingCreate, db: AsyncSession = Depends(get_db)):
    svc_result = await db.execute(select(ModelService).where(ModelService.id == body.model_service_id))
    service = svc_result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="模型服务不存在")

    result = await db.execute(select(AgentModelBinding).where(AgentModelBinding.agent_type == agent_type))
    binding = result.scalar_one_or_none()

    if binding:
        binding.model_service_id = body.model_service_id
        binding.override_model = body.override_model
        binding.override_temperature = body.override_temperature
        binding.override_max_tokens = body.override_max_tokens
    else:
        binding = AgentModelBinding(
            agent_type=agent_type,
            model_service_id=body.model_service_id,
            override_model=body.override_model,
            override_temperature=body.override_temperature,
            override_max_tokens=body.override_max_tokens,
        )
        db.add(binding)

    await db.commit()
    await db.refresh(binding)
    return AgentModelBindingResponse(
        id=binding.id,
        agent_type=binding.agent_type,
        model_service_id=binding.model_service_id,
        model_service_name=service.display_name,
        override_model=binding.override_model,
        override_temperature=binding.override_temperature,
        override_max_tokens=binding.override_max_tokens,
        created_at=binding.created_at,
    )


@settings_router.delete("/agent-bindings/{agent_type}")
async def delete_agent_binding(agent_type: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentModelBinding).where(AgentModelBinding.agent_type == agent_type))
    binding = result.scalar_one_or_none()
    if not binding:
        raise HTTPException(status_code=404, detail="绑定不存在")
    await db.delete(binding)
    await db.commit()
    return {"message": "删除成功"}


# ========== 模型服务 CRUD ==========

@settings_router.get("/model-services", response_model=List[ModelServiceResponse])
async def list_model_services(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelService).order_by(ModelService.created_at))
    return result.scalars().all()


@settings_router.post("/model-services", response_model=ModelServiceResponse, status_code=201)
async def create_model_service(body: ModelServiceCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(ModelService).where(ModelService.name == body.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="模型服务名称 '{}' 已存在".format(body.name))

    service = ModelService(
        name=body.name,
        display_name=body.display_name,
        service_type=body.service_type,
        base_url=body.base_url,
        api_key=body.api_key,
        default_model=body.default_model,
        description=body.description,
    )
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


@settings_router.get("/model-services/{service_id}", response_model=ModelServiceResponse)
async def get_model_service(service_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelService).where(ModelService.id == service_id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="模型服务不存在")
    return service


@settings_router.put("/model-services/{service_id}", response_model=ModelServiceResponse)
async def update_model_service(service_id: str, body: ModelServiceUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelService).where(ModelService.id == service_id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="模型服务不存在")

    for field in ("display_name", "service_type", "base_url", "api_key", "default_model", "description"):
        val = getattr(body, field, None)
        if val is not None:
            setattr(service, field, val)

    await db.commit()
    await db.refresh(service)
    return service


@settings_router.delete("/model-services/{service_id}")
async def delete_model_service(service_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelService).where(ModelService.id == service_id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="模型服务不存在")

    # 删除关联的绑定
    bindings_result = await db.execute(select(AgentModelBinding).where(AgentModelBinding.model_service_id == service_id))
    for b in bindings_result.scalars().all():
        await db.delete(b)

    await db.delete(service)
    await db.commit()
    return {"message": "删除成功"}


@settings_router.get("/model-services/{service_id}/models")
async def list_service_models(service_id: str, db: AsyncSession = Depends(get_db)):
    """获取模型服务的可用模型列表"""
    result = await db.execute(select(ModelService).where(ModelService.id == service_id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="模型服务不存在")

    base_url = service.base_url.rstrip("/")

    # Anthropic 没有标准的模型列表接口，返回已知模型
    if service.service_type == "anthropic":
        # MiMo 代理使用自己的模型名
        if "mimo" in base_url.lower():
            return {
                "models": ["mimo-v2.5-pro"],
                "hint": "MiMo 代理使用自定义模型名",
            }
        return {
            "models": [
                "claude-opus-4-20250514",
                "claude-sonnet-4-20250514",
                "claude-haiku-4-20250514",
                "claude-3-5-sonnet-20241022",
                "claude-3-5-haiku-20241022",
                "claude-3-opus-20240229",
            ],
            "hint": "Anthropic API 不支持自动获取模型列表，已显示已知模型",
        }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            if service.service_type == "ollama":
                resp = await client.get("{}/api/tags".format(base_url))
                resp.raise_for_status()
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            else:
                headers = {}
                if service.api_key:
                    headers["Authorization"] = "Bearer {}".format(service.api_key)

                # 尝试多个常见端点
                models = []
                for endpoint in ["/v1/models", "/models"]:
                    try:
                        resp = await client.get("{}{}".format(base_url, endpoint), headers=headers)
                        if resp.status_code == 200:
                            data = resp.json()
                            # OpenAI 格式: { data: [{ id: "model-name" }] }
                            if isinstance(data.get("data"), list):
                                models = [m.get("id", "") for m in data["data"] if m.get("id")]
                            # 简单列表格式: ["model1", "model2"]
                            elif isinstance(data, list):
                                models = [m for m in data if isinstance(m, str)]
                            if models:
                                break
                    except Exception:
                        continue

        if not models:
            return {"models": [], "hint": "该服务未提供模型列表，请手动输入模型名称"}

        return {"models": sorted(models)}

    except httpx.ConnectError:
        raise HTTPException(status_code=502, detail="无法连接到 {}，请检查服务地址是否正确".format(base_url))
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="连接超时")
    except Exception as e:
        logger.warning("Failed to fetch models from %s: %s", base_url, e)
        raise HTTPException(status_code=502, detail="获取模型列表失败: {}".format(str(e)))


# ========== 项目路径管理 ==========

from pydantic import BaseModel
from typing import Optional
import sqlite3
import os
import json
from datetime import datetime, timezone


class ProjectPathUpdate(BaseModel):
    project_path: str


@settings_router.get("/project-path")
async def get_project_path():
    """获取当前活跃的项目路径"""
    from app.database import _DB_PATH

    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        # 优先从设置表获取
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'default_project_path'"
        ).fetchone()
        if row and row['value']:
            path = row['value']
            conn.close()
            return {"project_path": path, "exists": os.path.isdir(path), "source": "settings"}

        # 其次从最近扫描的项目获取
        row = conn.execute(
            "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
        ).fetchone()
        conn.close()
        if row and row['project_path']:
            path = row['project_path']
            return {"project_path": path, "exists": os.path.isdir(path), "source": "scan"}
    except Exception:
        pass

    return {"project_path": os.getcwd(), "exists": True, "source": "cwd"}


@settings_router.put("/project-path")
async def set_project_path(body: ProjectPathUpdate):
    """设置默认项目路径"""
    from app.database import _DB_PATH

    path = body.project_path.strip()
    if not path:
        raise HTTPException(status_code=400, detail="项目路径不能为空")

    if not os.path.isdir(path):
        raise HTTPException(status_code=400, detail=f"路径不存在或不是目录: {path}")

    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        # 确保 settings 表存在
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            )
        """)
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            ("default_project_path", path, datetime.now(timezone.utc).isoformat())
        )
        conn.commit()
        conn.close()
        logger.info("默认项目路径已设置: %s", path)
        return {"project_path": path, "exists": True, "message": "项目路径已更新"}
    except Exception as e:
        logger.error("设置项目路径失败: %s", e)
        raise HTTPException(status_code=500, detail=f"设置失败: {e}")
