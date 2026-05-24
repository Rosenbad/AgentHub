"""
Agent 市场 API 路由：模板管理、导入导出、评分
"""
import json
import uuid
import logging
from datetime import datetime, timezone
from typing import List, Optional, Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.marketplace import AgentTemplate, WorkflowTemplate, TemplateRating
from app.marketplace import (
    BUILTIN_AGENT_TEMPLATES,
    BUILTIN_WORKFLOW_TEMPLATES,
    export_template_data,
    create_template_export,
    validate_import_json,
    prepare_import_data,
    generate_share_info,
)
from app.schemas import ChatSessionCreate
from app.models.chat import ChatSession

logger = logging.getLogger("agenthub.marketplace")
marketplace_router = APIRouter()


class AgentTemplateCreate(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    version: str = "1.0.0"
    author: Optional[str] = None
    tags: List[str] = []
    agent_type: str = "llm"
    model: Optional[str] = None
    system_prompt: Optional[str] = None
    skill_tags: List[str] = []
    config_schema: Optional[Dict[str, Any]] = None


class AgentTemplateUpdate(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    author: Optional[str] = None
    tags: Optional[List[str]] = None
    agent_type: Optional[str] = None
    model: Optional[str] = None
    system_prompt: Optional[str] = None
    skill_tags: Optional[List[str]] = None
    config_schema: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None


class WorkflowTemplateCreate(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    version: str = "1.0.0"
    author: Optional[str] = None
    tags: List[str] = []
    agents: List[Dict[str, Any]] = []
    execution_mode: str = "manual"
    pipeline_mode: str = "standard"
    parameters: List[Dict[str, Any]] = []
    default_params: Dict[str, Any] = {}


class WorkflowTemplateUpdate(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    author: Optional[str] = None
    tags: Optional[List[str]] = None
    agents: Optional[List[Dict[str, Any]]] = None
    execution_mode: Optional[str] = None
    pipeline_mode: Optional[str] = None
    parameters: Optional[List[Dict[str, Any]]] = None
    default_params: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None


class RatingCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = None


class ImportRequest(BaseModel):
    export_json: str


class TemplateExportResponse(BaseModel):
    version: str
    type: str
    name: str
    exported_at: str
    data: Dict[str, Any]


class ImportResultResponse(BaseModel):
    success: bool
    message: str
    template_id: Optional[str] = None
    is_update: bool = False


class ShareLinkResponse(BaseModel):
    share_code: str
    template_id: str
    template_type: str
    template_name: str
    expires_at: Optional[str] = None


class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


def _builtin_agent_template_response(tpl: Dict[str, Any]) -> Dict[str, Any]:
    """转换内置 Agent 模板为响应格式"""
    return {
        "id": tpl["name"],
        "name": tpl["name"],
        "display_name": tpl.get("display_name", tpl["name"]),
        "description": tpl.get("description", ""),
        "version": tpl.get("version", "1.0.0"),
        "author": tpl.get("author", ""),
        "tags": tpl.get("tags", []),
        "agent_type": tpl["agent_type"],
        "model": tpl.get("model"),
        "system_prompt": tpl.get("system_prompt", ""),
        "skill_tags": tpl.get("skill_tags", []),
        "use_count": 0,
        "rating": 0.0,
        "rating_count": 0,
        "is_builtin": True,
        "is_public": True,
        "config_schema": tpl.get("config_schema"),
        "default_params": tpl.get("default_params"),
        "created_at": "",
        "updated_at": "",
    }


def _builtin_workflow_template_response(tpl: Dict[str, Any]) -> Dict[str, Any]:
    """转换内置工作流模板为响应格式"""
    return {
        "id": tpl["name"],
        "name": tpl["name"],
        "display_name": tpl.get("display_name", tpl["name"]),
        "description": tpl.get("description", ""),
        "version": tpl.get("version", "1.0.0"),
        "author": tpl.get("author", ""),
        "tags": tpl.get("tags", []),
        "agents": tpl.get("agents", []),
        "execution_mode": tpl.get("execution_mode", "manual"),
        "pipeline_mode": tpl.get("pipeline_mode", "standard"),
        "parameters": tpl.get("parameters", []),
        "default_params": tpl.get("default_params", {}),
        "use_count": 0,
        "is_builtin": True,
        "created_at": "",
        "updated_at": "",
    }


def _db_agent_template_response(tpl: AgentTemplate) -> Dict[str, Any]:
    """转换数据库 Agent 模板为响应格式"""
    return {
        "id": tpl.id,
        "name": tpl.name,
        "display_name": tpl.display_name,
        "description": tpl.description or "",
        "version": tpl.version,
        "author": tpl.author or "",
        "tags": tpl.tags or [],
        "agent_type": tpl.agent_type,
        "model": tpl.model,
        "system_prompt": tpl.system_prompt or "",
        "skill_tags": tpl.skill_tags or [],
        "use_count": tpl.use_count,
        "rating": tpl.rating,
        "rating_count": tpl.rating_count,
        "is_builtin": tpl.is_builtin,
        "is_public": tpl.is_public,
        "config_schema": tpl.config_schema,
        "created_at": tpl.created_at.isoformat() if tpl.created_at else "",
        "updated_at": tpl.updated_at.isoformat() if tpl.updated_at else "",
    }


def _db_workflow_template_response(tpl: WorkflowTemplate) -> Dict[str, Any]:
    """转换数据库工作流模板为响应格式"""
    return {
        "id": tpl.id,
        "name": tpl.name,
        "display_name": tpl.display_name,
        "description": tpl.description or "",
        "version": tpl.version,
        "author": tpl.author or "",
        "tags": tpl.tags or [],
        "agents": tpl.agents or [],
        "execution_mode": tpl.execution_mode,
        "pipeline_mode": tpl.pipeline_mode,
        "parameters": tpl.parameters or [],
        "default_params": tpl.default_params or {},
        "use_count": tpl.use_count,
        "is_builtin": tpl.is_builtin,
        "created_at": tpl.created_at.isoformat() if tpl.created_at else "",
        "updated_at": tpl.updated_at.isoformat() if tpl.updated_at else "",
    }


async def _ensure_builtin_templates(db: AsyncSession):
    """确保内置模板已同步到数据库"""
    for tpl_data in BUILTIN_AGENT_TEMPLATES:
        result = await db.execute(
            select(AgentTemplate).where(AgentTemplate.name == tpl_data["name"])
        )
        existing = result.scalar_one_or_none()
        if existing:
            continue
        tpl = AgentTemplate(
            id=str(uuid.uuid4()),
            name=tpl_data["name"],
            display_name=tpl_data.get("display_name", tpl_data["name"]),
            description=tpl_data.get("description", ""),
            version=tpl_data.get("version", "1.0.0"),
            author=tpl_data.get("author", ""),
            tags=json.dumps(tpl_data.get("tags", []), ensure_ascii=False),
            agent_type=tpl_data["agent_type"],
            model=tpl_data.get("model"),
            system_prompt=tpl_data.get("system_prompt"),
            skill_tags=json.dumps(tpl_data.get("skill_tags", []), ensure_ascii=False),
            config_schema=tpl_data.get("config_schema"),
            use_count=0,
            rating=0.0,
            rating_count=0,
            is_builtin=True,
            is_public=True,
        )
        db.add(tpl)

    for tpl_data in BUILTIN_WORKFLOW_TEMPLATES:
        result = await db.execute(
            select(WorkflowTemplate).where(WorkflowTemplate.name == tpl_data["name"])
        )
        existing = result.scalar_one_or_none()
        if existing:
            continue
        tpl = WorkflowTemplate(
            id=str(uuid.uuid4()),
            name=tpl_data["name"],
            display_name=tpl_data.get("display_name", tpl_data["name"]),
            description=tpl_data.get("description", ""),
            version=tpl_data.get("version", "1.0.0"),
            author=tpl_data.get("author", ""),
            tags=json.dumps(tpl_data.get("tags", []), ensure_ascii=False),
            agents=json.dumps(tpl_data.get("agents", []), ensure_ascii=False),
            execution_mode=tpl_data.get("execution_mode", "manual"),
            pipeline_mode=tpl_data.get("pipeline_mode", "standard"),
            parameters=json.dumps(tpl_data.get("parameters", []), ensure_ascii=False),
            default_params=json.dumps(tpl_data.get("default_params", {}), ensure_ascii=False),
            use_count=0,
            is_builtin=True,
        )
        db.add(tpl)

    await db.commit()


@marketplace_router.get("/agents", response_model=PaginatedResponse)
async def list_agent_templates(
    tag: Optional[str] = Query(None, description="按标签过滤"),
    search: Optional[str] = Query(None, description="搜索名称/描述"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取 Agent 模板列表（分页、搜索、标签过滤）"""
    await _ensure_builtin_templates(db)

    query = select(AgentTemplate)
    count_query = select(func.count(AgentTemplate.id))

    if tag:
        query = query.where(AgentTemplate.tags.contains(tag))
        count_query = count_query.where(AgentTemplate.tags.contains(tag))

    if search:
        search_filter = or_(
            AgentTemplate.name.ilike(f"%{search}%"),
            AgentTemplate.display_name.ilike(f"%{search}%"),
            AgentTemplate.description.ilike(f"%{search}%"),
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    db_templates = result.scalars().all()

    builtin_responses = [_builtin_agent_template_response(tpl) for tpl in BUILTIN_AGENT_TEMPLATES]

    all_responses = builtin_responses + [_db_agent_template_response(tpl) for tpl in db_templates]

    if tag:
        all_responses = [t for t in all_responses if tag in (t.get("tags") or [])]
    if search:
        q = search.lower()
        all_responses = [
            t for t in all_responses
            if q in t["name"].lower() or q in t["display_name"].lower() or q in (t.get("description") or "").lower()
        ]

    total = len(all_responses)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = all_responses[start:end]

    return PaginatedResponse(
        items=paginated,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@marketplace_router.get("/agents/{template_id}", response_model=Dict[str, Any])
async def get_agent_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单个 Agent 模板详情"""
    for tpl in BUILTIN_AGENT_TEMPLATES:
        if tpl["name"] == template_id:
            return _builtin_agent_template_response(tpl)

    result = await db.execute(
        select(AgentTemplate).where(AgentTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    return _db_agent_template_response(tpl)


@marketplace_router.post("/agents", response_model=Dict[str, Any])
async def create_agent_template(
    body: AgentTemplateCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建 Agent 模板"""
    result = await db.execute(
        select(AgentTemplate).where(AgentTemplate.name == body.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="模板名称已存在")

    tpl = AgentTemplate(
        id=str(uuid.uuid4()),
        name=body.name,
        display_name=body.display_name,
        description=body.description,
        version=body.version,
        author=body.author,
        tags=json.dumps(body.tags, ensure_ascii=False),
        agent_type=body.agent_type,
        model=body.model,
        system_prompt=body.system_prompt,
        skill_tags=json.dumps(body.skill_tags, ensure_ascii=False),
        config_schema=body.config_schema,
        is_builtin=False,
        is_public=True,
    )
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return _db_agent_template_response(tpl)


@marketplace_router.put("/agents/{template_id}", response_model=Dict[str, Any])
async def update_agent_template(
    template_id: str,
    body: AgentTemplateUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新 Agent 模板"""
    result = await db.execute(
        select(AgentTemplate).where(AgentTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    if tpl.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可修改")

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key in ("tags", "skill_tags") and isinstance(value, list):
            setattr(tpl, key, json.dumps(value, ensure_ascii=False))
        elif key == "config_schema":
            setattr(tpl, key, value)
        else:
            setattr(tpl, key, value)

    tpl.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(tpl)
    return _db_agent_template_response(tpl)


@marketplace_router.delete("/agents/{template_id}")
async def delete_agent_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """删除 Agent 模板"""
    result = await db.execute(
        select(AgentTemplate).where(AgentTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    if tpl.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可删除")

    await db.delete(tpl)
    await db.commit()
    return {"message": "删除成功"}


@marketplace_router.post("/agents/{template_id}/use")
async def use_agent_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """使用 Agent 模板创建会话"""
    tpl_response = await get_agent_template(template_id, db)

    session = ChatSession(
        title=tpl_response["display_name"],
        mode="single",
    )
    session.agent_list = [tpl_response["agent_type"]]
    session.agent_configs_list = [tpl_response.get("default_params") or {}]
    db.add(session)

    result = await db.execute(
        select(AgentTemplate).where(
            or_(AgentTemplate.id == template_id, AgentTemplate.name == template_id)
        )
    )
    db_tpl = result.scalar_one_or_none()
    if db_tpl:
        db_tpl.use_count = (db_tpl.use_count or 0) + 1

    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "title": session.title,
        "mode": session.mode,
        "agents": session.agent_list,
        "agent_configs": session.agent_configs_list,
    }


@marketplace_router.get("/workflows", response_model=PaginatedResponse)
async def list_workflow_templates(
    tag: Optional[str] = Query(None, description="按标签过滤"),
    search: Optional[str] = Query(None, description="搜索名称/描述"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取工作流模板列表（分页、搜索、标签过滤）"""
    await _ensure_builtin_templates(db)

    query = select(WorkflowTemplate)
    count_query = select(func.count(WorkflowTemplate.id))

    if tag:
        query = query.where(WorkflowTemplate.tags.contains(tag))
        count_query = count_query.where(WorkflowTemplate.tags.contains(tag))

    if search:
        search_filter = or_(
            WorkflowTemplate.name.ilike(f"%{search}%"),
            WorkflowTemplate.display_name.ilike(f"%{search}%"),
            WorkflowTemplate.description.ilike(f"%{search}%"),
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    db_templates = result.scalars().all()

    builtin_responses = [_builtin_workflow_template_response(tpl) for tpl in BUILTIN_WORKFLOW_TEMPLATES]

    all_responses = builtin_responses + [_db_workflow_template_response(tpl) for tpl in db_templates]

    if tag:
        all_responses = [t for t in all_responses if tag in (t.get("tags") or [])]
    if search:
        q = search.lower()
        all_responses = [
            t for t in all_responses
            if q in t["name"].lower() or q in t["display_name"].lower() or q in (t.get("description") or "").lower()
        ]

    total = len(all_responses)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = all_responses[start:end]

    return PaginatedResponse(
        items=paginated,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@marketplace_router.get("/workflows/{template_id}", response_model=Dict[str, Any])
async def get_workflow_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单个工作流模板详情"""
    for tpl in BUILTIN_WORKFLOW_TEMPLATES:
        if tpl["name"] == template_id:
            return _builtin_workflow_template_response(tpl)

    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    return _db_workflow_template_response(tpl)


@marketplace_router.post("/workflows", response_model=Dict[str, Any])
async def create_workflow_template(
    body: WorkflowTemplateCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建工作流模板"""
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.name == body.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="模板名称已存在")

    tpl = WorkflowTemplate(
        id=str(uuid.uuid4()),
        name=body.name,
        display_name=body.display_name,
        description=body.description,
        version=body.version,
        author=body.author,
        tags=json.dumps(body.tags, ensure_ascii=False),
        agents=json.dumps(body.agents, ensure_ascii=False),
        execution_mode=body.execution_mode,
        pipeline_mode=body.pipeline_mode,
        parameters=json.dumps(body.parameters, ensure_ascii=False),
        default_params=json.dumps(body.default_params, ensure_ascii=False),
        is_builtin=False,
    )
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return _db_workflow_template_response(tpl)


@marketplace_router.put("/workflows/{template_id}", response_model=Dict[str, Any])
async def update_workflow_template(
    template_id: str,
    body: WorkflowTemplateUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新工作流模板"""
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    if tpl.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可修改")

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key in ("tags", "agents", "parameters") and isinstance(value, list):
            setattr(tpl, key, json.dumps(value, ensure_ascii=False))
        elif key == "default_params":
            setattr(tpl, key, json.dumps(value, ensure_ascii=False))
        else:
            setattr(tpl, key, value)

    tpl.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(tpl)
    return _db_workflow_template_response(tpl)


@marketplace_router.delete("/workflows/{template_id}")
async def delete_workflow_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """删除工作流模板"""
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="模板不存在")

    if tpl.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可删除")

    await db.delete(tpl)
    await db.commit()
    return {"message": "删除成功"}


@marketplace_router.post("/workflows/{template_id}/use")
async def use_workflow_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """使用工作流模板创建会话"""
    tpl_response = await get_workflow_template(template_id, db)

    agents = [a.get("type", "llm") for a in tpl_response.get("agents", [])]
    if not agents:
        agents = ["llm"]

    configs = [a.get("config", {}) for a in tpl_response.get("agents", [])]
    while len(configs) < len(agents):
        configs.append({})

    session = ChatSession(
        title=tpl_response["display_name"],
        mode="group" if len(agents) > 1 else "single",
    )
    session.agent_list = agents
    session.agent_configs_list = configs
    db.add(session)

    result = await db.execute(
        select(WorkflowTemplate).where(
            or_(WorkflowTemplate.id == template_id, WorkflowTemplate.name == template_id)
        )
    )
    db_tpl = result.scalar_one_or_none()
    if db_tpl:
        db_tpl.use_count = (db_tpl.use_count or 0) + 1

    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "title": session.title,
        "mode": session.mode,
        "agents": session.agent_list,
        "agent_configs": session.agent_configs_list,
    }


@marketplace_router.post("/export/{template_type}/{template_id}", response_model=TemplateExportResponse)
async def export_template(
    template_type: str,
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """导出模板为 JSON"""
    if template_type not in ("agent", "workflow"):
        raise HTTPException(status_code=400, detail="类型必须是 agent 或 workflow")

    if template_type == "agent":
        template_data = await get_agent_template(template_id, db)
    else:
        template_data = await get_workflow_template(template_id, db)

    template_export = create_template_export(
        template_data=template_data,
        template_type=template_type,
        name=template_data["name"],
    )

    return TemplateExportResponse(**template_export.to_dict())


@marketplace_router.post("/import", response_model=ImportResultResponse)
async def import_template(
    body: ImportRequest,
    db: AsyncSession = Depends(get_db),
):
    """从 JSON 导入模板"""
    valid, data, error_msg = validate_import_json(body.export_json)
    if not valid:
        return ImportResultResponse(success=False, message=error_msg)

    prepared_data = prepare_import_data(data)

    if data["type"] == "agent":
        result = await db.execute(
            select(AgentTemplate).where(AgentTemplate.name == prepared_data["name"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            return ImportResultResponse(
                success=False,
                message=f"模板 '{prepared_data['name']}' 已存在，如需更新请先删除",
            )

        tpl = AgentTemplate(
            id=str(uuid.uuid4()),
            name=prepared_data["name"],
            display_name=prepared_data["display_name"],
            description=prepared_data["description"],
            version=prepared_data["version"],
            author=prepared_data["author"],
            tags=json.dumps(prepared_data["tags"], ensure_ascii=False),
            agent_type=prepared_data["agent_type"],
            model=prepared_data.get("model"),
            system_prompt=prepared_data.get("system_prompt"),
            skill_tags=json.dumps(prepared_data.get("skill_tags", []), ensure_ascii=False),
            config_schema=prepared_data.get("config_schema"),
            default_params=json.dumps(prepared_data.get("default_params", {}), ensure_ascii=False),
            is_builtin=False,
            is_public=prepared_data.get("is_public", True),
        )
        db.add(tpl)
        await db.commit()
        await db.refresh(tpl)

        return ImportResultResponse(
            success=True,
            message="导入成功",
            template_id=tpl.id,
            is_update=False,
        )
    else:
        result = await db.execute(
            select(WorkflowTemplate).where(WorkflowTemplate.name == prepared_data["name"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            return ImportResultResponse(
                success=False,
                message=f"模板 '{prepared_data['name']}' 已存在，如需更新请先删除",
            )

        tpl = WorkflowTemplate(
            id=str(uuid.uuid4()),
            name=prepared_data["name"],
            display_name=prepared_data["display_name"],
            description=prepared_data["description"],
            version=prepared_data["version"],
            author=prepared_data["author"],
            tags=json.dumps(prepared_data["tags"], ensure_ascii=False),
            agents=json.dumps(prepared_data.get("agents", []), ensure_ascii=False),
            execution_mode=prepared_data.get("execution_mode", "manual"),
            pipeline_mode=prepared_data.get("pipeline_mode", "standard"),
            parameters=json.dumps(prepared_data.get("parameters", []), ensure_ascii=False),
            default_params=json.dumps(prepared_data.get("default_params", {}), ensure_ascii=False),
            is_builtin=False,
        )
        db.add(tpl)
        await db.commit()
        await db.refresh(tpl)

        return ImportResultResponse(
            success=True,
            message="导入成功",
            template_id=tpl.id,
            is_update=False,
        )


@marketplace_router.post("/share/{template_type}/{template_id}", response_model=ShareLinkResponse)
async def share_template(
    template_type: str,
    template_id: str,
    expires_hours: int = Query(168, ge=1, le=8760),
    db: AsyncSession = Depends(get_db),
):
    """生成分享链接"""
    if template_type not in ("agent", "workflow"):
        raise HTTPException(status_code=400, detail="类型必须是 agent 或 workflow")

    if template_type == "agent":
        template_data = await get_agent_template(template_id, db)
    else:
        template_data = await get_workflow_template(template_id, db)

    share_info = generate_share_info(
        template_id=template_id,
        template_type=template_type,
        template_name=template_data["name"],
        expires_hours=expires_hours,
    )

    return ShareLinkResponse(**share_info.to_dict())


@marketplace_router.post("/rate/{template_type}/{template_id}")
async def rate_template(
    template_type: str,
    template_id: str,
    body: RatingCreate,
    user_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """评分模板"""
    if template_type not in ("agent", "workflow"):
        raise HTTPException(status_code=400, detail="类型必须是 agent 或 workflow")

    existing = await db.execute(
        select(TemplateRating).where(
            and_(
                TemplateRating.template_id == template_id,
                TemplateRating.template_type == template_type,
                TemplateRating.user_id == user_id if user_id else True,
            )
        )
    )
    existing_rating = existing.scalar_one_or_none()

    if existing_rating:
        old_rating = existing_rating.rating
        existing_rating.rating = body.rating
        existing_rating.comment = body.comment
        existing_rating.created_at = datetime.now(timezone.utc)

        if template_type == "agent":
            result = await db.execute(select(AgentTemplate).where(AgentTemplate.id == template_id))
            tpl = result.scalar_one_or_none()
            if tpl and tpl.rating_count > 0:
                tpl.rating = (tpl.rating * tpl.rating_count - old_rating + body.rating) / tpl.rating_count
        else:
            pass

        await db.commit()
        return {"message": "评分已更新", "rating": body.rating}
    else:
        rating = TemplateRating(
            id=str(uuid.uuid4()),
            template_id=template_id,
            template_type=template_type,
            user_id=user_id,
            rating=body.rating,
            comment=body.comment,
        )
        db.add(rating)

        if template_type == "agent":
            result = await db.execute(select(AgentTemplate).where(AgentTemplate.id == template_id))
            tpl = result.scalar_one_or_none()
            if tpl:
                total = tpl.rating * tpl.rating_count + body.rating
                tpl.rating_count += 1
                tpl.rating = total / tpl.rating_count
        else:
            pass

        await db.commit()
        return {"message": "评分成功", "rating": body.rating}


@marketplace_router.get("/ratings/{template_type}/{template_id}", response_model=List[Dict[str, Any]])
async def list_template_ratings(
    template_type: str,
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取模板的所有评分"""
    result = await db.execute(
        select(TemplateRating)
        .where(
            and_(
                TemplateRating.template_id == template_id,
                TemplateRating.template_type == template_type,
            )
        )
        .order_by(TemplateRating.created_at.desc())
    )
    ratings = result.scalars().all()

    return [
        {
            "id": r.id,
            "rating": r.rating,
            "comment": r.comment,
            "user_id": r.user_id,
            "created_at": r.created_at.isoformat() if r.created_at else "",
        }
        for r in ratings
    ]
