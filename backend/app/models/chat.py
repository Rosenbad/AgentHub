"""
聊天数据模型：ChatSession / ChatMessage / ShareToken
"""
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ChatSession(Base):
    """聊天会话"""
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(256), nullable=False, default="新对话")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="single")  # single / group
    agents: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON list of agent types
    agent_configs_str: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON array of per-agent configs
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan",
                            order_by="ChatMessage.seq")

    @property
    def agent_list(self) -> list:
        return json.loads(self.agents)

    @agent_list.setter
    def agent_list(self, value: list):
        self.agents = json.dumps(value, ensure_ascii=False)

    @property
    def agent_configs_list(self) -> list:
        """每个 agent 位置的配置，与 agent_list 索引对应。空对象 {} 表示使用默认值。"""
        return json.loads(self.agent_configs_str)

    @agent_configs_list.setter
    def agent_configs_list(self, value: list):
        self.agent_configs_str = json.dumps(value, ensure_ascii=False)


class ChatMessage(Base):
    """聊天消息"""
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("chat_sessions.id"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 消息序号
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user / agent / system
    sender: Mapped[str] = mapped_column(String(64), nullable=False, default="")  # 发送者（agent_type 或 "user"）
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    metadata_json: Mapped[str] = mapped_column(Text, nullable=True)  # 附加元数据（JSON）
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("ChatSession", back_populates="messages")

    @property
    def meta(self):
        if self.metadata_json:
            return json.loads(self.metadata_json)
        return {}

    @meta.setter
    def meta(self, value):
        self.metadata_json = json.dumps(value, ensure_ascii=False) if value else None


class ShareToken(Base):
    """会话分享令牌"""
    __tablename__ = "share_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("chat_sessions.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
