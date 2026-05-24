"""
第一层记忆：身份记忆 (Identity Memory)

始终加载，~100 tokens，低成本，永久保留
存储 Agent 角色定义、系统提示、用户偏好
"""
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import MemoryIdentity

logger = logging.getLogger("agenthub.memory.identity")


class IdentityMemory:
    """
    身份记忆管理器

    负责存储和检索会话的身份记忆，包括：
    - Agent 角色定义
    - 系统级指令
    - 用户偏好设置
    """

    def __init__(self, db: AsyncSession):
        """
        初始化身份记忆管理器

        Args:
            db: 数据库会话
        """
        self.db = db

    async def get(self, session_id: str) -> Optional[MemoryIdentity]:
        """
        获取会话的身份记忆

        Args:
            session_id: 会话 ID

        Returns:
            MemoryIdentity 对象或 None
        """
        result = await self.db.execute(
            select(MemoryIdentity).where(MemoryIdentity.session_id == session_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        session_id: str,
        agent_role: str = "",
        system_prompt: str = "",
        user_preferences: Optional[Dict[str, Any]] = None,
    ) -> MemoryIdentity:
        """
        创建新的身份记忆

        Args:
            session_id: 会话 ID
            agent_role: Agent 角色定义
            system_prompt: 系统级指令
            user_preferences: 用户偏好设置

        Returns:
            创建的 MemoryIdentity 对象
        """
        identity = MemoryIdentity(
            session_id=session_id,
            agent_role=agent_role,
            system_prompt=system_prompt,
            user_preferences=user_preferences or {},
        )
        self.db.add(identity)
        await self.db.commit()
        await self.db.refresh(identity)
        logger.info(f"Created identity memory for session: {session_id}")
        return identity

    async def update(
        self,
        session_id: str,
        agent_role: Optional[str] = None,
        system_prompt: Optional[str] = None,
        user_preferences: Optional[Dict[str, Any]] = None,
    ) -> Optional[MemoryIdentity]:
        """
        更新身份记忆

        Args:
            session_id: 会话 ID
            agent_role: Agent 角色定义（可选）
            system_prompt: 系统级指令（可选）
            user_preferences: 用户偏好设置（可选）

        Returns:
            更新后的 MemoryIdentity 对象或 None
        """
        identity = await self.get(session_id)
        if identity is None:
            return None

        if agent_role is not None:
            identity.agent_role = agent_role
        if system_prompt is not None:
            identity.system_prompt = system_prompt
        if user_preferences is not None:
            identity.user_preferences = user_preferences

        identity.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(identity)
        logger.info(f"Updated identity memory for session: {session_id}")
        return identity

    async def upsert(
        self,
        session_id: str,
        agent_role: str = "",
        system_prompt: str = "",
        user_preferences: Optional[Dict[str, Any]] = None,
    ) -> MemoryIdentity:
        """
        创建或更新身份记忆（upsert）

        Args:
            session_id: 会话 ID
            agent_role: Agent 角色定义
            system_prompt: 系统级指令
            user_preferences: 用户偏好设置

        Returns:
            MemoryIdentity 对象
        """
        identity = await self.get(session_id)
        if identity is None:
            return await self.create(session_id, agent_role, system_prompt, user_preferences)
        else:
            return await self.update(session_id, agent_role, system_prompt, user_preferences)

    async def delete(self, session_id: str) -> bool:
        """
        删除会话的身份记忆

        Args:
            session_id: 会话 ID

        Returns:
            是否删除成功
        """
        result = await self.db.execute(
            delete(MemoryIdentity).where(MemoryIdentity.session_id == session_id)
        )
        await self.db.commit()
        return result.rowcount > 0

    async def merge_preferences(
        self, session_id: str, new_preferences: Dict[str, Any]
    ) -> Optional[MemoryIdentity]:
        """
        合并用户偏好设置（增量更新）

        Args:
            session_id: 会话 ID
            new_preferences: 新的偏好设置

        Returns:
            更新后的 MemoryIdentity 对象或 None
        """
        identity = await self.get(session_id)
        if identity is None:
            return None

        current_prefs = identity.user_preferences
        current_prefs.update(new_preferences)
        identity.user_preferences = current_prefs
        identity.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(identity)
        return identity

    def to_context(self, identity: MemoryIdentity) -> str:
        """
        将身份记忆转换为上下文字符串

        用于构建发送给 LLM 的上下文提示

        Args:
            identity: 身份记忆对象

        Returns:
            格式化的上下文字符串
        """
        parts = []

        if identity.agent_role:
            parts.append(f"[Agent角色]\n{identity.agent_role}")

        if identity.system_prompt:
            parts.append(f"[系统指令]\n{identity.system_prompt}")

        prefs = identity.user_preferences
        if prefs:
            pref_str = "\n".join([f"- {k}: {v}" for k, v in prefs.items()])
            parts.append(f"[用户偏好]\n{pref_str}")

        return "\n\n".join(parts) if parts else ""

    def estimate_tokens(self, identity: MemoryIdentity) -> int:
        """
        估算身份记忆的 token 数量

        简单估算：中文约 2 字符/token，英文约 4 字符/token

        Args:
            identity: 身份记忆对象

        Returns:
            估算的 token 数量
        """
        content = self.to_context(identity)
        return len(content) // 2

    async def list_by_project(
        self, project_path: str, identities: List[MemoryIdentity]
    ) -> List[MemoryIdentity]:
        """
        根据项目路径筛选身份记忆（用于跨会话场景）

        Args:
            project_path: 项目路径
            identities: 身份记忆列表

        Returns:
            匹配的身份记忆列表
        """
        project_prefs = [
            i for i in identities
            if project_path in str(i.user_preferences.get("project_path", ""))
        ]
        return project_prefs
