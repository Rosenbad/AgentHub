"""
聊天路由：会话管理 + 消息收发 + SSE 流式推送
"""
import asyncio
import json
import logging
import time
import secrets
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db, async_session
from app.models.chat import ChatSession, ChatMessage
from app.schemas import (
    ChatSessionCreate,
    ChatSessionUpdate,
    ChatSessionResponse,
    ChatMessageCreate,
    ChatMessageResponse,
)
from app.agents.registry import AgentRegistry
from app.stats import record_agent_call
from app.knowledge import get_retriever, create_context_injector

logger = logging.getLogger("agenthub.chat")
chat_router = APIRouter()


def _get_active_project_path_for_chat() -> str:
    """获取当前活跃的项目路径（用于记忆提取）"""
    import sqlite3
    from app.database import _DB_PATH
    import os

    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        # 优先从设置表获取
        try:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = 'default_project_path'"
            ).fetchone()
            if row and row['value'] and os.path.isdir(row['value']):
                conn.close()
                return row['value']
        except Exception:
            pass
        # 其次从最近扫描的项目获取
        row = conn.execute(
            "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
        ).fetchone()
        conn.close()
        if row and row['project_path']:
            return row['project_path']
    except Exception:
        pass
    return ""


async def _resolve_agent_config(agent_type: str, session_cfg: dict, db: AsyncSession) -> dict:
    """
    合并 session 级配置与数据库中的模型服务绑定。
    优先级: session_cfg > AgentModelBinding > 第一个可用 ModelService > 全局默认
    """
    from app.utils.config_resolve import resolve_agent_config
    return await resolve_agent_config(agent_type, db, override_cfg=session_cfg)


async def _inject_knowledge_context(
    agent_type: str,
    message: str,
    history: list,
    agent_cfg: dict,
) -> list:
    """
    尝试从知识库注入相关上下文到 Agent 历史中。

    优先使用 agent_cfg 中的 project_path，如果未配置则自动使用最近扫描的项目。
    返回可能修改后的历史列表。
    """
    project_path = agent_cfg.get("project_path", "")

    # 如果 agent 未配置 project_path，尝试从数据库获取最近扫描的项目
    if not project_path:
        try:
            from sqlalchemy import select as _select, desc as _desc
            from app.models.knowledge import ProjectContextSnapshot
            async with async_session() as sess:
                result = await sess.execute(
                    _select(ProjectContextSnapshot.project_path)
                    .order_by(_desc(ProjectContextSnapshot.created_at))
                    .limit(1)
                )
                row = result.scalar_one_or_none()
                if row:
                    project_path = row
                    logger.info("Auto-detected project_path from DB: %s", project_path)
        except Exception as e:
            logger.warning("Failed to auto-detect project_path: %s", e)

    if not project_path:
        logger.info("Knowledge injection skipped: no project_path configured or detected")
        return history

    # 检查检索器是否有该项目的索引
    retriever = get_retriever()
    from app.knowledge.retriever import _normalize_path
    norm_key = _normalize_path(project_path)
    has_index = norm_key in retriever.indices
    logger.info("Knowledge injection: project_path=%s, normalized=%s, has_index=%s, indexed_projects=%s",
                project_path, norm_key, has_index, list(retriever.indices.keys()))

    try:
        injector = create_context_injector(retriever)
        result = injector.inject_for_agent(
            agent_type=agent_type,
            project_path=project_path,
            task_description=message,
        )
        if result.system_prompt_addition and result.confidence > 0.1:
            logger.info("Knowledge injected for %s (confidence=%.2f, path=%s)", agent_type, result.confidence, project_path)
            knowledge_msg = {
                "role": "system",
                "content": result.system_prompt_addition,
            }
            return [knowledge_msg] + history
        else:
            logger.debug("Knowledge injection: no relevant results for %s (confidence=%.2f)", agent_type, result.confidence)
    except Exception as e:
        logger.debug("Knowledge injection skipped for %s: %s", agent_type, e)

    # Fallback: 即使检索器无结果，也从数据库读取基本项目信息注入
    try:
        import sqlite3 as _sqlite3
        from app.database import _DB_PATH
        from app.knowledge.retriever import _normalize_path as _np
        conn = _sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = _sqlite3.Row
        # 使用 ROWID 获取最新插入的记录，避免时间戳格式不一致导致排序错误
        row = conn.execute(
            "SELECT snapshot_content, project_path as pp FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
        ).fetchone()
        conn.close()
        if row and row['snapshot_content']:
            import json as _json
            snapshot = _json.loads(row['snapshot_content'])
            project_name = snapshot.get('project_name', '')
            tech_stack = snapshot.get('tech_stack', [])
            architecture = snapshot.get('architecture', '')
            source_dirs = snapshot.get('source_dirs', [])
            key_deps = snapshot.get('key_dependencies', [])
            if project_name or tech_stack:
                parts = [
                    f"## 项目上下文（你正在为以下项目提供帮助）",
                    f"- 项目名称: {project_name}",
                    f"- 项目路径: {row['pp'] or project_path}",
                    f"- 技术栈: {', '.join(tech_stack)}",
                    f"- 架构: {architecture}",
                ]
                if source_dirs:
                    parts.append(f"- 源码目录: {', '.join(source_dirs)}")
                if key_deps:
                    parts.append(f"- 主要依赖: {', '.join(key_deps[:10])}")
                parts.append(f"\n请基于该项目的技术栈和架构来回答问题，编写代码时请遵循项目规范。")
                fallback_msg = {
                    "role": "system",
                    "content": "\n".join(parts),
                }
                logger.info("Fallback project context injected for %s (project=%s, tech=%s)", agent_type, project_name, tech_stack)
                return [fallback_msg] + history
    except Exception as e:
        logger.debug("Fallback project context failed: %s", e)

    return history


async def _inject_skill_context(
    agent_type: str,
    message: str,
    history: list,
) -> tuple:
    """
    自动匹配用户输入对应的 Skill，返回 (history, matched_skills)。
    matched_skills 供 Tool Calling 模式使用。
    """
    try:
        from app.skills.manager import get_skill_manager
        mgr = get_skill_manager()
        matches = mgr.match_skills(message, agent_type)
        if matches:
            # 返回技能原始数据（用于 tool calling）
            matched_skills = []
            for m in matches[:5]:  # 最多 5 个技能
                skill_data = mgr.get_skill_by_name(m.name)
                if skill_data:
                    matched_skills.append(skill_data)

            # 同时保留 prompt 注入作为 fallback（tool calling 不可用时）
            top_skill = matches[0]
            skill_prompt = top_skill.render_prompt(user_input=message)
            skill_msg = {
                "role": "system",
                "content": "[Skill: {}] {}".format(top_skill.display_name, skill_prompt),
            }
            logger.info("Skill matched: %s for input '%s' (%d skills)", top_skill.name, message[:50], len(matched_skills))
            return [skill_msg] + history, matched_skills
    except Exception as e:
        logger.debug("Skill injection skipped: %s", e)

    return history, []


# ========== 会话 CRUD ==========

@chat_router.get("/sessions", response_model=List[ChatSessionResponse])
async def list_sessions(db: AsyncSession = Depends(get_db)):
    """获取所有聊天会话（仅元数据，不加载消息）"""
    result = await db.execute(
        select(ChatSession)
        .order_by(ChatSession.updated_at.desc())
    )
    sessions = result.scalars().all()
    return [ChatSessionResponse.from_orm_session(s) for s in sessions]


@chat_router.post("/sessions", response_model=ChatSessionResponse, status_code=201)
async def create_session(body: ChatSessionCreate, db: AsyncSession = Depends(get_db)):
    """创建聊天会话"""
    # 验证 agents 存在
    for agent_type in body.agents:
        if AgentRegistry.get(agent_type) is None:
            raise HTTPException(status_code=400, detail="Agent '{}' 不存在，可用: {}".format(
                agent_type, list(AgentRegistry._agents.keys())))

    session = ChatSession(
        title=body.title,
        mode=body.mode,
    )
    session.agent_list = body.agents
    if body.agent_configs is not None:
        session.agent_configs_list = body.agent_configs
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return ChatSessionResponse.from_orm_session(session)


@chat_router.get("/sessions/{session_id}", response_model=ChatSessionResponse)
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取单个会话详情"""
    result = await db.execute(
        select(ChatSession).options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return ChatSessionResponse.from_orm_session(session)


@chat_router.patch("/sessions/{session_id}", response_model=ChatSessionResponse)
async def update_session(session_id: str, body: ChatSessionUpdate, db: AsyncSession = Depends(get_db)):
    """更新会话（标题、Agent 列表）"""
    result = await db.execute(
        select(ChatSession).options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    if body.title is not None:
        session.title = body.title
    if body.agents is not None:
        for agent_type in body.agents:
            if AgentRegistry.get(agent_type) is None:
                raise HTTPException(status_code=400, detail="Agent '{}' 不存在".format(agent_type))
        session.agent_list = body.agents
    if body.agent_configs is not None:
        session.agent_configs_list = body.agent_configs

    await db.commit()
    await db.refresh(session)
    return ChatSessionResponse.from_orm_session(session)


@chat_router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """删除会话及其消息"""
    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    await db.delete(session)
    await db.commit()
    return {"message": "删除成功"}


# ========== 消息 ==========

@chat_router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
async def list_messages(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取会话消息列表"""
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.seq)
    )
    messages = result.scalars().all()
    return [ChatMessageResponse.from_orm_message(m) for m in messages]


@chat_router.post("/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
async def send_message(session_id: str, body: ChatMessageCreate, db: AsyncSession = Depends(get_db)):
    """发送消息并获取 Agent 回复

    - 单聊模式：未指定 agent_type 时，所有 Agent 依次回复
    - 群聊模式：必须指定 agent_type（按需召唤），否则返回提示
    """
    # 加载会话
    result = await db.execute(
        select(ChatSession).options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 确定消息序号
    current_seq = max((m.seq for m in session.messages), default=0)

    # 保存用户消息
    user_msg = ChatMessage(
        session_id=session_id,
        seq=current_seq + 1,
        role="user",
        sender="user",
        content=body.content,
    )
    db.add(user_msg)
    created_messages = [user_msg]
    current_seq += 1

    # 决定哪些 Agent 需要回复（支持 @mention 自动检测）
    agents_to_respond = _resolve_agents(session, body.agent_type, message=body.content)

    if not agents_to_respond and session.mode == "group":
        # 群聊模式：未指定 Agent，返回提示消息
        agent_list_str = "、".join(session.agent_list)
        hint_msg = ChatMessage(
            session_id=session_id,
            seq=current_seq + 1,
            role="system",
            sender="system",
            content="💡 群聊模式：请 @ 指定需要回复的 Agent。可用 Agent：{}".format(agent_list_str),
        )
        db.add(hint_msg)
        created_messages.append(hint_msg)
    else:
        # 执行 Agent 回复
        agent_configs = session.agent_configs_list
        for agent_type in agents_to_respond:
            idx = session.agent_list.index(agent_type) if agent_type in session.agent_list else 0
            agent_cls = AgentRegistry.get(agent_type)
            if agent_cls is None:
                logger.warning("Agent '%s' not found, skipping", agent_type)
                continue

            try:
                # 获取此位置对应的配置（如有）
                agent_cfg = agent_configs[idx] if idx < len(agent_configs) and agent_configs[idx] else {}
                agent_cfg = await _resolve_agent_config(agent_type, agent_cfg, db)
                agent = agent_cls(config=agent_cfg)

                # 构建历史
                agent_history: list = []
                for m in session.messages[-20:]:
                    agent_history.append({"role": m.role, "content": m.content})
                # 加入本轮已产生的回复
                for cm in created_messages:
                    if cm.role != "user":
                        agent_history.append({"role": "agent", "content": cm.content})

                _chat_start = time.time()
                # Inject knowledge context if project_path configured
                agent_history = await _inject_knowledge_context(
                    agent_type, body.content, agent_history, agent_cfg
                )
                # Inject skill context if matched
                agent_history, matched_skills = await _inject_skill_context(
                    agent_type, body.content, agent_history
                )
                import inspect as _ins
                _sig = _ins.signature(agent.chat)
                if 'skills' in _sig.parameters:
                    reply = await agent.chat(message=body.content, history=agent_history, skills=matched_skills)
                else:
                    reply = await agent.chat(message=body.content, history=agent_history)
                _chat_duration = round((time.time() - _chat_start) * 1000, 1)
                _token_usage = 0
                if hasattr(agent, 'adapter') and hasattr(agent.adapter, 'last_total_tokens'):
                    _token_usage = agent.adapter.last_total_tokens
                try:
                    await record_agent_call(db, agent_type, _chat_duration, True, _token_usage)
                except Exception as e:
                    logger.warning("Failed to record agent call stats: %s", e)

                # 构建元数据（含模型信息 + Agent 额外元数据）
                msg_meta = {}
                if agent_cfg and agent_cfg.get("model"):
                    msg_meta["model"] = agent_cfg["model"]
                if hasattr(agent, 'last_extra_meta') and agent.last_extra_meta:
                    msg_meta.update(agent.last_extra_meta)
                agent_msg = ChatMessage(
                    session_id=session_id,
                    seq=current_seq + 1,
                    role="agent",
                    sender=agent_type,
                    content=reply,
                    metadata_json=json.dumps(msg_meta, ensure_ascii=False) if msg_meta else None,
                )
                db.add(agent_msg)
                created_messages.append(agent_msg)
                current_seq += 1

            except Exception as e:
                logger.exception("Agent '%s' failed in session %s", agent_type, session_id)
                error_msg = ChatMessage(
                    session_id=session_id,
                    seq=current_seq + 1,
                    role="agent",
                    sender=agent_type,
                    content="[错误] {}".format(str(e)),
                    metadata_json='{"error": true}',
                )
                db.add(error_msg)
                created_messages.append(error_msg)
                current_seq += 1

    # 更新会话时间
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()

    # 后台自动提取记忆（不阻塞响应）
    try:
        from app.memory import MemoryService
        async with async_session() as mem_db:
            mem_service = MemoryService(mem_db)
            # 获取项目路径
            _proj_path = ""
            if agent_cfg:
                _proj_path = agent_cfg.get("project_path", "")
            if not _proj_path:
                _proj_path = _get_active_project_path_for_chat()
            await mem_service.auto_extract_from_messages(session_id, _proj_path or None)
    except Exception as e:
        logger.debug("自动提取记忆失败（不影响主流程）: %s", e)

    # 重新从数据库加载消息（避免 refresh 过期问题）
    await db.close()
    async with async_session() as new_db:
        result = await new_db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.seq)
        )
        all_msgs = result.scalars().all()
        return [ChatMessageResponse.from_orm_message(m) for m in all_msgs]


# ========== SSE 流式推送 ==========

@chat_router.post("/sessions/{session_id}/messages/stream")
async def send_message_stream(session_id: str, body: ChatMessageCreate):
    """
    SSE 流式发送消息：逐 token 推送 Agent 回复。

    群聊模式：必须指定 agent_type，否则返回提示后结束
    单聊模式：未指定 agent_type 时，所有 Agent 依次流式回复

    SSE 事件格式:
    - event: user_message   data: {ChatMessageResponse}
    - event: agent_start    data: {"sender": "llm", ...}
    - event: agent_delta    data: {"sender": "llm", "delta": "token"}
    - event: agent_end      data: {ChatMessageResponse}
    - event: system_hint    data: {"hint": "..."}  （群聊未指定 Agent 时的提示）
    - event: error          data: {"detail": "..."}
    - event: done           data: {}
    """
    async def event_generator():
        async with async_session() as db:
            try:
                # 加载会话
                result = await db.execute(
                    select(ChatSession).options(selectinload(ChatSession.messages))
                    .where(ChatSession.id == session_id)
                )
                session = result.scalar_one_or_none()
                if session is None:
                    yield _sse("error", {"detail": "会话不存在"})
                    return

                current_seq = max((m.seq for m in session.messages), default=0)

                # 保存用户消息
                user_msg = ChatMessage(
                    session_id=session_id,
                    seq=current_seq + 1,
                    role="user",
                    sender="user",
                    content=body.content,
                )
                db.add(user_msg)
                await db.commit()
                await db.refresh(user_msg)
                current_seq += 1

                yield _sse("user_message", ChatMessageResponse.from_orm_message(user_msg).model_dump(mode="json"))

                # 决定哪些 Agent 需要回复（支持 @mention 自动检测）
                agents_to_respond = _resolve_agents(session, body.agent_type, message=body.content)

                if not agents_to_respond and session.mode == "group":
                    agent_list_str = "、".join(session.agent_list)
                    hint = "💡 群聊模式：请 @ 指定需要回复的 Agent。可用 Agent：{}".format(agent_list_str)
                    yield _sse("system_hint", {"hint": hint})
                    # 保存系统提示消息
                    hint_msg = ChatMessage(
                        session_id=session_id,
                        seq=current_seq + 1,
                        role="system",
                        sender="system",
                        content=hint,
                    )
                    db.add(hint_msg)
                    session.updated_at = datetime.now(timezone.utc)
                    await db.commit()
                    yield _sse("done", {})
                    return

                # 逐个 Agent 流式回复
                agent_configs = session.agent_configs_list
                is_multi_agent = len(agents_to_respond) > 1
                for agent_type in agents_to_respond:
                    idx = session.agent_list.index(agent_type) if agent_type in session.agent_list else 0
                    agent_cls = AgentRegistry.get(agent_type)
                    if agent_cls is None:
                        logger.warning("Agent '%s' not found, skipping", agent_type)
                        continue

                    # 获取此位置对应的配置（如有）
                    agent_cfg = agent_configs[idx] if idx < len(agent_configs) and agent_configs[idx] else {}
                    agent_cfg = await _resolve_agent_config(agent_type, agent_cfg, db)
                    agent = agent_cls(config=agent_cfg)

                    # 重新加载会话以获取最新历史（包含前序 Agent 已保存的回复）
                    db.expire(session)
                    result = await db.execute(
                        select(ChatSession).options(selectinload(ChatSession.messages))
                        .where(ChatSession.id == session_id)
                    )
                    session = result.scalar_one_or_none()

                    # 构建历史
                    agent_history: list = []
                    for m in session.messages[-20:]:
                        agent_history.append({"role": m.role, "content": m.content})

                    # 群聊多 Agent 模式：注入角色指令，防止 Agent 混淆身份
                    if is_multi_agent:
                        other_agents = [t for t in agents_to_respond if t != agent_type]
                        role_hint = (
                            "[系统指令] 当前是群聊对话。你是 Agent「{}」，"
                            "请以你的身份和知识直接回答用户的问题。"
                            "同一轮中还有以下 Agent 也在回复：{}。"
                            "不要模仿其他 Agent 的语气，不要替其他 Agent 回复，"
                            "只输出你自己的回答。".format(agent_type, "、".join(other_agents))
                        )
                        # 将角色指令作为 system 消息插入历史末尾（user 消息之前不会被覆盖）
                        agent_history.append({"role": "system", "content": role_hint})

                    # 通知前端：Agent 开始回复（传入该 Agent 的序号用于前端匹配）
                    current_seq += 1  # 用户消息已占 1，现在依次给每个 Agent 分配
                    yield _sse("agent_start", {"sender": agent_type, "seq": current_seq})

                    # 尝试流式调用
                    full_reply = ""
                    _stream_start = time.time()
                    # Inject knowledge context if project_path configured
                    agent_history = await _inject_knowledge_context(
                        agent_type, body.content, agent_history, agent_cfg
                    )
                    # Inject skill context if matched
                    agent_history, matched_skills = await _inject_skill_context(
                        agent_type, body.content, agent_history
                    )
                    import inspect as _ins
                    _stream_sig = _ins.signature(agent.chat_stream)
                    _stream_kw = {'skills': matched_skills} if 'skills' in _stream_sig.parameters else {}
                    try:
                        async for delta in agent.chat_stream(message=body.content, history=agent_history, **_stream_kw):
                            full_reply += delta
                            yield _sse("agent_delta", {"sender": agent_type, "delta": delta})
                    except Exception as e:
                        # chat_stream 不支持或失败，回退到 chat()
                        logger.warning("Agent '%s' chat_stream failed, falling back to chat(): %s", agent_type, e)
                        _chat_sig = _ins.signature(agent.chat)
                        _chat_kw = {'skills': matched_skills} if 'skills' in _chat_sig.parameters else {}
                        try:
                            full_reply = await agent.chat(message=body.content, history=agent_history, **_chat_kw)
                        except Exception as e2:
                            logger.exception("Agent '%s' chat() also failed", agent_type)
                            full_reply = "[错误] {}".format(str(e2))
                    _stream_duration = round((time.time() - _stream_start) * 1000, 1)
                    _stream_tokens = 0
                    if hasattr(agent, 'adapter') and hasattr(agent.adapter, 'last_total_tokens'):
                        _stream_tokens = agent.adapter.last_total_tokens
                    try:
                        await record_agent_call(db, agent_type, _stream_duration, not full_reply.startswith("[错误]"), _stream_tokens)
                    except Exception as e:
                        logger.warning("Failed to record agent call stats: %s", e)

                    # 保存完整 Agent 消息（含模型信息 + Agent 额外元数据）
                    stream_meta = {}
                    if agent_cfg and agent_cfg.get("model"):
                        stream_meta["model"] = agent_cfg["model"]
                    if hasattr(agent, 'last_extra_meta') and agent.last_extra_meta:
                        stream_meta.update(agent.last_extra_meta)
                    agent_msg = ChatMessage(
                        session_id=session_id,
                        seq=current_seq,  # 每个 Agent 唯一递增的 seq
                        role="agent",
                        sender=agent_type,
                        content=full_reply,
                        metadata_json=json.dumps(stream_meta, ensure_ascii=False) if stream_meta else None,
                    )
                    db.add(agent_msg)

                # 更新会话时间
                session.updated_at = datetime.now(timezone.utc)
                await db.commit()

                # 后台自动提取记忆（不阻塞响应）
                try:
                    from app.memory import MemoryService
                    async with async_session() as mem_db:
                        mem_service = MemoryService(mem_db)
                        # 获取项目路径
                        _proj_path = ""
                        if agent_cfg:
                            _proj_path = agent_cfg.get("project_path", "")
                        if not _proj_path:
                            _proj_path = _get_active_project_path_for_chat()
                        extracted = await mem_service.auto_extract_from_messages(session_id, _proj_path or None)
                        # 发送记忆提取事件
                        if extracted and extracted.get("total_items", 0) > 0:
                            yield _sse("memory_extracted", {
                                "session_id": session_id,
                                "facts_count": extracted.get("facts_extracted", 0),
                                "knowledge_count": extracted.get("knowledge_extracted", 0),
                                "total_items": extracted.get("total_items", 0),
                                "message": f"已自动提取 {extracted.get('total_items', 0)} 条记忆",
                            })
                except Exception as e:
                    logger.debug("自动提取记忆失败（不影响主流程）: %s", e)

                # 按 seq 升序取最后 N 条 agent 消息（与 current_seq 匹配）
                result = await db.execute(
                    select(ChatMessage)
                    .where(ChatMessage.session_id == session_id)
                    .where(ChatMessage.seq > current_seq - len(agents_to_respond))
                    .order_by(ChatMessage.seq.asc())
                )
                new_agent_msgs = result.scalars().all()
                for m in new_agent_msgs:
                    await db.refresh(m)
                    yield _sse("agent_end", ChatMessageResponse.from_orm_message(m).model_dump(mode="json"))

                yield _sse("done", {})

            except Exception as e:
                logger.exception("SSE stream error: %s", e)
                yield _sse("error", {"detail": str(e)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse(event: str, data: dict) -> str:
    """格式化 SSE 事件"""
    return "event: {}\ndata: {}\n\n".format(event, json.dumps(data, ensure_ascii=False))


# ========== Session Sharing ==========


@chat_router.post("/sessions/{session_id}/share")
async def create_session_share(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """生成会话的只读分享链接"""
    from app.models.chat import ShareToken

    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    token = secrets.token_urlsafe(16)
    share = ShareToken(token=token, session_id=session_id)
    db.add(share)
    await db.commit()

    return {
        "share_token": token,
        "session_id": session_id,
        "share_url": f"/shared/chat/{token}",
    }


@chat_router.get("/shared/{token}")
async def get_shared_session(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """通过分享令牌获取只读会话数据"""
    from app.models.chat import ShareToken

    result = await db.execute(
        select(ShareToken).where(ShareToken.token == token)
    )
    share_info = result.scalar_one_or_none()
    if not share_info:
        raise HTTPException(status_code=404, detail="分享链接无效或已过期")

    # 检查是否过期
    if share_info.expires_at and share_info.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=404, detail="分享链接已过期")

    session_id = share_info.session_id

    result = await db.execute(
        select(ChatSession).options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    messages = sorted(session.messages, key=lambda m: m.seq)
    return {
        "session": ChatSessionResponse.from_orm_session(session).model_dump(mode="json"),
        "messages": [ChatMessageResponse.from_orm_message(m).model_dump(mode="json") for m in messages],
    }


def _parse_mentions(message: str) -> List[str]:
    """从消息文本中提取 @agentName 提及

    支持格式:
    - @agentName 后面跟空格或标点或行尾
    - 多个 @agentName
    - 中英文混排

    Args:
        message: 用户消息文本

    Returns:
        去重后的 Agent 类型列表 (按提及顺序)
    """
    import re
    # 匹配 @ 后跟一个或多个字母/数字/连字符
    pattern = r"@([a-zA-Z_][a-zA-Z0-9_-]*)"
    matches = re.findall(pattern, message)
    # 去重但保持顺序
    seen = set()
    result = []
    for m in matches:
        if m not in seen:
            seen.add(m)
            result.append(m)
    if result:
        logger.info("Detected @mentions in message: %s", result)
    return result


def _resolve_agents(
    session: ChatSession,
    agent_type: Optional[str] = None,
    message: Optional[str] = None,
) -> List[str]:
    """解析需要回复的 Agent 列表

    优先级:
    1. agent_type 参数（前端显式指定）→ 直接使用
    2. message 中的 @mention（如 "@llm 帮我写代码"）→ 自动检测
    3. 兜底：会话中所有 Agent

    Args:
        session: 聊天会话对象
        agent_type: 用户指定的 Agent 类型（支持逗号分隔多个）
        message: 用户消息文本（用于解析 @mention）

    Returns:
        需要回复的 Agent 类型列表
    """
    all_agents = session.agent_list

    # 1. 前端显式指定的 agent_type 优先
    if agent_type:
        requested = [t.strip() for t in agent_type.split(",") if t.strip()]
        result = []
        for t in requested:
            if t in all_agents:
                result.append(t)
            else:
                logger.warning("Agent '%s' 不在会话中，忽略。会话 Agents: %s", t, all_agents)
        if result:
            return result

    # 2. 从消息文本中解析 @mention
    if message:
        mentions = _parse_mentions(message)
        result = [t for t in mentions if t in all_agents]
        if result:
            logger.info("Resolved agents from @mentions: %s", result)
            return result

    # 3. 兜底：单聊模式或未指定时返回所有 Agent
    return all_agents[:]
