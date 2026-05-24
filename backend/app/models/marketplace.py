"""
Agent 市场数据模型：AgentTemplate / WorkflowTemplate / TemplateRating
"""
import uuid
from datetime import datetime
from typing import Optional, List, Any

from sqlalchemy import String, Text, DateTime, Integer, Float, Boolean, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AgentTemplate(Base):
    """可复用的 Agent 配置模板"""
    __tablename__ = "agent_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    author: Mapped[str] = mapped_column(String(128), nullable=True)
    tags: Mapped[str] = mapped_column(JSON, nullable=True)

    agent_type: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    skill_tags: Mapped[str] = mapped_column(JSON, nullable=True)

    use_count: Mapped[int] = mapped_column(Integer, default=0)
    rating: Mapped[float] = mapped_column(Float, default=0.0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)

    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)

    config_schema: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_agent_templates_name", "name"),
        Index("ix_agent_templates_agent_type", "agent_type"),
    )


class WorkflowTemplate(Base):
    """预定义的工作流模板（多个 Agent 组合）"""
    __tablename__ = "workflow_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    author: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    tags: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)

    agents: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)
    execution_mode: Mapped[str] = mapped_column(String(32), default="manual")
    pipeline_mode: Mapped[str] = mapped_column(String(32), default="standard")

    parameters: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)
    default_params: Mapped[Optional[str]] = mapped_column(JSON, nullable=True)

    use_count: Mapped[int] = mapped_column(Integer, default=0)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_workflow_templates_name", "name"),
    )


class TemplateRating(Base):
    """模板评分"""
    __tablename__ = "template_ratings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    template_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    template_type: Mapped[str] = mapped_column(String(16), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_template_ratings_template", "template_id"),
    )
