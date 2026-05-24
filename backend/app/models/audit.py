"""
可审计性数据模型：DecisionRecord / ExecutionArtifact / AuditReport / SessionReplay
用于记录 Agent 的决策历史、执行产物和会话回放，实现工作过程完全透明可追溯。
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Float, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class DecisionRecord(Base):
    """Agent 决策记录"""
    __tablename__ = "decision_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    pipeline_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # 决策上下文
    decision_type: Mapped[str] = mapped_column(String(64))
    stage: Mapped[str] = mapped_column(String(32))

    # 决策内容
    trigger_input: Mapped[str] = mapped_column(Text)
    reasoning: Mapped[str] = mapped_column(Text)
    chosen_option: Mapped[str] = mapped_column(Text)
    alternatives_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 决策依据
    evidence_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rules_applied_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Agent 信息
    agent_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    agent_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    artifacts = relationship("ExecutionArtifact", back_populates="decision", cascade="all, delete-orphan")

    @property
    def alternatives(self) -> list:
        if self.alternatives_json:
            return json.loads(self.alternatives_json)
        return []

    @alternatives.setter
    def alternatives(self, value: list):
        self.alternatives_json = json.dumps(value, ensure_ascii=False) if value else None

    @property
    def evidence(self) -> list:
        if self.evidence_json:
            return json.loads(self.evidence_json)
        return []

    @evidence.setter
    def evidence(self, value: list):
        self.evidence_json = json.dumps(value, ensure_ascii=False) if value else None

    @property
    def rules_applied(self) -> list:
        if self.rules_applied_json:
            return json.loads(self.rules_applied_json)
        return []

    @rules_applied.setter
    def rules_applied(self, value: list):
        self.rules_applied_json = json.dumps(value, ensure_ascii=False) if value else None


class ExecutionArtifact(Base):
    """执行产物记录"""
    __tablename__ = "execution_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    decision_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("decision_records.id"), nullable=True)

    artifact_type: Mapped[str] = mapped_column(String(32))
    title: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    approved: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    reviewer_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    decision = relationship("DecisionRecord", back_populates="artifacts")


class AuditReport(Base):
    """任务执行报告"""
    __tablename__ = "audit_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    pipeline_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    title: Mapped[str] = mapped_column(String(256))
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    objectives_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcomes_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    total_tasks: Mapped[int] = mapped_column(Integer, default=0)
    completed_tasks: Mapped[int] = mapped_column(Integer, default=0)
    failed_tasks: Mapped[int] = mapped_column(Integer, default=0)
    total_duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    avg_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    escalation_count: Mapped[int] = mapped_column(Integer, default=0)

    report_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    @property
    def objectives(self) -> list:
        if self.objectives_json:
            return json.loads(self.objectives_json)
        return []

    @objectives.setter
    def objectives(self, value: list):
        self.objectives_json = json.dumps(value, ensure_ascii=False) if value else None

    @property
    def outcomes(self) -> list:
        if self.outcomes_json:
            return json.loads(self.outcomes_json)
        return []

    @outcomes.setter
    def outcomes(self, value: list):
        self.outcomes_json = json.dumps(value, ensure_ascii=False) if value else None


class SessionReplay(Base):
    """会话回放快照"""
    __tablename__ = "session_replays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), index=True)

    replay_data: Mapped[str] = mapped_column(Text)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    decision_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    @property
    def replay(self) -> dict:
        if self.replay_data:
            return json.loads(self.replay_data)
        return {}

    @replay.setter
    def replay(self, value: dict):
        self.replay_data = json.dumps(value, ensure_ascii=False) if value else "{}"


class DecisionEvent(Base):
    """决策事件记录（用于实时追踪）"""
    __tablename__ = "decision_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    pipeline_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    event_type: Mapped[str] = mapped_column(String(64))
    stage: Mapped[str] = mapped_column(String(32))
    agent_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    content: Mapped[str] = mapped_column(Text)

    event_metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    @property
    def event_metadata(self) -> dict:
        if self.event_metadata_json:
            return json.loads(self.event_metadata_json)
        return {}

    @event_metadata.setter
    def event_metadata(self, value: dict):
        self.event_metadata_json = json.dumps(value, ensure_ascii=False) if value else None
