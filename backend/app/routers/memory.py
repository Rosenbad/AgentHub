"""
记忆系统 API 路由

提供记忆相关的 RESTful API 端点
"""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.memory import MemoryService
from app.schemas import BaseResponse

logger = logging.getLogger("agenthub.routers.memory")
memory_router = APIRouter()


class KeyFactCreate(BaseResponse):
    """创建关键事实请求"""
    fact_key: str
    fact_value: str
    importance: int = 5


class KeyFactResponse(BaseResponse):
    """关键事实响应"""
    id: str
    session_id: str
    fact_key: str
    fact_value: str
    importance: int
    access_count: int
    created_at: datetime


class IdentityUpdate(BaseResponse):
    """更新身份记忆请求"""
    agent_role: Optional[str] = None
    system_prompt: Optional[str] = None
    user_preferences: Optional[Dict[str, Any]] = None


class IdentityResponse(BaseResponse):
    """身份记忆响应"""
    id: str
    session_id: str
    agent_role: str
    system_prompt: str
    user_preferences: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class LayeredContextResponse(BaseResponse):
    """分层上下文响应"""
    session_id: str
    identity: Optional[IdentityResponse]
    key_facts: List[KeyFactResponse]
    recent_messages_count: int
    total_tokens: int
    layer_status: Dict[str, str]


class CompressionRequest(BaseResponse):
    """压缩请求"""
    compression_type: str = "auto"


class CompressionResponse(BaseResponse):
    """压缩响应"""
    success: bool
    compression_type: str
    original_count: int
    compressed_count: int
    tokens_saved: int
    summary_id: Optional[str]


class MemoryStatsResponse(BaseResponse):
    """记忆统计响应"""
    session_id: str
    message_count: int
    identity_exists: bool
    key_facts_count: int
    summaries_count: int
    total_tokens_estimate: int
    should_compress: bool
    recommended_compression: str


class CrossSessionKnowledgeCreate(BaseResponse):
    """创建跨会话知识请求"""
    project_path: str
    knowledge_type: str
    content: str


class RetrievedKnowledgeResponse(BaseResponse):
    """检索到的知识响应"""
    id: str
    knowledge_type: str
    content: str
    relevance_score: float
    use_count: int
    created_at: datetime


@memory_router.get("/sessions/{session_id}/context", response_model=LayeredContextResponse)
async def get_layered_context(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取会话的分层上下文

    返回三层记忆的状态和内容
    """
    service = MemoryService(db)
    ctx = await service.get_layered_context(session_id)

    identity_resp = None
    if ctx.identity:
        identity_resp = IdentityResponse(
            id=ctx.identity.id,
            session_id=ctx.identity.session_id,
            agent_role=ctx.identity.agent_role,
            system_prompt=ctx.identity.system_prompt,
            user_preferences=ctx.identity.user_preferences,
            created_at=ctx.identity.created_at,
            updated_at=ctx.identity.updated_at,
        )

    facts_resp = [
        KeyFactResponse(
            id=f.id,
            session_id=f.session_id,
            fact_key=f.fact_key,
            fact_value=f.fact_value,
            importance=f.importance,
            access_count=f.access_count,
            created_at=f.created_at,
        )
        for f in ctx.facts
    ]

    return LayeredContextResponse(
        session_id=session_id,
        identity=identity_resp,
        key_facts=facts_resp,
        recent_messages_count=len(ctx.recent_messages),
        total_tokens=ctx.total_tokens,
        layer_status=ctx.layer_status,
    )


@memory_router.post("/sessions/{session_id}/compress", response_model=CompressionResponse)
async def compress_session(
    session_id: str,
    body: CompressionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    手动触发会话上下文压缩

    compression_type: auto/light/deep/emergency
    """
    service = MemoryService(db)
    result = await service.compress_session(session_id, body.compression_type)

    return CompressionResponse(
        success=result.success,
        compression_type=result.compression_type,
        original_count=result.original_count,
        compressed_count=result.compressed_count,
        tokens_saved=result.tokens_saved,
        summary_id=result.summary_id,
    )


@memory_router.get("/sessions/{session_id}/identity", response_model=Optional[IdentityResponse])
async def get_identity(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取会话的身份记忆
    """
    service = MemoryService(db)
    ctx = await service.get_layered_context(session_id)

    if not ctx.identity:
        return None

    return IdentityResponse(
        id=ctx.identity.id,
        session_id=ctx.identity.session_id,
        agent_role=ctx.identity.agent_role,
        system_prompt=ctx.identity.system_prompt,
        user_preferences=ctx.identity.user_preferences,
        created_at=ctx.identity.created_at,
        updated_at=ctx.identity.updated_at,
    )


@memory_router.post("/sessions/{session_id}/identity", response_model=IdentityResponse)
async def update_identity(
    session_id: str,
    body: IdentityUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    创建或更新会话的身份记忆
    """
    service = MemoryService(db)
    identity = await service.update_identity(
        session_id,
        agent_role=body.agent_role,
        system_prompt=body.system_prompt,
        user_preferences=body.user_preferences,
    )

    return IdentityResponse(
        id=identity.id,
        session_id=identity.session_id,
        agent_role=identity.agent_role,
        system_prompt=identity.system_prompt,
        user_preferences=identity.user_preferences,
        created_at=identity.created_at,
        updated_at=identity.updated_at,
    )


@memory_router.post("/sessions/{session_id}/facts", response_model=KeyFactResponse)
async def add_key_fact(
    session_id: str,
    body: KeyFactCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    添加关键事实
    """
    service = MemoryService(db)
    fact = await service.add_key_fact(
        session_id,
        fact_key=body.fact_key,
        fact_value=body.fact_value,
        importance=body.importance,
    )

    return KeyFactResponse(
        id=fact.id,
        session_id=fact.session_id,
        fact_key=fact.fact_key,
        fact_value=fact.fact_value,
        importance=fact.importance,
        access_count=fact.access_count,
        created_at=fact.created_at,
    )


@memory_router.get("/sessions/{session_id}/facts", response_model=List[KeyFactResponse])
async def list_key_facts(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取会话的所有关键事实
    """
    service = MemoryService(db)
    ctx = await service.get_layered_context(session_id)

    return [
        KeyFactResponse(
            id=f.id,
            session_id=f.session_id,
            fact_key=f.fact_key,
            fact_value=f.fact_value,
            importance=f.importance,
            access_count=f.access_count,
            created_at=f.created_at,
        )
        for f in ctx.facts
    ]


@memory_router.delete("/sessions/{session_id}/facts/{fact_id}")
async def delete_key_fact(session_id: str, fact_id: str, db: AsyncSession = Depends(get_db)):
    """
    删除关键事实
    """
    from app.memory.key_facts import KeyFactsManager
    mgr = KeyFactsManager(db)
    deleted = await mgr.delete(fact_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="关键事实不存在")

    return {"message": "删除成功"}


@memory_router.get("/sessions/{session_id}/stats", response_model=MemoryStatsResponse)
async def get_memory_stats(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取会话记忆统计信息
    """
    service = MemoryService(db)
    stats = await service.get_session_memory_stats(session_id)

    return MemoryStatsResponse(**stats)


@memory_router.delete("/sessions/{session_id}")
async def clear_session_memory(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    清空会话的所有记忆
    """
    service = MemoryService(db)
    result = await service.clear_session_memory(session_id)

    return {"message": "记忆已清空", "deleted": result}


@memory_router.post("/sessions/{session_id}/extract")
async def auto_extract_memory(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    从最近消息中自动提取记忆
    """
    service = MemoryService(db)
    result = await service.auto_extract_from_messages(session_id)

    return result


@memory_router.get("/cross-session/{project_path:path}/retrieve", response_model=List[RetrievedKnowledgeResponse])
async def retrieve_cross_session_knowledge(
    project_path: str,
    query: str = Query("", description="检索查询，空则返回全部"),
    top_k: int = Query(5, ge=1, le=50),
    knowledge_type: Optional[str] = Query(None, description="知识类型筛选"),
    db: AsyncSession = Depends(get_db)
):
    """
    跨会话检索相关知识
    """
    service = MemoryService(db)
    results = await service.retrieve_cross_session_knowledge(project_path, query, top_k)

    return [
        RetrievedKnowledgeResponse(
            id=r.id,
            knowledge_type=r.knowledge_type,
            content=r.content,
            relevance_score=r.relevance_score,
            use_count=r.use_count,
            created_at=r.created_at,
        )
        for r in results
    ]


@memory_router.post("/cross-session/store", response_model=RetrievedKnowledgeResponse)
async def store_cross_session_knowledge(
    body: CrossSessionKnowledgeCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    存储跨会话知识
    """
    service = MemoryService(db)
    knowledge = await service.store_cross_session_knowledge(
        project_path=body.project_path,
        knowledge_type=body.knowledge_type,
        content=body.content,
    )

    return RetrievedKnowledgeResponse(
        id=knowledge.id,
        knowledge_type=knowledge.knowledge_type,
        content=knowledge.content,
        relevance_score=knowledge.relevance_score,
        use_count=knowledge.use_count,
        created_at=knowledge.created_at,
    )


@memory_router.post("/cross-session/{knowledge_id}/feedback")
async def feedback_knowledge(
    knowledge_id: str,
    helpful: bool = Query(..., description="是否有帮助"),
    db: AsyncSession = Depends(get_db)
):
    """
    提供知识检索反馈
    """
    from app.memory.cross_session import CrossSessionMemory
    mgr = CrossSessionMemory(db)
    updated = await mgr.update_relevance(knowledge_id, helpful)

    if not updated:
        raise HTTPException(status_code=404, detail="知识不存在")

    return {
        "message": "反馈已记录",
        "new_score": updated.relevance_score,
    }


@memory_router.delete("/cross-session/{knowledge_id}")
async def delete_cross_session_knowledge(knowledge_id: str, db: AsyncSession = Depends(get_db)):
    """
    删除跨会话知识
    """
    from app.memory.cross_session import CrossSessionMemory
    mgr = CrossSessionMemory(db)
    deleted = await mgr.delete(knowledge_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="知识不存在")

    return {"message": "删除成功"}


@memory_router.get("/cross-session/{project_path:path}/stats")
async def get_cross_session_stats(project_path: str, db: AsyncSession = Depends(get_db)):
    """
    获取项目跨会话知识统计
    """
    from app.memory.cross_session import CrossSessionMemory
    mgr = CrossSessionMemory(db)
    stats = await mgr.get_statistics(project_path)

    return stats
