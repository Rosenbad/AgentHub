"""
分层记忆系统数据库模型

实现三层记忆架构的数据存储：
- MemoryIdentity: 身份记忆（Agent角色定义、系统提示、用户偏好）
- MemoryKeyFact: 关键事实（项目配置、用户偏好、会话关键约束）
- MemorySummary: 历史摘要（压缩后的对话历史摘要）
- MemoryCrossSession: 跨会话记忆（项目级知识复用）
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from sqlalchemy import String, Text, DateTime, Integer, Boolean, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MemoryIdentity(Base):
    """
    第一层记忆：身份记忆

    始终加载，~100 tokens，低成本，永久保留
    存储 Agent 角色定义、系统级指令、用户偏好
    """
    __tablename__ = "memory_identity"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    agent_role: Mapped[str] = mapped_column(Text, nullable=False, default="")
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    user_preferences_json: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    @property
    def user_preferences(self) -> Dict[str, Any]:
        if self.user_preferences_json:
            return json.loads(self.user_preferences_json)
        return {}

    @user_preferences.setter
    def user_preferences(self, value: Dict[str, Any]):
        self.user_preferences_json = json.dumps(value, ensure_ascii=False) if value else None


class MemoryKeyFact(Base):
    """
    第二层记忆：关键事实

    会话超过 3 轮时自动激活，~500 tokens
    存储项目配置、用户偏好、本次会话的关键约束
    支持增量更新和重要性评分
    """
    __tablename__ = "memory_key_facts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    fact_key: Mapped[str] = mapped_column(String(128), nullable=False)
    fact_value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    importance: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    last_accessed: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    access_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index('ix_key_fact_session_key', 'session_id', 'fact_key', unique=True),
    )


class MemorySummary(Base):
    """
    第三层记忆：历史摘要

    管理压缩后的对话历史，支持时间范围检索
    按需加载，通过摘要压缩管理完整历史
    """
    __tablename__ = "memory_summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    summary_range_start: Mapped[int] = mapped_column(Integer, nullable=False)
    summary_range_end: Mapped[int] = mapped_column(Integer, nullable=False)
    summary_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    key_points_json: Mapped[str] = mapped_column(Text, nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    compression_type: Mapped[str] = mapped_column(String(16), nullable=False, default="light")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    @property
    def key_points(self) -> List[str]:
        if self.key_points_json:
            return json.loads(self.key_points_json)
        return []

    @key_points.setter
    def key_points(self, value: List[str]):
        self.key_points_json = json.dumps(value, ensure_ascii=False) if value else None


class MemoryCrossSession(Base):
    """
    跨会话记忆

    存储项目级知识，支持向量检索（简化版 TF-IDF + 余弦相似度）
    新会话启动时根据项目路径检索相关知识
    """
    __tablename__ = "memory_cross_session"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_path: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    knowledge_type: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    feature_hash: Mapped[str] = mapped_column(Text, nullable=True)
    relevance_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_used: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index('ix_cross_session_project_type', 'project_path', 'knowledge_type'),
    )
