"""
代码审查数据模型

定义代码审查相关的数据表结构：
- CodeReview: 代码审查记录
- ReviewIssueEntity: 审查问题记录
"""

import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Float, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CodeReview(Base):
    """
    代码审查记录表

    存储每次代码审查的完整信息，包括：
    - 审查的基本信息（会话、文件、语言）
    - 审查结果（JSON 格式）
    - 各维度评分
    """
    __tablename__ = "code_reviews"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chat_sessions.id"),
        nullable=True,
        index=True
    )
    file_path: Mapped[str] = mapped_column(
        String(512),
        nullable=True,
        default=""
    )
    language: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="python"
    )
    original_code: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    review_result: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="{}"
    )
    scores: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="{}"
    )
    modes: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        default="[]"
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="completed"
    )
    execution_time_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    issues = relationship(
        "ReviewIssueEntity",
        back_populates="review",
        cascade="all, delete-orphan"
    )

    @property
    def review_result_dict(self) -> dict:
        """获取审查结果的字典格式"""
        try:
            return json.loads(self.review_result)
        except (json.JSONDecodeError, TypeError):
            return {}

    @review_result_dict.setter
    def review_result_dict(self, value: dict):
        """设置审查结果"""
        self.review_result = json.dumps(value, ensure_ascii=False)

    @property
    def scores_dict(self) -> dict:
        """获取评分的字典格式"""
        try:
            return json.loads(self.scores)
        except (json.JSONDecodeError, TypeError):
            return {}

    @scores_dict.setter
    def scores_dict(self, value: dict):
        """设置评分"""
        self.scores = json.dumps(value, ensure_ascii=False)

    @property
    def modes_list(self) -> List[str]:
        """获取审查模式列表"""
        try:
            return json.loads(self.modes)
        except (json.JSONDecodeError, TypeError):
            return []

    @modes_list.setter
    def modes_list(self, value: List[str]):
        """设置审查模式列表"""
        self.modes = json.dumps(value, ensure_ascii=False)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "file_path": self.file_path,
            "language": self.language,
            "original_code": self.original_code,
            "review_result": self.review_result_dict,
            "scores": self.scores_dict,
            "modes": self.modes_list,
            "status": self.status,
            "execution_time_ms": self.execution_time_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ReviewIssueEntity(Base):
    """
    审查问题记录表

    存储每个审查中发现的具体问题，便于：
    - 问题追踪和管理
    - 问题分类统计
    - 修复状态跟踪
    """
    __tablename__ = "review_issues"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("code_reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    external_id: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=""
    )
    severity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5
    )
    category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="style"
    )
    title: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        default=""
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=""
    )
    file_path: Mapped[str] = mapped_column(
        String(512),
        nullable=True,
        default=""
    )
    line_start: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )
    line_end: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )
    code_snippet: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    suggestion: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    auto_fixed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )
    fixed_code: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    fixed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )
    rule_id: Mapped[str] = mapped_column(
        String(32),
        nullable=True,
        default=""
    )
    cwe_id: Mapped[str] = mapped_column(
        String(16),
        nullable=True,
        default=""
    )
    owasp_category: Mapped[str] = mapped_column(
        String(64),
        nullable=True,
        default=""
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    review = relationship(
        "CodeReview",
        back_populates="issues"
    )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "review_id": self.review_id,
            "external_id": self.external_id,
            "severity": self.severity,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "code_snippet": self.code_snippet,
            "suggestion": self.suggestion,
            "auto_fixed": self.auto_fixed,
            "fixed_code": self.fixed_code,
            "fixed_at": self.fixed_at.isoformat() if self.fixed_at else None,
            "rule_id": self.rule_id,
            "cwe_id": self.cwe_id,
            "owasp_category": self.owasp_category,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    @classmethod
    def from_review_issue(cls, review_id: str, issue_dict: dict) -> "ReviewIssueEntity":
        """
        从 ReviewIssue 字典创建实体

        Args:
            review_id: 审查记录 ID
            issue_dict: 问题字典

        Returns:
            ReviewIssueEntity 实例
        """
        return cls(
            review_id=review_id,
            external_id=issue_dict.get("id", ""),
            severity=issue_dict.get("severity", 5),
            category=issue_dict.get("category", ""),
            title=issue_dict.get("title", ""),
            description=issue_dict.get("description", ""),
            file_path=issue_dict.get("file_path", ""),
            line_start=issue_dict.get("line_start", 0),
            line_end=issue_dict.get("line_end", 0),
            code_snippet=issue_dict.get("code_snippet", ""),
            suggestion=issue_dict.get("suggestion", ""),
            rule_id=issue_dict.get("rule_id", ""),
            cwe_id=issue_dict.get("cwe_id", ""),
            owasp_category=issue_dict.get("owasp_category", ""),
        )


class ReviewFix(Base):
    """
    审查修复记录表

    记录每次自动修复操作的详细信息。
    """
    __tablename__ = "review_fixes"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("code_reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    issue_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("review_issues.id", ondelete="CASCADE"),
        nullable=True
    )
    original_code: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    fixed_code: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    model_used: Mapped[str] = mapped_column(
        String(64),
        nullable=True,
        default=""
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending"
    )
    applied: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )
    applied_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )
    error_message: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        default=""
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "review_id": self.review_id,
            "issue_id": self.issue_id,
            "original_code": self.original_code,
            "fixed_code": self.fixed_code,
            "model_used": self.model_used,
            "status": self.status,
            "applied": self.applied,
            "applied_at": self.applied_at.isoformat() if self.applied_at else None,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
