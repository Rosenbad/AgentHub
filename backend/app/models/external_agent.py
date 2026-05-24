"""
外部 Agent 平台模型：持久化 Claude Code / Codex 等 CLI Agent 配置
"""
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class ExternalAgent(Base):
    __tablename__ = "external_agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    adapter_type: Mapped[str] = mapped_column(String(32), nullable=False)  # claude_code / codex / custom
    cli_path: Mapped[str] = mapped_column(String(512), default="")
    working_dir: Mapped[str] = mapped_column(String(512), default="")
    api_key: Mapped[str] = mapped_column(String(512), default="")
    env_vars_json: Mapped[str] = mapped_column(Text, default="{}")
    skill_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="unknown")  # online / offline / unknown
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=_utcnow, onupdate=_utcnow)

    @property
    def env_vars(self) -> dict:
        try:
            return json.loads(self.env_vars_json)
        except (json.JSONDecodeError, TypeError):
            return {}

    @env_vars.setter
    def env_vars(self, value: dict):
        self.env_vars_json = json.dumps(value, ensure_ascii=False)

    @property
    def skill_tags(self) -> list:
        try:
            return json.loads(self.skill_tags_json)
        except (json.JSONDecodeError, TypeError):
            return []

    @skill_tags.setter
    def skill_tags(self, value: list):
        self.skill_tags_json = json.dumps(value, ensure_ascii=False)
