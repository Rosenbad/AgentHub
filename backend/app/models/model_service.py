import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime, Float, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ModelService(Base):
    __tablename__ = "model_services"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    service_type: Mapped[str] = mapped_column(String(32), nullable=False, default="ollama")  # ollama / openai_compatible
    base_url: Mapped[str] = mapped_column(String(512), nullable=False, default="http://localhost:11434")
    api_key: Mapped[str] = mapped_column(String(512), nullable=True, default="")
    default_model: Mapped[str] = mapped_column(String(128), nullable=True, default="")
    description: Mapped[str] = mapped_column(Text, nullable=True, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    bindings = relationship("AgentModelBinding", back_populates="model_service", cascade="all, delete-orphan")


class AgentModelBinding(Base):
    __tablename__ = "agent_model_bindings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_type: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    model_service_id: Mapped[str] = mapped_column(String(36), ForeignKey("model_services.id"), nullable=False)
    override_model: Mapped[str] = mapped_column(String(128), nullable=True)
    override_temperature: Mapped[float] = mapped_column(Float, nullable=True)
    override_max_tokens: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    model_service = relationship("ModelService", back_populates="bindings")
