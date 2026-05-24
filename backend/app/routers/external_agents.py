"""
外部 Agent 平台管理路由：CRUD + 连接测试 + 系统扫描
"""
import asyncio
import json
import logging
import shutil
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.external_agent import ExternalAgent
from app.schemas import ExternalAgentCreate, ExternalAgentUpdate, ExternalAgentResponse

logger = logging.getLogger("agenthub.external_agents")
router = APIRouter()


def _to_response(agent: ExternalAgent) -> ExternalAgentResponse:
    return ExternalAgentResponse(
        id=agent.id,
        name=agent.name,
        adapter_type=agent.adapter_type,
        cli_path=agent.cli_path,
        working_dir=agent.working_dir,
        skill_tags=agent.skill_tags,
        description=agent.description,
        status=agent.status,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
    )


@router.get("/external-agents", response_model=List[ExternalAgentResponse])
async def list_external_agents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExternalAgent).order_by(ExternalAgent.created_at))
    return [_to_response(a) for a in result.scalars().all()]


@router.get("/external-agents/scan")
async def scan_system_agents():
    """扫描系统中可用的 AI Agent"""
    from app.agents.scanner import scan_system_agents
    try:
        agents = scan_system_agents()
        return {
            "agents": agents,
            "count": len(agents),
        }
    except Exception as e:
        logger.error("Failed to scan system agents: %s", e)
        return {
            "agents": [],
            "count": 0,
            "error": str(e),
        }


@router.post("/external-agents", response_model=ExternalAgentResponse, status_code=201)
async def create_external_agent(body: ExternalAgentCreate, db: AsyncSession = Depends(get_db)):
    agent = ExternalAgent(
        name=body.name,
        adapter_type=body.adapter_type,
        cli_path=body.cli_path,
        working_dir=body.working_dir,
        api_key=body.api_key,
        description=body.description,
    )
    agent.env_vars = body.env_vars
    agent.skill_tags = body.skill_tags
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return _to_response(agent)


@router.get("/external-agents/{agent_id}", response_model=ExternalAgentResponse)
async def get_external_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExternalAgent).where(ExternalAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="外部 Agent 不存在")
    return _to_response(agent)


@router.put("/external-agents/{agent_id}", response_model=ExternalAgentResponse)
async def update_external_agent(agent_id: str, body: ExternalAgentUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExternalAgent).where(ExternalAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="外部 Agent 不存在")

    for field in ("name", "cli_path", "working_dir", "api_key", "description"):
        val = getattr(body, field, None)
        if val is not None:
            setattr(agent, field, val)
    if body.env_vars is not None:
        agent.env_vars = body.env_vars
    if body.skill_tags is not None:
        agent.skill_tags = body.skill_tags

    await db.commit()
    await db.refresh(agent)
    return _to_response(agent)


@router.delete("/external-agents/{agent_id}")
async def delete_external_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExternalAgent).where(ExternalAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="外部 Agent 不存在")
    await db.delete(agent)
    await db.commit()
    return {"message": "删除成功"}


@router.post("/external-agents/{agent_id}/test")
async def test_external_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    """测试外部 Agent 连接：校验 CLI 路径 + 尝试执行 echo hello"""
    result = await db.execute(select(ExternalAgent).where(ExternalAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="外部 Agent 不存在")

    cli_path = agent.cli_path or ("claude" if agent.adapter_type == "claude_code" else "codex")

    # 1. 校验 CLI 路径
    resolved = shutil.which(cli_path)
    if not resolved:
        agent.status = "offline"
        await db.commit()
        return {
            "success": False,
            "message": "CLI 未找到: {} (请确认已安装并添加到 PATH)".format(cli_path),
        }

    # 2. 尝试执行简单命令
    try:
        if agent.adapter_type == "claude_code":
            cmd = [resolved, "-p", "echo hello", "--output-format", "json"]
            env_key = "ANTHROPIC_API_KEY"
        elif agent.adapter_type == "codex":
            cmd = [resolved, "--prompt", "echo hello", "--quiet"]
            env_key = "OPENAI_API_KEY"
        else:
            cmd = [resolved, "--version"]
            env_key = None

        import os
        env = os.environ.copy()
        if agent.env_vars:
            env.update(agent.env_vars)
        if agent.api_key and env_key:
            env[env_key] = agent.api_key

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=agent.working_dir or None,
            env=env,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)

        if proc.returncode == 0:
            agent.status = "online"
            await db.commit()
            return {"success": True, "message": "连接成功"}
        else:
            agent.status = "offline"
            await db.commit()
            err = stderr.decode("utf-8", errors="replace").strip()
            return {"success": False, "message": "CLI 返回错误: {}".format(err[:200])}

    except asyncio.TimeoutError:
        agent.status = "offline"
        await db.commit()
        return {"success": False, "message": "连接超时 (15s)"}
    except Exception as e:
        agent.status = "offline"
        await db.commit()
        return {"success": False, "message": "测试失败: {}".format(str(e)[:200])}
