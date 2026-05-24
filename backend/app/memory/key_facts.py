"""
第二层记忆：关键事实 (Key Facts)

会话超过 3 轮时自动激活，~500 tokens
存储项目配置、用户偏好、本次会话的关键约束
支持增量更新和重要性评分
"""
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

from sqlalchemy import select, delete, update, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import MemoryKeyFact

logger = logging.getLogger("agenthub.memory.keyfacts")


class KeyFactsManager:
    """
    关键事实管理器

    负责存储和检索会话的关键事实，包括：
    - 项目配置信息
    - 用户偏好设置
    - 会话关键约束
    """

    def __init__(self, db: AsyncSession):
        """
        初始化关键事实管理器

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get(self, fact_id: str) -> Optional[MemoryKeyFact]:
        """
        根据 ID 获取关键事实

        Args:
            fact_id: 事实 ID

        Returns:
            MemoryKeyFact 对象或 None
        """
        result = await self.db.execute(
            select(MemoryKeyFact).where(MemoryKeyFact.id == fact_id)
        )
        return result.scalar_one_or_none()

    async def get_by_session(self, session_id: str) -> List[MemoryKeyFact]:
        """
        获取会话的所有关键事实

        Args:
            session_id: 会话 ID

        Returns:
            MemoryKeyFact 对象列表
        """
        result = await self.db.execute(
            select(MemoryKeyFact)
            .where(MemoryKeyFact.session_id == session_id)
            .order_by(MemoryKeyFact.importance.desc(), MemoryKeyFact.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_key(self, session_id: str, fact_key: str) -> Optional[MemoryKeyFact]:
        """
        根据会话和键名获取特定事实

        Args:
            session_id: 会话 ID
            fact_key: 事实键名

        Returns:
            MemoryKeyFact 对象或 None
        """
        result = await self.db.execute(
            select(MemoryKeyFact).where(
                and_(
                    MemoryKeyFact.session_id == session_id,
                    MemoryKeyFact.fact_key == fact_key
                )
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        session_id: str,
        fact_key: str,
        fact_value: str,
        importance: int = 5,
    ) -> MemoryKeyFact:
        """
        创建新的关键事实

        Args:
            session_id: 会话 ID
            fact_key: 事实键名（如 "project_framework", "coding_style"）
            fact_value: 事实值
            importance: 重要性评分（1-10），默认 5

        Returns:
            创建的 MemoryKeyFact 对象
        """
        fact = MemoryKeyFact(
            session_id=session_id,
            fact_key=fact_key,
            fact_value=fact_value,
            importance=min(10, max(1, importance)),
        )
        self.db.add(fact)
        await self.db.commit()
        await self.db.refresh(fact)
        logger.info(f"Created key fact for session {session_id}: {fact_key}")
        return fact

    async def upsert(
        self,
        session_id: str,
        fact_key: str,
        fact_value: str,
        importance: int = 5,
    ) -> MemoryKeyFact:
        """
        创建或更新关键事实（upsert）

        Args:
            session_id: 会话 ID
            fact_key: 事实键名
            fact_value: 事实值
            importance: 重要性评分（1-10）

        Returns:
            MemoryKeyFact 对象
        """
        existing = await self.get_by_key(session_id, fact_key)
        if existing:
            existing.fact_value = fact_value
            existing.importance = min(10, max(1, importance))
            existing.last_accessed = datetime.utcnow()
            existing.access_count += 1
            await self.db.commit()
            await self.db.refresh(existing)
            return existing
        else:
            return await self.create(session_id, fact_key, fact_value, importance)

    async def update_value(self, fact_id: str, fact_value: str) -> Optional[MemoryKeyFact]:
        """
        更新事实值

        Args:
            fact_id: 事实 ID
            fact_value: 新的事实值

        Returns:
            更新后的 MemoryKeyFact 对象或 None
        """
        fact = await self.get(fact_id)
        if fact is None:
            return None

        fact.fact_value = fact_value
        fact.last_accessed = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(fact)
        return fact

    async def update_importance(self, fact_id: str, importance: int) -> Optional[MemoryKeyFact]:
        """
        更新事实的重要性评分

        Args:
            fact_id: 事实 ID
            importance: 新的重要性评分（1-10）

        Returns:
            更新后的 MemoryKeyFact 对象或 None
        """
        fact = await self.get(fact_id)
        if fact is None:
            return None

        fact.importance = min(10, max(1, importance))
        await self.db.commit()
        await self.db.refresh(fact)
        return fact

    async def delete(self, fact_id: str) -> bool:
        """
        删除关键事实

        Args:
            fact_id: 事实 ID

        Returns:
            是否删除成功
        """
        result = await self.db.execute(
            delete(MemoryKeyFact).where(MemoryKeyFact.id == fact_id)
        )
        await self.db.commit()
        return result.rowcount > 0

    async def delete_by_session(self, session_id: str) -> int:
        """
        删除会话的所有关键事实

        Args:
            session_id: 会话 ID

        Returns:
            删除的事实数量
        """
        result = await self.db.execute(
            delete(MemoryKeyFact).where(MemoryKeyFact.session_id == session_id)
        )
        await self.db.commit()
        return result.rowcount

    async def record_access(self, fact_id: str) -> Optional[MemoryKeyFact]:
        """
        记录事实被访问

        更新 last_accessed 和 access_count

        Args:
            fact_id: 事实 ID

        Returns:
            更新后的 MemoryKeyFact 对象或 None
        """
        fact = await self.get(fact_id)
        if fact is None:
            return None

        fact.last_accessed = datetime.utcnow()
        fact.access_count += 1
        await self.db.commit()
        return fact

    async def get_top_facts(
        self, session_id: str, limit: int = 10
    ) -> List[MemoryKeyFact]:
        """
        获取最重要的 N 个关键事实

        Args:
            session_id: 会话 ID
            limit: 返回数量限制

        Returns:
            按重要性排序的 MemoryKeyFact 列表
        """
        result = await self.db.execute(
            select(MemoryKeyFact)
            .where(MemoryKeyFact.session_id == session_id)
            .order_by(MemoryKeyFact.importance.desc(), MemoryKeyFact.access_count.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_recently_accessed(
        self, session_id: str, limit: int = 10
    ) -> List[MemoryKeyFact]:
        """
        获取最近访问的关键事实

        Args:
            session_id: 会话 ID
            limit: 返回数量限制

        Returns:
            按最后访问时间排序的 MemoryKeyFact 列表
        """
        result = await self.db.execute(
            select(MemoryKeyFact)
            .where(MemoryKeyFact.session_id == session_id)
            .order_by(MemoryKeyFact.last_accessed.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    def to_context(self, facts: List[MemoryKeyFact]) -> str:
        """
        将关键事实列表转换为上下文字符串

        Args:
            facts: MemoryKeyFact 对象列表

        Returns:
            格式化的上下文字符串
        """
        if not facts:
            return ""

        parts = ["[关键事实]"]
        for fact in facts:
            importance_indicator = "★" * fact.importance
            parts.append(f"- [{importance_indicator}] {fact.fact_key}: {fact.fact_value}")

        return "\n".join(parts)

    def estimate_tokens(self, facts: List[MemoryKeyFact]) -> int:
        """
        估算关键事实的 token 数量

        Args:
            facts: MemoryKeyFact 对象列表

        Returns:
            估算的 token 数量
        """
        content = self.to_context(facts)
        return len(content) // 2

    async def bulk_create(
        self,
        session_id: str,
        facts_data: List[Dict[str, Any]],
    ) -> List[MemoryKeyFact]:
        """
        批量创建关键事实

        Args:
            session_id: 会话 ID
            facts_data: 事实数据列表，每个元素包含 fact_key, fact_value, importance

        Returns:
            创建的 MemoryKeyFact 对象列表
        """
        created = []
        for data in facts_data:
            fact = MemoryKeyFact(
                session_id=session_id,
                fact_key=data["fact_key"],
                fact_value=data.get("fact_value", ""),
                importance=min(10, max(1, data.get("importance", 5))),
            )
            self.db.add(fact)
            created.append(fact)

        await self.db.commit()
        for fact in created:
            await self.db.refresh(fact)

        logger.info(f"Bulk created {len(created)} key facts for session: {session_id}")
        return created

    async def auto_extract_from_message(
        self, session_id: str, message: str, role: str
    ) -> List[MemoryKeyFact]:
        """
        从消息中自动提取关键事实（简化版）

        目前支持简单的模式匹配：
        - 用户偏好：包含"我偏好"、"我喜欢"、"请用"等
        - 项目配置：包含"项目用"、"使用"等技术术语
        - 关键约束：包含"必须"、"不要"、"禁止"等

        Args:
            session_id: 会话 ID
            message: 消息内容
            role: 消息角色

        Returns:
            提取的关键事实列表
        """
        extracted = []
        lines = message.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if any(kw in line for kw in ["偏好", "喜欢", "请用", "使用"]):
                key = "user_preference"
                if "框架" in line or "framework" in line.lower():
                    key = "project_framework"
                elif "语言" in line or "language" in line.lower():
                    key = "preferred_language"

                extracted.append(await self.upsert(session_id, key, line, importance=7))

            elif any(kw in line for kw in ["必须", "不要", "禁止", "应该"]):
                extracted.append(await self.upsert(session_id, "constraint", line, importance=8))

            elif any(kw in line for kw in ["项目", "代码", "模块", "组件"]):
                if ":" in line or "-" in line:
                    extracted.append(await self.upsert(session_id, "project_info", line, importance=6))

        return extracted
