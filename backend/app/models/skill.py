"""
Skills 数据模型：可复用的 Agent 技能定义

Skills 是高于 Tool 的行为模式，包含：
- 名称、描述、触发条件
- 系统提示模板（注入到 Agent 的 system prompt）
- 关联的 Agent 类型
- 参数 schema
"""
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import String, Text, Integer, Boolean, DateTime, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Skill(Base):
    """技能定义表"""
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String, default="general", index=True)

    # 触发条件
    trigger_keywords: Mapped[Any] = mapped_column(JSON, default=list, comment="触发关键词列表")
    trigger_patterns: Mapped[Any] = mapped_column(JSON, default=list, comment="触发正则模式列表")
    agent_types: Mapped[Any] = mapped_column(JSON, default=list, comment="适用的 Agent 类型列表，空=全部")

    # 技能内容
    system_prompt_template: Mapped[str] = mapped_column(Text, nullable=False, comment="系统提示模板，支持 {variables} 占位符")
    output_format: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="输出格式要求")
    parameters_schema: Mapped[Any] = mapped_column(JSON, default=dict, comment="参数 JSON Schema")

    # 元数据
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否内置技能")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    priority: Mapped[int] = mapped_column(Integer, default=0, comment="优先级，越高越优先匹配")
    usage_count: Mapped[int] = mapped_column(Integer, default=0, comment="使用次数")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, onupdate=lambda: datetime.now(timezone.utc), nullable=True)

    __table_args__ = (
        Index('idx_skill_category_enabled', 'category', 'is_enabled'),
    )
