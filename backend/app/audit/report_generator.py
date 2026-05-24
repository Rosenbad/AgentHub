"""
自动生成任务执行摘要报告
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.audit import DecisionRecord, ExecutionArtifact, AuditReport, SessionReplay, DecisionEvent
from app.models.chat import ChatSession, ChatMessage


class ReportGenerator:
    """自动生成任务执行摘要报告"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_report(self, session_id: str) -> AuditReport:
        """
        生成完整报告，包含：
        1. 任务目标 vs 实际成果对比
        2. 执行过程时间线
        3. 关键决策及其依据
        4. 代码产物清单
        5. 问题与解决方案
        6. 改进建议
        """
        session = await self._get_session(session_id)
        if not session:
            raise ValueError(f"Session not found: {session_id}")

        decisions = await self._get_decisions(session_id)
        artifacts = await self._get_artifacts(session_id)
        events = await self._get_events(session_id)

        report_id = str(uuid.uuid4())
        title = f"任务执行报告 - {session.title}"

        objectives = self._extract_objectives(session)
        outcomes = self._extract_outcomes(decisions, artifacts)

        stats = self._calculate_stats(session, decisions, artifacts)

        report_content = self._generate_markdown_report(
            session=session,
            objectives=objectives,
            outcomes=outcomes,
            decisions=decisions,
            artifacts=artifacts,
            events=events,
            stats=stats
        )

        report = AuditReport(
            id=report_id,
            session_id=session_id,
            pipeline_id=self._extract_pipeline_id(decisions),
            title=title,
            summary=self._generate_summary(objectives, outcomes, stats),
            objectives=objectives,
            outcomes=outcomes,
            total_tasks=stats.get("total_tasks", 0),
            completed_tasks=stats.get("completed_tasks", 0),
            failed_tasks=stats.get("failed_tasks", 0),
            total_duration_seconds=stats.get("duration_seconds", 0),
            total_tokens=stats.get("total_tokens", 0),
            avg_confidence=stats.get("avg_confidence", 0.0),
            escalation_count=stats.get("escalation_count", 0),
            report_content=report_content,
        )

        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)
        return report

    async def generate_summary_card(self, session_id: str) -> str:
        """生成简洁的摘要卡片文本"""
        decisions = await self._get_decisions(session_id)
        artifacts = await self._get_artifacts(session_id)
        session = await self._get_session(session_id)

        if not session:
            return "会话不存在"

        completed = len([a for a in artifacts if a.artifact_type == "code"])
        total = len(artifacts)
        decisions_count = len(decisions)

        avg_conf = sum((d.confidence or 0) for d in decisions) / len(decisions) if decisions else 0

        return (
            f"**{session.title}**\n"
            f"- 决策数: {decisions_count}\n"
            f"- 产物: {completed}/{total}\n"
            f"- 置信度: {avg_conf:.0%}\n"
        )

    async def _get_session(self, session_id: str) -> Optional[ChatSession]:
        result = await self.db.execute(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def _get_decisions(self, session_id: str) -> list[DecisionRecord]:
        result = await self.db.execute(
            select(DecisionRecord)
            .where(DecisionRecord.session_id == session_id)
            .order_by(DecisionRecord.timestamp)
        )
        return list(result.scalars().all())

    async def _get_artifacts(self, session_id: str) -> list[ExecutionArtifact]:
        result = await self.db.execute(
            select(ExecutionArtifact)
            .where(ExecutionArtifact.session_id == session_id)
            .order_by(ExecutionArtifact.created_at)
        )
        return list(result.scalars().all())

    async def _get_events(self, session_id: str) -> list[DecisionEvent]:
        result = await self.db.execute(
            select(DecisionEvent)
            .where(DecisionEvent.session_id == session_id)
            .order_by(DecisionEvent.timestamp)
        )
        return list(result.scalars().all())

    def _extract_objectives(self, session: ChatSession) -> list:
        messages = session.messages if hasattr(session, "messages") else []
        user_msgs = [m for m in messages if m.role == "user"]
        if user_msgs:
            return [{"text": m.content[:200], "timestamp": str(m.created_at)} for m in user_msgs[:3]]
        return [{"text": session.title, "timestamp": str(session.created_at)}]

    def _extract_outcomes(self, decisions: list[DecisionRecord], artifacts: list[ExecutionArtifact]) -> list:
        outcomes = []
        code_artifacts = [a for a in artifacts if a.artifact_type == "code"]
        if code_artifacts:
            outcomes.append({
                "type": "code",
                "count": len(code_artifacts),
                "files": [a.title or a.file_path for a in code_artifacts[:5]]
            })
        if decisions:
            outcomes.append({
                "type": "decisions",
                "count": len(decisions),
                "avg_confidence": sum(d.confidence or 0 for d in decisions) / len(decisions)
            })
        return outcomes

    def _calculate_stats(self, session: ChatSession, decisions: list[DecisionRecord], artifacts: list[ExecutionArtifact]) -> dict:
        duration = 0
        if session.created_at:
            duration = int((datetime.now(timezone.utc) - session.created_at).total_seconds())

        return {
            "total_tasks": len(decisions),
            "completed_tasks": len([d for d in decisions if d.confidence and d.confidence > 0.7]),
            "failed_tasks": len([d for d in decisions if d.confidence and d.confidence < 0.3]),
            "duration_seconds": duration,
            "total_tokens": 0,
            "avg_confidence": sum(d.confidence or 0 for d in decisions) / len(decisions) if decisions else 0,
            "escalation_count": len([d for d in decisions if d.decision_type == "escalation"]),
        }

    def _extract_pipeline_id(self, decisions: list[DecisionRecord]) -> Optional[str]:
        for d in decisions:
            if d.pipeline_id:
                return d.pipeline_id
        return None

    def _generate_summary(self, objectives: list, outcomes: list, stats: dict) -> str:
        completed = stats.get("completed_tasks", 0)
        total = stats.get("total_tasks", 0)
        duration = stats.get("duration_seconds", 0)

        minutes = duration // 60
        seconds = duration % 60

        return f"完成 {completed}/{total} 项任务，耗时 {minutes}分{seconds}秒"

    def _generate_markdown_report(
        self,
        session: ChatSession,
        objectives: list,
        outcomes: list,
        decisions: list[DecisionRecord],
        artifacts: list[ExecutionArtifact],
        events: list[DecisionEvent],
        stats: dict
    ) -> str:
        duration = stats.get("duration_seconds", 0)
        minutes = duration // 60
        seconds = duration % 60

        timeline = self._generate_timeline(decisions, events)
        decisions_md = self._generate_decisions_section(decisions)
        artifacts_md = self._generate_artifacts_section(artifacts)
        issues_md = self._generate_issues_section(decisions)
        suggestions_md = self._generate_suggestions_section(decisions, stats)

        report = f"""# 任务执行报告

## 📌 任务概述
- **目标**: {session.title}
- **状态**: {'已完成' if stats.get('completed_tasks', 0) > 0 else '执行中'}
- **耗时**: {minutes}分{seconds}秒
- **Agent 参与**: {session.mode}

## 📊 执行统计
- 总决策数: {len(decisions)}
- 已完成: {stats.get('completed_tasks', 0)}
- 失败: {stats.get('failed_tasks', 0)}
- Token 消耗: {stats.get('total_tokens', 0)}
- 平均置信度: {(stats.get('avg_confidence', 0) or 0) * 100:.1f}%
- 升级次数: {stats.get('escalation_count', 0)}

## 🔄 执行过程
{timeline}

## 💡 关键决策
{decisions_md}

## 📁 产物清单
{artifacts_md}

## ⚠️ 问题与解决
{issues_md}

## 💬 改进建议
{suggestions_md}

---
*报告生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}*
"""
        return report

    def _generate_timeline(self, decisions: list[DecisionRecord], events: list[DecisionEvent]) -> str:
        if not events and not decisions:
            return "*暂无时间线数据*"

        items = []
        for event in events[:10]:
            ts = event.timestamp.strftime("%H:%M:%S") if event.timestamp else ""
            items.append(f"- **{ts}** [{event.stage}] {event.content[:60]}")
        for decision in decisions[:10]:
            ts = decision.timestamp.strftime("%H:%M:%S") if decision.timestamp else ""
            items.append(f"- **{ts}** [{decision.stage}] {decision.decision_type}: {decision.chosen_option[:40]}")

        return "\n".join(items) if items else "*暂无时间线数据*"

    def _generate_decisions_section(self, decisions: list[DecisionRecord]) -> str:
        if not decisions:
            return "*暂无决策记录*"

        items = []
        for d in decisions[:5]:
            conf = (d.confidence or 0) * 100
            items.append(f"""### {d.decision_type}
- **阶段**: {d.stage}
- **选择**: {d.chosen_option[:80]}
- **置信度**: {conf:.0f}%
- **推理**: {d.reasoning[:100]}...
""")
        return "\n".join(items) if items else "*暂无决策记录*"

    def _generate_artifacts_section(self, artifacts: list[ExecutionArtifact]) -> str:
        if not artifacts:
            return "*暂无产物*"

        items = []
        for a in artifacts:
            status = "✅" if a.approved else ("⏳" if not a.reviewed else "❌")
            items.append(f"- {status} **{a.artifact_type}**: {a.title or a.file_path or '未命名'}")
            if a.summary:
                items.append(f"  - {a.summary[:80]}")

        return "\n".join(items) if items else "*暂无产物*"

    def _generate_issues_section(self, decisions: list[DecisionRecord]) -> str:
        low_conf = [d for d in decisions if d.confidence and d.confidence < 0.5]
        if not low_conf:
            return "*无重大问题*"

        items = []
        for d in low_conf[:3]:
            items.append(f"- **[{d.stage}]** {d.reasoning[:100]}")
        return "\n".join(items) if items else "*无重大问题*"

    def _generate_suggestions_section(self, decisions: list[DecisionRecord], stats: dict) -> str:
        suggestions = []

        avg_conf = stats.get("avg_confidence", 0) or 0
        if avg_conf < 0.7:
            suggestions.append("- 考虑增加决策前的上下文信息，提升置信度")

        if stats.get("escalation_count", 0) > 0:
            suggestions.append("- 多次升级表明可能需要人工介入或调整决策策略")

        failed = stats.get("failed_tasks", 0)
        total = stats.get("total_tasks", 0)
        if total > 0 and failed / total > 0.3:
            suggestions.append("- 失败率较高，建议优化任务拆解策略")

        if not suggestions:
            suggestions.append("- 当前执行质量良好，可继续保持")
            suggestions.append("- 建议定期回顾决策历史，优化决策规则")

        return "\n".join(suggestions)


class AuditService:
    """审计服务：提供决策记录、产物追踪、会话回放等功能"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def record_decision(
        self,
        session_id: str,
        decision_type: str,
        stage: str,
        trigger_input: str,
        reasoning: str,
        chosen_option: str,
        alternatives: Optional[list] = None,
        evidence: Optional[list] = None,
        rules_applied: Optional[list] = None,
        confidence: Optional[float] = None,
        agent_type: Optional[str] = None,
        agent_name: Optional[str] = None,
        pipeline_id: Optional[str] = None,
    ) -> DecisionRecord:
        """记录一个新的决策"""
        decision = DecisionRecord(
            id=str(uuid.uuid4()),
            session_id=session_id,
            pipeline_id=pipeline_id,
            decision_type=decision_type,
            stage=stage,
            trigger_input=trigger_input,
            reasoning=reasoning,
            chosen_option=chosen_option,
            alternatives=alternatives or [],
            evidence=evidence or [],
            rules_applied=rules_applied or [],
            confidence=confidence,
            agent_type=agent_type,
            agent_name=agent_name,
        )
        self.db.add(decision)
        await self.db.commit()
        await self.db.refresh(decision)
        return decision

    async def record_artifact(
        self,
        session_id: str,
        artifact_type: str,
        content: Optional[str] = None,
        title: Optional[str] = None,
        file_path: Optional[str] = None,
        summary: Optional[str] = None,
        decision_id: Optional[str] = None,
    ) -> ExecutionArtifact:
        """记录一个执行产物"""
        artifact = ExecutionArtifact(
            id=str(uuid.uuid4()),
            session_id=session_id,
            decision_id=decision_id,
            artifact_type=artifact_type,
            content=content,
            title=title,
            file_path=file_path,
            summary=summary,
        )
        self.db.add(artifact)
        await self.db.commit()
        await self.db.refresh(artifact)
        return artifact

    async def record_event(
        self,
        session_id: str,
        event_type: str,
        stage: str,
        content: str,
        agent_type: Optional[str] = None,
        metadata: Optional[dict] = None,
        pipeline_id: Optional[str] = None,
    ) -> DecisionEvent:
        """记录一个决策事件"""
        event = DecisionEvent(
            id=str(uuid.uuid4()),
            session_id=session_id,
            pipeline_id=pipeline_id,
            event_type=event_type,
            stage=stage,
            agent_type=agent_type,
            content=content,
            event_metadata=metadata or {},
        )
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event

    async def build_replay_data(self, session_id: str) -> dict:
        """构建会话回放数据"""
        messages = await self.db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.seq)
        )
        messages = list(messages.scalars().all())

        decisions = await self.db.execute(
            select(DecisionRecord)
            .where(DecisionRecord.session_id == session_id)
            .order_by(DecisionRecord.timestamp)
        )
        decisions = list(decisions.scalars().all())

        events = await self.db.execute(
            select(DecisionEvent)
            .where(DecisionEvent.session_id == session_id)
            .order_by(DecisionEvent.timestamp)
        )
        events = list(events.scalars().all())

        session = await self.db.execute(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        session = session.scalar_one_or_none()

        duration = 0
        if session and session.created_at:
            end_time = session.updated_at or datetime.now(timezone.utc)
            duration = int((end_time - session.created_at).total_seconds())

        replay_data = {
            "session": {
                "id": session_id,
                "title": session.title if session else "",
                "mode": session.mode if session else "",
                "agents": session.agent_list if session else [],
                "created_at": str(session.created_at) if session else "",
            } if session else {},
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "sender": m.sender,
                    "content": m.content,
                    "metadata": m.meta,
                    "timestamp": str(m.created_at),
                }
                for m in messages
            ],
            "decisions": [
                {
                    "id": d.id,
                    "type": d.decision_type,
                    "stage": d.stage,
                    "chosen_option": d.chosen_option,
                    "confidence": d.confidence,
                    "reasoning": d.reasoning,
                    "alternatives": d.alternatives,
                    "agent_type": d.agent_type,
                    "timestamp": str(d.timestamp),
                }
                for d in decisions
            ],
            "events": [
                {
                    "id": e.id,
                    "type": e.event_type,
                    "stage": e.stage,
                    "content": e.content,
                    "agent_type": e.agent_type,
                    "event_metadata": e.event_metadata,
                    "timestamp": str(e.timestamp),
                }
                for e in events
            ],
        }

        return replay_data

    async def save_replay(
        self,
        session_id: str,
        replay_data: Optional[dict] = None,
    ) -> SessionReplay:
        """保存会话回放快照"""
        if replay_data is None:
            replay_data = await self.build_replay_data(session_id)

        replay = SessionReplay(
            id=str(uuid.uuid4()),
            session_id=session_id,
            replay_data=json.dumps(replay_data, ensure_ascii=False),
            message_count=len(replay_data.get("messages", [])),
            decision_count=len(replay_data.get("decisions", [])),
        )

        if replay_data.get("session", {}).get("created_at"):
            try:
                created = datetime.fromisoformat(replay_data["session"]["created_at"])
                replay.duration_seconds = int((datetime.now(timezone.utc) - created).total_seconds())
            except Exception:
                pass

        self.db.add(replay)
        await self.db.commit()
        await self.db.refresh(replay)
        return replay
