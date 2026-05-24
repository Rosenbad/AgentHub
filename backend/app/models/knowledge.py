"""
知识库数据模型：ProjectKnowledge 和 ProjectContextSnapshot
"""
from datetime import datetime, timezone
from typing import List, Optional, Any

from sqlalchemy import String, Text, Integer, DateTime, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ProjectKnowledge(Base):
    """项目知识库表"""
    __tablename__ = "project_knowledge"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_path: Mapped[str] = mapped_column(String, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    file_references: Mapped[Any] = mapped_column(JSON, default=list)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    total_chunks: Mapped[int] = mapped_column(Integer, default=1)
    embedding: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    relevance_tags: Mapped[Any] = mapped_column(JSON, default=list)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="知识过期时间，NULL 表示永不过期")
    trust_score: Mapped[int] = mapped_column(Integer, default=5, comment="可信度评分 1-10，越高越可信")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, onupdate=lambda: datetime.now(timezone.utc), nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index('idx_project_category', 'project_path', 'category'),
        Index('idx_project_relevance_tags', 'project_path', 'relevance_tags'),
    )


class ProjectContextSnapshot(Base):
    """项目上下文快照表"""
    __tablename__ = "project_context_snapshot"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_path: Mapped[str] = mapped_column(String, index=True, nullable=False)
    snapshot_content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index('idx_project_snapshot_version', 'project_path', 'version'),
    )


class ContextInjectionLog(Base):
    """上下文注入日志表"""
    __tablename__ = "context_injection_log"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_path: Mapped[str] = mapped_column(String, index=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String, nullable=False)
    task_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    injected_knowledge_ids: Mapped[Any] = mapped_column(JSON, default=list)
    confidence: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index('idx_injection_agent_time', 'agent_type', 'created_at'),
    )
