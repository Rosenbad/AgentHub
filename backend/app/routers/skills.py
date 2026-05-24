"""
Skills 路由：技能列表、匹配、调用、CRUD
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.skills.manager import get_skill_manager

logger = logging.getLogger("agenthub.skills")
skills_router = APIRouter()


class SkillMatchRequest(BaseModel):
    user_input: str
    agent_type: str = ""


class SkillInvokeRequest(BaseModel):
    skill_name: str
    user_input: str = ""
    variables: dict = {}


class SkillCreateRequest(BaseModel):
    name: str
    display_name: str
    description: str
    category: str = "general"
    trigger_keywords: List[str] = []
    trigger_patterns: List[str] = []
    agent_types: List[str] = []
    system_prompt_template: str
    output_format: Optional[str] = None
    priority: int = 0


class SkillImportUrlRequest(BaseModel):
    source: str


class SkillUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    trigger_keywords: Optional[List[str]] = None
    trigger_patterns: Optional[List[str]] = None
    agent_types: Optional[List[str]] = None
    system_prompt_template: Optional[str] = None
    output_format: Optional[str] = None
    priority: Optional[int] = None
    is_enabled: Optional[bool] = None


@skills_router.get("/")
async def list_skills():
    """获取所有技能列表"""
    mgr = get_skill_manager()
    skills = mgr.get_all_skills()
    return [
        {
            "id": s["id"],
            "name": s["name"],
            "display_name": s["display_name"],
            "description": s["description"],
            "category": s["category"],
            "trigger_keywords": s.get("trigger_keywords", []),
            "agent_types": s.get("agent_types", []),
            "system_prompt_template": s.get("system_prompt_template", ""),
            "priority": s.get("priority", 0),
            "usage_count": s.get("usage_count", 0),
            "is_enabled": s.get("is_enabled", True),
            "is_builtin": s.get("is_builtin", True),
        }
        for s in skills
    ]


@skills_router.get("/{skill_name}")
async def get_skill(skill_name: str):
    """获取单个技能详情"""
    mgr = get_skill_manager()
    skill = mgr.get_skill_by_name(skill_name)
    if not skill:
        raise HTTPException(status_code=404, detail="技能 '{}' 不存在".format(skill_name))
    return {
        "id": skill["id"],
        "name": skill["name"],
        "display_name": skill["display_name"],
        "description": skill["description"],
        "category": skill["category"],
        "trigger_keywords": skill.get("trigger_keywords", []),
        "trigger_patterns": skill.get("trigger_patterns", []),
        "agent_types": skill.get("agent_types", []),
        "system_prompt_template": skill.get("system_prompt_template", ""),
        "output_format": skill.get("output_format"),
        "priority": skill.get("priority", 0),
        "usage_count": skill.get("usage_count", 0),
        "is_enabled": skill.get("is_enabled", True),
        "is_builtin": skill.get("is_builtin", True),
    }


@skills_router.post("/match")
async def match_skills(body: SkillMatchRequest):
    """根据用户输入匹配适用技能"""
    mgr = get_skill_manager()
    matches = mgr.match_skills(body.user_input, body.agent_type)
    return {
        "matches": [m.to_dict() for m in matches],
        "count": len(matches),
    }


@skills_router.post("/invoke")
async def invoke_skill(body: SkillInvokeRequest):
    """调用指定技能，返回渲染后的系统提示"""
    mgr = get_skill_manager()
    prompt = mgr.invoke_skill(
        body.skill_name,
        user_input=body.user_input,
        **body.variables,
    )
    if prompt is None:
        raise HTTPException(status_code=404, detail="技能 '{}' 不存在".format(body.skill_name))
    return {
        "skill_name": body.skill_name,
        "rendered_prompt": prompt,
    }


@skills_router.get("/scan")
async def scan_local_skills_endpoint():
    """扫描本地系统中可用的技能（Claude 命令、MCP 工具、npm/pip 包、项目脚本）"""
    from app.skills.scanner import scan_local_skills
    try:
        skills = scan_local_skills()
        return {
            "skills": skills,
            "count": len(skills),
        }
    except Exception as e:
        logger.error("Failed to scan local skills: %s", e)
        return {
            "skills": [],
            "count": 0,
            "error": str(e),
        }


@skills_router.post("/import")
async def import_external_skills():
    """扫描并导入本地系统中所有外部技能源（Claude 插件、Azure、Trae、DeepSeek、CodeArtsDoer）"""
    from app.skills.importer import scan_and_import
    from app.database import _DB_PATH
    try:
        result = scan_and_import(_DB_PATH)
        # 刷新技能管理器缓存
        mgr = get_skill_manager()
        mgr.load_custom_skills()
        return result
    except Exception as e:
        logger.error("Failed to import external skills: %s", e)
        raise HTTPException(status_code=500, detail="导入失败: {}".format(str(e)[:200]))


@skills_router.post("/import-url")
async def import_from_url(body: SkillImportUrlRequest):
    """从 Git 仓库 URL 或本地文件夹路径导入技能"""
    import subprocess
    from app.skills.importer import import_from_source
    from app.database import _DB_PATH
    try:
        result = import_from_source(body.source, _DB_PATH)
        mgr = get_skill_manager()
        mgr.load_custom_skills()
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=408, detail="克隆超时，请检查 URL 或网络")
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Failed to import from source: %s", e)
        raise HTTPException(status_code=500, detail="导入失败: {}".format(str(e)[:200]))


@skills_router.post("/")
async def create_skill(body: SkillCreateRequest):
    """创建自定义技能"""
    mgr = get_skill_manager()
    # 检查名称是否已存在
    existing = mgr.get_skill_by_name(body.name)
    if existing:
        raise HTTPException(status_code=409, detail="技能名称 '{}' 已存在".format(body.name))

    data = body.model_dump()
    result = mgr.create_skill(data)
    return {"ok": True, "skill": result}


@skills_router.put("/{skill_name}")
async def update_skill(skill_name: str, body: SkillUpdateRequest):
    """更新技能"""
    mgr = get_skill_manager()
    data = {k: v for k, v in body.model_dump().items() if v is not None}
    if not data:
        raise HTTPException(status_code=400, detail="没有要更新的字段")

    success = mgr.update_skill(skill_name, data)
    if not success:
        raise HTTPException(status_code=404, detail="技能 '{}' 不存在".format(skill_name))
    return {"ok": True}


@skills_router.delete("/{skill_name}")
async def delete_skill(skill_name: str):
    """删除自定义技能（内置技能不允许删除）"""
    mgr = get_skill_manager()
    success = mgr.delete_skill(skill_name)
    if not success:
        # 检查是否是内置技能
        skill = mgr.get_skill_by_name(skill_name)
        if skill and skill.get("is_builtin"):
            raise HTTPException(status_code=403, detail="内置技能不允许删除")
        raise HTTPException(status_code=404, detail="技能 '{}' 不存在".format(skill_name))
    return {"ok": True}
