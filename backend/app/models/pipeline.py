"""
流水线数据模型：Pipeline / PipelineCheckpoint

用于持久化流水线状态，支持断点续传功能。
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Float, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Pipeline(Base):
    """
    流水线实例记录

    记录流水线的创建信息、当前状态、配置等。
    详细的子任务状态保存在 PipelineCheckpoint 中。
    """
    __tablename__ = "pipelines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("chat_sessions.id"), nullable=False)
    user_request: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="standard")
    current_stage: Mapped[str] = mapped_column(String(32), nullable=False, default="analyze")
    total_score: Mapped[float] = mapped_column(Float, nullable=True, default=None)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    checkpoint_data_json: Mapped[str] = mapped_column(Text, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    checkpoints = relationship("PipelineCheckpoint", back_populates="pipeline", cascade="all, delete-orphan",
                             order_by="PipelineCheckpoint.version.desc()")

    @property
    def checkpoint_data(self) -> dict:
        """获取断点数据"""
        if self.checkpoint_data_json:
            return json.loads(self.checkpoint_data_json)
        return {}

    @checkpoint_data.setter
    def checkpoint_data(self, value: dict):
        """设置断点数据"""
        self.checkpoint_data_json = json.dumps(value, ensure_ascii=False) if value else None

    def save_checkpoint(self, version: Optional[int] = None) -> 'PipelineCheckpoint':
        """
        创建新的断点记录

        Args:
            version: 指定版本号，如果不指定则自动递增

        Returns:
            创建的 PipelineCheckpoint 对象
        """
        if version is None:
            current_max = 0
            for cp in self.checkpoints:
                if cp.version > current_max:
                    current_max = cp.version
            version = current_max + 1

        checkpoint = PipelineCheckpoint(
            pipeline_id=self.id,
            version=version,
            stage=self.current_stage,
            sub_tasks_json=json.dumps([], ensure_ascii=False),
            status=self.status,
            total_score=self.total_score,
            checkpoint_metadata_json=json.dumps({
                'created_at': datetime.utcnow().isoformat(),
            }, ensure_ascii=False),
        )
        return checkpoint


class PipelineCheckpoint(Base):
    """
    流水线执行断点

    每次保存断点时创建一条记录，用于恢复执行状态。
    """
    __tablename__ = "pipeline_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    pipeline_id: Mapped[str] = mapped_column(String(36), ForeignKey("pipelines.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    stage: Mapped[str] = mapped_column(String(32), nullable=False, default="analyze")
    sub_tasks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    total_score: Mapped[float] = mapped_column(Float, nullable=True, default=None)
    checkpoint_metadata_json: Mapped[str] = mapped_column(Text, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    pipeline = relationship("Pipeline", back_populates="checkpoints")

    @property
    def sub_tasks(self) -> list:
        """获取子任务列表"""
        return json.loads(self.sub_tasks_json)

    @sub_tasks.setter
    def sub_tasks(self, value: list):
        """设置子任务列表"""
        self.sub_tasks_json = json.dumps(value, ensure_ascii=False)

    @property
    def checkpoint_metadata(self) -> dict:
        """获取元数据"""
        if self.checkpoint_metadata_json:
            return json.loads(self.checkpoint_metadata_json)
        return {}

    @checkpoint_metadata.setter
    def checkpoint_metadata(self, value: dict):
        """设置元数据"""
        self.checkpoint_metadata_json = json.dumps(value, ensure_ascii=False) if value else None

    @classmethod
    def from_pipeline_state(cls, pipeline_state: dict, version: int) -> 'PipelineCheckpoint':
        """
        从流水线状态字典创建断点

        Args:
            pipeline_state: 流水线状态字典
            version: 版本号

        Returns:
            PipelineCheckpoint 实例
        """
        return cls(
            pipeline_id=pipeline_state.get('id', str(uuid.uuid4())),
            version=version,
            stage=pipeline_state.get('stage', 'analyze'),
            sub_tasks_json=json.dumps(pipeline_state.get('sub_tasks', []), ensure_ascii=False),
            status=pipeline_state.get('status', 'running'),
            total_score=pipeline_state.get('total_score'),
        )
