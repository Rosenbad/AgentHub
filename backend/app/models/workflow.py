import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True, default="")
    dag_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    runs = relationship("WorkflowRun", back_populates="workflow", cascade="all, delete-orphan")

    @property
    def dag(self):
        return json.loads(self.dag_json)

    @dag.setter
    def dag(self, value):
        self.dag_json = json.dumps(value, ensure_ascii=False)

    def get_nodes(self):
        return self.dag.get("nodes", [])

    def get_edges(self):
        return self.dag.get("edges", [])


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")  # pending / running / completed / failed
    current_node: Mapped[str] = mapped_column(String(128), nullable=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    workflow = relationship("Workflow", back_populates="runs")

    @property
    def result(self):
        if self.result_json:
            return json.loads(self.result_json)
        return None

    @result.setter
    def result(self, value):
        self.result_json = json.dumps(value, ensure_ascii=False) if value else None
