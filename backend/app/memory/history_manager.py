"""
第三层记忆：历史管理器 (History Manager)

管理完整对话历史的摘要和压缩
支持时间范围检索（最近 N 轮 / 今天 / 本周）
按需加载，通过摘要压缩管理完整历史
"""
import logging
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta

from sqlalchemy import select, delete, update, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import MemorySummary
from app.models.chat import ChatMessage

logger = logging.getLogger("agenthub.memory.history")


class HistoryManager:
    """
    历史消息管理器

    负责：
    - 管理对话历史的摘要
    - 支持时间范围检索
    - 与压缩器协同工作
    """

    def __init__(self, db: AsyncSession):
        """
        初始化历史管理器

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get_summaries(
        self, session_id: str, active_only: bool = True
    ) -> List[MemorySummary]:
        """
        获取会话的所有摘要

        Args:
            session_id: 会话 ID
            active_only: 是否只返回激活状态的摘要

        Returns:
            MemorySummary 对象列表
        """
        query = select(MemorySummary).where(MemorySummary.session_id == session_id)
        if active_only:
            query = query.where(MemorySummary.is_active == True)
        query = query.order_by(MemorySummary.summary_range_start)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_summary_by_range(
        self, session_id: str, range_start: int, range_end: int
    ) -> Optional[MemorySummary]:
        """
        获取指定范围的摘要

        Args:
            session_id: 会话 ID
            range_start: 范围起始
            range_end: 范围结束

        Returns:
            MemorySummary 对象或 None
        """
        result = await self.db.execute(
            select(MemorySummary).where(
                and_(
                    MemorySummary.session_id == session_id,
                    MemorySummary.summary_range_start == range_start,
                    MemorySummary.summary_range_end == range_end,
                )
            )
        )
        return result.scalar_one_or_none()

    async def create_summary(
        self,
        session_id: str,
        range_start: int,
        range_end: int,
        summary_content: str,
        key_points: Optional[List[str]] = None,
        tokens_used: int = 0,
        compression_type: str = "light",
    ) -> MemorySummary:
        """
        创建新的摘要

        Args:
            session_id: 会话 ID
            range_start: 范围起始
            range_end: 范围结束
            summary_content: 摘要内容
            key_points: 关键点列表
            tokens_used: 使用的 token 数量
            compression_type: 压缩类型（light/deep）

        Returns:
            创建的 MemorySummary 对象
        """
        summary = MemorySummary(
            session_id=session_id,
            summary_range_start=range_start,
            summary_range_end=range_end,
            summary_content=summary_content,
            key_points=key_points or [],
            tokens_used=tokens_used,
            compression_type=compression_type,
        )
        self.db.add(summary)
        await self.db.commit()
        await self.db.refresh(summary)
        logger.info(
            f"Created summary for session {session_id}: "
            f"range [{range_start}, {range_end}], type={compression_type}"
        )
        return summary

    async def deactivate_old_summaries(
        self, session_id: str, before_range_start: int
    ) -> int:
        """
        停用指定范围之前的旧摘要

        Args:
            session_id: 会话 ID
            before_range_start: 范围起始阈值

        Returns:
            停用的摘要数量
        """
        result = await self.db.execute(
            update(MemorySummary)
            .where(
                and_(
                    MemorySummary.session_id == session_id,
                    MemorySummary.summary_range_start < before_range_start,
                )
            )
            .values(is_active=False)
        )
        await self.db.commit()
        return result.rowcount

    async def delete_summary(self, summary_id: str) -> bool:
        """
        删除摘要

        Args:
            summary_id: 摘要 ID

        Returns:
            是否删除成功
        """
        result = await self.db.execute(
            delete(MemorySummary).where(MemorySummary.id == summary_id)
        )
        await self.db.commit()
        return result.rowcount > 0

    async def delete_all_summaries(self, session_id: str) -> int:
        """
        删除会话的所有摘要

        Args:
            session_id: 会话 ID

        Returns:
            删除的摘要数量
        """
        result = await self.db.execute(
            delete(MemorySummary).where(MemorySummary.session_id == session_id)
        )
        await self.db.commit()
        return result.rowcount

    async def get_message_count(self, session_id: str) -> int:
        """
        获取会话的消息数量

        Args:
            session_id: 会话 ID

        Returns:
            消息数量
        """
        result = await self.db.execute(
            select(ChatMessage).where(ChatMessage.session_id == session_id)
        )
        messages = result.scalars().all()
        return len(messages)

    async def get_messages_in_range(
        self, session_id: str, start: int, end: int
    ) -> List[ChatMessage]:
        """
        获取指定范围的消息

        Args:
            session_id: 会话 ID
            start: 起始序号（包含）
            end: 结束序号（包含）

        Returns:
            ChatMessage 对象列表
        """
        result = await self.db.execute(
            select(ChatMessage)
            .where(
                and_(
                    ChatMessage.session_id == session_id,
                    ChatMessage.seq >= start,
                    ChatMessage.seq <= end,
                )
            )
            .order_by(ChatMessage.seq)
        )
        return list(result.scalars().all())

    async def get_recent_messages(
        self, session_id: str, limit: int = 20
    ) -> List[ChatMessage]:
        """
        获取最近 N 条消息

        Args:
            session_id: 会话 ID
            limit: 消息数量限制

        Returns:
            ChatMessage 对象列表
        """
        result = await self.db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.seq.desc())
            .limit(limit)
        )
        messages = result.scalars().all()
        return list(reversed(messages))

    async def get_messages_today(self, session_id: str) -> List[ChatMessage]:
        """
        获取今天的消息

        Args:
            session_id: 会话 ID

        Returns:
            ChatMessage 对象列表
        """
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await self.db.execute(
            select(ChatMessage)
            .where(
                and_(
                    ChatMessage.session_id == session_id,
                    ChatMessage.created_at >= today_start,
                )
            )
            .order_by(ChatMessage.seq)
        )
        return list(result.scalars().all())

    async def get_messages_this_week(self, session_id: str) -> List[ChatMessage]:
        """
        获取本周的消息

        Args:
            session_id: 会话 ID

        Returns:
            ChatMessage 对象列表
        """
        week_start = datetime.utcnow() - timedelta(days=datetime.utcnow().weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        result = await self.db.execute(
            select(ChatMessage)
            .where(
                and_(
                    ChatMessage.session_id == session_id,
                    ChatMessage.created_at >= week_start,
                )
            )
            .order_by(ChatMessage.seq)
        )
        return list(result.scalars().all())

    def format_messages_for_summary(
        self, messages: List[ChatMessage]
    ) -> str:
        """
        格式化消息列表用于摘要生成

        Args:
            messages: ChatMessage 对象列表

        Returns:
            格式化的消息字符串
        """
        lines = []
        for msg in messages:
            role_label = {
                "user": "用户",
                "agent": f"[{msg.sender}]",
                "system": "[系统]"
            }.get(msg.role, msg.role)

            content = msg.content[:500]
            if len(msg.content) > 500:
                content += "..."
            lines.append(f"{role_label}: {content}")

        return "\n".join(lines)

    def messages_to_dict(self, messages: List[ChatMessage]) -> List[Dict[str, Any]]:
        """
        将消息列表转换为字典格式

        Args:
            messages: ChatMessage 对象列表

        Returns:
            消息字典列表
        """
        return [
            {
                "id": msg.id,
                "seq": msg.seq,
                "role": msg.role,
                "sender": msg.sender,
                "content": msg.content,
                "created_at": msg.created_at.isoformat() if msg.created_at else None,
            }
            for msg in messages
        ]

    def estimate_message_tokens(self, messages: List[ChatMessage]) -> int:
        """
        估算消息列表的 token 数量

        Args:
            messages: ChatMessage 对象列表

        Returns:
            估算的 token 数量
        """
        total_chars = sum(len(msg.content) for msg in messages)
        return total_chars // 2

    async def get_context_summary(
        self, session_id: str
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        获取用于构建上下文的摘要信息

        整合所有活跃摘要和最近消息

        Args:
            session_id: 会话 ID

        Returns:
            (上下文项列表, 总 token 数)
        """
        context_items = []
        total_tokens = 0

        summaries = await self.get_summaries(session_id, active_only=True)
        for summary in summaries:
            context_items.append({
                "type": "summary",
                "range": f"[{summary.summary_range_start}, {summary.summary_range_end}]",
                "content": summary.summary_content,
                "key_points": summary.key_points,
                "tokens": summary.tokens_used,
            })
            total_tokens += summary.tokens_used

        recent = await self.get_recent_messages(session_id, limit=10)
        if recent:
            recent_tokens = self.estimate_message_tokens(recent)
            context_items.append({
                "type": "recent",
                "range": f"[{recent[0].seq}, {recent[-1].seq}]",
                "content": self.format_messages_for_summary(recent),
                "tokens": recent_tokens,
            })
            total_tokens += recent_tokens

        return context_items, total_tokens
