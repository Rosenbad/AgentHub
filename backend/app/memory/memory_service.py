"""
记忆服务 (Memory Service)

整合三层记忆系统的统一服务接口
提供统一的上下文构建和记忆管理功能
"""
import logging
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatMessage
from app.models.memory import (
    MemoryIdentity,
    MemoryKeyFact,
    MemorySummary,
    MemoryCrossSession,
)
from app.memory.identity_memory import IdentityMemory
from app.memory.key_facts import KeyFactsManager
from app.memory.history_manager import HistoryManager
from app.memory.cross_session import CrossSessionMemory, RetrievedKnowledge
from app.memory.compressor import ContextCompressor, CompressedContext

logger = logging.getLogger("agenthub.memory.service")


@dataclass
class LayeredContext:
    """分层上下文"""
    identity: Optional[MemoryIdentity]
    facts: List[MemoryKeyFact]
    summary: Optional[MemorySummary]
    recent_messages: List[ChatMessage]
    total_tokens: int
    layer_status: Dict[str, str]


@dataclass
class CompressionResult:
    """压缩结果"""
    success: bool
    compression_type: str
    original_count: int
    compressed_count: int
    tokens_saved: int
    summary_id: Optional[str]


class MemoryService:
    """
    统一记忆服务

    整合三层记忆系统，提供：
    - 分层上下文构建
    - 自动压缩管理
    - 跨会话知识复用
    - 统一的状态查询
    """

    KEYFACTS_AUTO_ACTIVATE_THRESHOLD = 3

    def __init__(self, db: AsyncSession):
        """
        初始化记忆服务

        Args:
            db: 数据库会话
        """
        self.db = db
        self.identity_mgr = IdentityMemory(db)
        self.facts_mgr = KeyFactsManager(db)
        self.history_mgr = HistoryManager(db)
        self.cross_session_mgr = CrossSessionMemory(db)
        self.compressor = ContextCompressor()

    async def get_layered_context(self, session_id: str) -> LayeredContext:
        """
        获取分层上下文

        自动判断哪些层应该激活并加载相应数据

        Args:
            session_id: 会话 ID

        Returns:
            LayeredContext 对象
        """
        layer_status = {}

        identity = await self.identity_mgr.get(session_id)
        layer_status["identity"] = "active" if identity else "empty"

        message_count = await self.history_mgr.get_message_count(session_id)
        if message_count >= self.KEYFACTS_AUTO_ACTIVATE_THRESHOLD:
            facts = await self.facts_mgr.get_by_session(session_id)
            layer_status["facts"] = f"active ({len(facts)} items)"
        else:
            facts = []
            layer_status["facts"] = f"inactive (msg count: {message_count})"

        summaries = await self.history_mgr.get_summaries(session_id)
        latest_summary = summaries[-1] if summaries else None
        layer_status["summary"] = "active" if latest_summary else "none"

        recent_messages = await self.history_mgr.get_recent_messages(session_id, limit=20)
        total_tokens = self.compressor.estimate_tokens(
            " ".join(msg.content for msg in recent_messages)
        )

        return LayeredContext(
            identity=identity,
            facts=facts,
            summary=latest_summary,
            recent_messages=recent_messages,
            total_tokens=total_tokens,
            layer_status=layer_status,
        )

    async def build_context_for_llm(
        self,
        session_id: str,
        include_history: bool = True,
        max_history_tokens: int = 2000,
    ) -> str:
        """
        构建发送给 LLM 的完整上下文

        Args:
            session_id: 会话 ID
            include_history: 是否包含历史消息
            max_history_tokens: 历史消息最大 token 数

        Returns:
            完整的上下文字符串
        """
        context_parts = []

        layered = await self.get_layered_context(session_id)

        if layered.identity:
            identity_ctx = self.identity_mgr.to_context(layered.identity)
            if identity_ctx:
                context_parts.append(identity_ctx)

        if layered.facts:
            facts_ctx = self.facts_mgr.to_context(layered.facts)
            if facts_ctx:
                context_parts.append(facts_ctx)

        if include_history:
            should_compress, comp_type = self.compressor.should_compress(
                layered.recent_messages,
                layered.total_tokens,
            )

            if should_compress:
                if comp_type == "light":
                    compressed = self.compressor.compress_light(layered.recent_messages)
                elif comp_type == "deep":
                    compressed = self.compressor.compress_deep(layered.recent_messages)
                else:
                    compressed = self.compressor.compress_emergency(
                        layered.recent_messages, max_history_tokens
                    )

                context = self.compressor.build_context_prompt(
                    layered.identity,
                    layered.facts[:10],
                    compressed,
                    max_history_tokens,
                )
            else:
                history_text = self.history_mgr.format_messages_for_summary(
                    layered.recent_messages
                )
                context_parts.append("=== 对话历史 ===\n" + history_text)

                context = "\n\n".join(context_parts)
        else:
            context = "\n\n".join(context_parts)

        return context

    async def compress_session(
        self,
        session_id: str,
        compression_type: str = "auto"
    ) -> CompressionResult:
        """
        手动触发会话压缩

        Args:
            session_id: 会话 ID
            compression_type: 压缩类型（auto/light/deep/emergency）

        Returns:
            CompressionResult 对象
        """
        messages = await self.history_mgr.get_recent_messages(session_id, limit=100)
        if not messages:
            return CompressionResult(
                success=False,
                compression_type=compression_type,
                original_count=0,
                compressed_count=0,
                tokens_saved=0,
                summary_id=None,
            )

        original_tokens = self.compressor.estimate_tokens(
            " ".join(msg.content for msg in messages)
        )

        if compression_type == "auto":
            should_compress, auto_type = self.compressor.should_compress(
                messages, original_tokens
            )
            if not should_compress:
                return CompressionResult(
                    success=False,
                    compression_type="none",
                    original_count=len(messages),
                    compressed_count=len(messages),
                    tokens_saved=0,
                    summary_id=None,
                )
            compression_type = auto_type

        if compression_type == "light":
            compressed = self.compressor.compress_light(messages)
        elif compression_type == "deep":
            compressed = self.compressor.compress_deep(messages)
        elif compression_type == "emergency":
            compressed = self.compressor.compress_emergency(messages)
        else:
            compressed = self.compressor.compress_light(messages)

        summary = await self.history_mgr.create_summary(
            session_id=session_id,
            range_start=messages[0].seq,
            range_end=messages[-1].seq,
            summary_content=compressed.content,
            key_points=compressed.key_points,
            tokens_used=compressed.tokens_used,
            compression_type=compression_type,
        )

        tokens_saved = original_tokens - compressed.tokens_used

        return CompressionResult(
            success=True,
            compression_type=compression_type,
            original_count=compressed.original_count,
            compressed_count=compressed.compressed_count,
            tokens_saved=tokens_saved,
            summary_id=summary.id,
        )

    async def add_key_fact(
        self,
        session_id: str,
        fact_key: str,
        fact_value: str,
        importance: int = 5
    ) -> MemoryKeyFact:
        """
        添加关键事实

        Args:
            session_id: 会话 ID
            fact_key: 事实键名
            fact_value: 事实值
            importance: 重要性评分（1-10）

        Returns:
            创建的 MemoryKeyFact 对象
        """
        return await self.facts_mgr.upsert(
            session_id=session_id,
            fact_key=fact_key,
            fact_value=fact_value,
            importance=importance,
        )

    async def update_identity(
        self,
        session_id: str,
        agent_role: Optional[str] = None,
        system_prompt: Optional[str] = None,
        user_preferences: Optional[Dict[str, Any]] = None,
    ) -> MemoryIdentity:
        """
        更新身份记忆

        Args:
            session_id: 会话 ID
            agent_role: Agent 角色定义
            system_prompt: 系统级指令
            user_preferences: 用户偏好

        Returns:
            MemoryIdentity 对象
        """
        return await self.identity_mgr.upsert(
            session_id=session_id,
            agent_role=agent_role or "",
            system_prompt=system_prompt or "",
            user_preferences=user_preferences,
        )

    async def retrieve_cross_session_knowledge(
        self,
        project_path: str,
        query: str,
        top_k: int = 5,
    ) -> List[RetrievedKnowledge]:
        """
        检索跨会话知识

        Args:
            project_path: 项目路径
            query: 查询文本
            top_k: 返回数量限制

        Returns:
            RetrievedKnowledge 对象列表
        """
        return await self.cross_session_mgr.retrieve_relevant(
            project_path=project_path,
            query=query,
            top_k=top_k,
        )

    async def store_cross_session_knowledge(
        self,
        project_path: str,
        knowledge_type: str,
        content: str,
    ) -> MemoryCrossSession:
        """
        存储跨会话知识

        Args:
            project_path: 项目路径
            knowledge_type: 知识类型
            content: 知识内容

        Returns:
            创建的 MemoryCrossSession 对象
        """
        return await self.cross_session_mgr.store_knowledge(
            project_path=project_path,
            knowledge_type=knowledge_type,
            content=content,
        )

    async def get_session_memory_stats(self, session_id: str) -> Dict[str, Any]:
        """
        获取会话记忆统计信息

        Args:
            session_id: 会话 ID

        Returns:
            统计信息字典
        """
        message_count = await self.history_mgr.get_message_count(session_id)
        identity = await self.identity_mgr.get(session_id)
        facts = await self.facts_mgr.get_by_session(session_id)
        summaries = await self.history_mgr.get_summaries(session_id)

        total_tokens = self.compressor.estimate_tokens(
            " ".join(f.fact_value for f in facts)
        )

        should_compress, comp_type = self.compressor.should_compress(
            await self.history_mgr.get_recent_messages(session_id),
            total_tokens,
        )

        return {
            "session_id": session_id,
            "message_count": message_count,
            "identity_exists": identity is not None,
            "key_facts_count": len(facts),
            "summaries_count": len(summaries),
            "total_tokens_estimate": total_tokens,
            "should_compress": should_compress,
            "recommended_compression": comp_type,
            "compression_thresholds": {
                "light": self.compressor.LIGHT_THRESHOLD,
                "deep": self.compressor.DEEP_THRESHOLD,
                "emergency": self.compressor.EMERGENCY_THRESHOLD,
            },
        }

    async def clear_session_memory(self, session_id: str) -> Dict[str, int]:
        """
        清空会话的所有记忆

        Args:
            session_id: 会话 ID

        Returns:
            各类型删除数量
        """
        identity_deleted = await self.identity_mgr.delete(session_id)
        facts_deleted = await self.facts_mgr.delete_by_session(session_id)
        summaries_deleted = await self.history_mgr.delete_all_summaries(session_id)

        return {
            "identity": 1 if identity_deleted else 0,
            "facts": facts_deleted,
            "summaries": summaries_deleted,
        }

    async def auto_extract_from_messages(
        self,
        session_id: str,
        project_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        从最近消息中自动提取记忆

        Args:
            session_id: 会话 ID
            project_path: 项目路径（用于跨会话存储）

        Returns:
            提取结果统计
        """
        messages = await self.history_mgr.get_recent_messages(session_id, limit=20)

        extracted_facts = []
        for msg in messages:
            if msg.role == "user":
                facts = await self.facts_mgr.auto_extract_from_message(
                    session_id, msg.content, msg.role
                )
                extracted_facts.extend(facts)

        extracted_knowledge = []
        if project_path:
            msg_contents = [msg.content for msg in messages]
            extracted_knowledge = await self.cross_session_mgr.auto_extract_architecture(
                project_path, msg_contents
            )

        return {
            "facts_extracted": len(extracted_facts),
            "knowledge_extracted": len(extracted_knowledge),
            "total_items": len(extracted_facts) + len(extracted_knowledge),
        }
