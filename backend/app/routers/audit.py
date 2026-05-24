"""
审计路由：决策历史 + 会话回放 + 执行报告 API
"""
import json
import logging
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.audit import DecisionRecord, ExecutionArtifact, AuditReport, SessionReplay, DecisionEvent
from app.models.chat import ChatSession, ChatMessage

logger = logging.getLogger("agenthub.audit")
audit_router = APIRouter()


class DecisionRecordResponse(BaseModel):
    """决策记录响应模型"""
    model_config = {"from_attributes": True}
    id: str
    session_id: str
    pipeline_id: Optional[str] = None
    decision_type: str
    stage: str
    trigger_input: Optional[str] = None
    reasoning: Optional[str] = None
    chosen_option: Optional[str] = None
    alternatives: list = []
    evidence: list = []
    rules_applied: list = []
    confidence: Optional[float] = None
    agent_type: Optional[str] = None
    agent_name: Optional[str] = None
    timestamp: Optional[str] = None


class ExecutionArtifactResponse(BaseModel):
    """执行产物响应模型"""
    model_config = {"from_attributes": True}
    id: str
    session_id: str
    decision_id: Optional[str] = None
    artifact_type: str
    title: Optional[str] = None
    content: Optional[str] = None
    file_path: Optional[str] = None
    summary: Optional[str] = None
    reviewed: bool = False
    approved: Optional[bool] = None
    reviewer_comments: Optional[str] = None
    created_at: Optional[str] = None


class AuditReportResponse(BaseModel):
    """审计报告响应模型"""
    model_config = {"from_attributes": True}
    id: str
    session_id: str
    pipeline_id: Optional[str] = None
    title: str
    summary: Optional[str] = None
    objectives: list = []
    outcomes: list = []
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    total_duration_seconds: int = 0
    total_tokens: int = 0
    avg_confidence: float = 0.0
    escalation_count: int = 0
    report_content: Optional[str] = None
    created_at: Optional[str] = None


class SessionReplayResponse(BaseModel):
    """会话回放响应模型"""
    model_config = {"from_attributes": True}
    id: str
    session_id: str
    replay_data: dict = {}
    duration_seconds: int = 0
    message_count: int = 0
    decision_count: int = 0
    created_at: Optional[str] = None


class ExecutionTimelineResponse(BaseModel):
    """执行时间线响应模型"""
    session_id: str = ""
    total_duration: int = 0
    stages: list = []


class TimelineStage(BaseModel):
    """时间线阶段"""
    name: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_seconds: int = 0
    status: str = "completed"
    decisions: list = []
    artifacts: list = []
    events: list = []


# ========== 会话审计概览 ==========

@audit_router.get("/session/{session_id}")
async def get_session_audit(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取会话审计概览"""
    decisions = await db.execute(
        select(DecisionRecord).where(DecisionRecord.session_id == session_id)
    )
    decisions = list(decisions.scalars().all())

    artifacts = await db.execute(
        select(ExecutionArtifact).where(ExecutionArtifact.session_id == session_id)
    )
    artifacts = list(artifacts.scalars().all())

    events = await db.execute(
        select(DecisionEvent).where(DecisionEvent.session_id == session_id)
    )
    events = list(events.scalars().all())

    reports = await db.execute(
        select(AuditReport).where(AuditReport.session_id == session_id)
    )
    reports = list(reports.scalars().all())

    session = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = session.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    avg_confidence = sum((d.confidence or 0) for d in decisions) / len(decisions) if decisions else 0

    return {
        "session_id": session_id,
        "session_title": session.title,
        "decision_count": len(decisions),
        "artifact_count": len(artifacts),
        "event_count": len(events),
        "report_count": len(reports),
        "avg_confidence": avg_confidence,
        "decisions_by_type": _group_by_field(decisions, "decision_type"),
        "decisions_by_stage": _group_by_field(decisions, "stage"),
        "artifacts_by_type": _group_by_field(artifacts, "artifact_type"),
    }


def _group_by_field(items: list, field: str) -> dict:
    """按字段分组统计"""
    result = {}
    for item in items:
        value = getattr(item, field, None) or "unknown"
        result[value] = result.get(value, 0) + 1
    return result


# ========== 决策历史 ==========

@audit_router.get("/session/{session_id}/decisions", response_model=List[dict])
async def get_decision_history(
    session_id: str,
    stage: Optional[str] = None,
    decision_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """获取决策历史列表"""
    query = select(DecisionRecord).where(DecisionRecord.session_id == session_id)

    if stage:
        query = query.where(DecisionRecord.stage == stage)
    if decision_type:
        query = query.where(DecisionRecord.decision_type == decision_type)

    query = query.order_by(DecisionRecord.timestamp.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    records = result.scalars().all()

    return [DecisionRecordResponse.model_validate(r).model_dump(mode="json") for r in records]


@audit_router.get("/session/{session_id}/decisions/{decision_id}", response_model=dict)
async def get_decision_detail(
    session_id: str,
    decision_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取决策详情"""
    result = await db.execute(
        select(DecisionRecord)
        .where(DecisionRecord.id == decision_id)
        .where(DecisionRecord.session_id == session_id)
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="决策记录不存在")

    response = DecisionRecordResponse.model_validate(record).model_dump(mode="json")

    artifacts = await db.execute(
        select(ExecutionArtifact)
        .where(ExecutionArtifact.decision_id == decision_id)
    )
    response["artifacts"] = [ExecutionArtifactResponse.model_validate(a).model_dump(mode="json") for a in artifacts.scalars().all()]

    return response


@audit_router.post("/session/{session_id}/decisions")
async def create_decision(
    session_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """创建新决策记录"""
    record = DecisionRecord(
        id=body.get("id"),
        session_id=session_id,
        pipeline_id=body.get("pipeline_id"),
        decision_type=body.get("decision_type", "unknown"),
        stage=body.get("stage", "unknown"),
        trigger_input=body.get("trigger_input", ""),
        reasoning=body.get("reasoning", ""),
        chosen_option=body.get("chosen_option", ""),
        alternatives_json=json.dumps(body.get("alternatives", []), ensure_ascii=False) if body.get("alternatives") else None,
        evidence_json=json.dumps(body.get("evidence", []), ensure_ascii=False) if body.get("evidence") else None,
        rules_applied_json=json.dumps(body.get("rules_applied", []), ensure_ascii=False) if body.get("rules_applied") else None,
        confidence=body.get("confidence"),
        agent_type=body.get("agent_type"),
        agent_name=body.get("agent_name"),
    )

    db.add(record)
    await db.commit()
    await db.refresh(record)

    return DecisionRecordResponse.model_validate(record).model_dump(mode="json")


# ========== 执行时间线 ==========

@audit_router.get("/session/{session_id}/timeline")
async def get_execution_timeline(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取执行时间线"""
    decisions = await db.execute(
        select(DecisionRecord)
        .where(DecisionRecord.session_id == session_id)
        .order_by(DecisionRecord.timestamp)
    )
    decisions = list(decisions.scalars().all())

    events = await db.execute(
        select(DecisionEvent)
        .where(DecisionEvent.session_id == session_id)
        .order_by(DecisionEvent.timestamp)
    )
    events = list(events.scalars().all())

    session = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = session.scalar_one_or_none()

    stages = {}
    for event in events:
        if event.stage not in stages:
            stages[event.stage] = {
                "name": event.stage,
                "start_time": event.timestamp,
                "end_time": event.timestamp,
                "decisions": [],
                "artifacts": [],
                "events": [],
            }
        if event.timestamp > stages[event.stage]["end_time"]:
            stages[event.stage]["end_time"] = event.timestamp
        stages[event.stage]["events"].append({
            "id": event.id,
            "type": event.event_type,
            "content": event.content,
            "agent_type": event.agent_type,
            "timestamp": event.timestamp.isoformat() if event.timestamp else None,
        })

    for decision in decisions:
        stage = decision.stage
        if stage not in stages:
            stages[stage] = {
                "name": stage,
                "start_time": decision.timestamp,
                "end_time": decision.timestamp,
                "decisions": [],
                "artifacts": [],
                "events": [],
            }
        if decision.timestamp < stages[stage]["start_time"]:
            stages[stage]["start_time"] = decision.timestamp
        if decision.timestamp > stages[stage]["end_time"]:
            stages[stage]["end_time"] = decision.timestamp
        stages[stage]["decisions"].append({
            "id": decision.id,
            "type": decision.decision_type,
            "chosen_option": decision.chosen_option,
            "confidence": decision.confidence,
            "timestamp": decision.timestamp.isoformat() if decision.timestamp else None,
        })

    duration = 0
    if session and session.created_at:
        end = session.updated_at or datetime.now(timezone.utc)
        duration = int((end - session.created_at).total_seconds())

    return {
        "session_id": session_id,
        "total_duration": duration,
        "stages": [
            {
                "name": s["name"],
                "start_time": s["start_time"].isoformat() if s["start_time"] else None,
                "end_time": s["end_time"].isoformat() if s["end_time"] else None,
                "duration_seconds": int((s["end_time"] - s["start_time"]).total_seconds()) if s["start_time"] and s["end_time"] else 0,
                "status": "completed",
                "decisions": s["decisions"],
                "artifacts": s["artifacts"],
                "events": s["events"],
            }
            for s in stages.values()
        ],
    }


# ========== 产物管理 ==========

@audit_router.get("/session/{session_id}/artifacts", response_model=List[dict])
async def get_session_artifacts(
    session_id: str,
    artifact_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """获取会话产物列表"""
    query = select(ExecutionArtifact).where(ExecutionArtifact.session_id == session_id)

    if artifact_type:
        query = query.where(ExecutionArtifact.artifact_type == artifact_type)

    query = query.order_by(ExecutionArtifact.created_at.desc())

    result = await db.execute(query)
    return [ExecutionArtifactResponse.model_validate(a).model_dump(mode="json") for a in result.scalars().all()]


@audit_router.post("/session/{session_id}/artifacts")
async def create_artifact(
    session_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """创建新产物记录"""
    artifact = ExecutionArtifact(
        id=body.get("id"),
        session_id=session_id,
        decision_id=body.get("decision_id"),
        artifact_type=body.get("artifact_type", "unknown"),
        title=body.get("title"),
        content=body.get("content"),
        file_path=body.get("file_path"),
        summary=body.get("summary"),
    )

    db.add(artifact)
    await db.commit()
    await db.refresh(artifact)

    return ExecutionArtifactResponse.model_validate(artifact).model_dump(mode="json")


@audit_router.patch("/artifacts/{artifact_id}/review")
async def review_artifact(
    artifact_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """审查产物"""
    result = await db.execute(
        select(ExecutionArtifact).where(ExecutionArtifact.id == artifact_id)
    )
    artifact = result.scalar_one_or_none()

    if not artifact:
        raise HTTPException(status_code=404, detail="产物不存在")

    artifact.reviewed = True
    artifact.approved = body.get("approved")
    artifact.reviewer_comments = body.get("comments")

    await db.commit()
    await db.refresh(artifact)

    return ExecutionArtifactResponse.model_validate(artifact).model_dump(mode="json")


# ========== 报告管理 ==========

@audit_router.get("/report/{report_id}", response_model=dict)
async def get_audit_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取审计报告"""
    result = await db.execute(
        select(AuditReport).where(AuditReport.id == report_id)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    return AuditReportResponse.model_validate(report).model_dump(mode="json")


@audit_router.get("/session/{session_id}/reports", response_model=List[dict])
async def get_session_reports(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取会话的所有报告"""
    result = await db.execute(
        select(AuditReport)
        .where(AuditReport.session_id == session_id)
        .order_by(AuditReport.created_at.desc())
    )
    return [AuditReportResponse.model_validate(r).model_dump(mode="json") for r in result.scalars().all()]


@audit_router.post("/session/{session_id}/generate-report")
async def generate_report(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """生成会话执行报告"""
    from app.audit.report_generator import ReportGenerator

    generator = ReportGenerator(db)
    report = await generator.generate_report(session_id)

    return AuditReportResponse.model_validate(report).model_dump(mode="json")


# ========== 会话回放 ==========

@audit_router.get("/session/{session_id}/replay", response_model=dict)
async def get_replay_data(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取会话回放数据"""
    from app.audit.report_generator import AuditService

    service = AuditService(db)
    replay_data = await service.build_replay_data(session_id)

    return {
        "session_id": session_id,
        "replay_data": replay_data,
        "message_count": len(replay_data.get("messages", [])),
        "decision_count": len(replay_data.get("decisions", [])),
    }


@audit_router.post("/session/{session_id}/save-replay")
async def save_replay(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """保存会话回放快照"""
    from app.audit.report_generator import AuditService

    service = AuditService(db)
    replay = await service.save_replay(session_id)

    return SessionReplayResponse.model_validate(replay).model_dump(mode="json")


@audit_router.get("/session/{session_id}/replays", response_model=List[dict])
async def get_session_replays(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取会话的回放历史"""
    result = await db.execute(
        select(SessionReplay)
        .where(SessionReplay.session_id == session_id)
        .order_by(SessionReplay.created_at.desc())
    )
    return [SessionReplayResponse.model_validate(r).model_dump(mode="json") for r in result.scalars().all()]


@audit_router.get("/replay/{replay_id}/export")
async def export_replay(
    replay_id: str,
    db: AsyncSession = Depends(get_db),
):
    """导出会话回放为 JSON 文件"""
    result = await db.execute(
        select(SessionReplay).where(SessionReplay.id == replay_id)
    )
    replay = result.scalar_one_or_none()

    if not replay:
        raise HTTPException(status_code=404, detail="回放不存在")

    session = await db.execute(
        select(ChatSession).where(ChatSession.id == replay.session_id)
    )
    session = session.scalar_one_or_none()
    title = session.title if session else "unknown"

    content = json.dumps(replay.replay, ensure_ascii=False, indent=2)

    return StreamingResponse(
        iter([content]),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="replay_{title}_{replay_id}.json"'
        },
    )


# ========== 事件追踪 ==========

@audit_router.get("/session/{session_id}/events", response_model=List[dict])
async def get_session_events(
    session_id: str,
    event_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """获取会话事件列表"""
    query = select(DecisionEvent).where(DecisionEvent.session_id == session_id)

    if event_type:
        query = query.where(DecisionEvent.event_type == event_type)

    query = query.order_by(DecisionEvent.timestamp.desc())

    result = await db.execute(query)
    events = result.scalars().all()

    return [
        {
            "id": e.id,
            "session_id": e.session_id,
            "pipeline_id": e.pipeline_id,
            "event_type": e.event_type,
            "stage": e.stage,
            "agent_type": e.agent_type,
            "content": e.content,
            "event_metadata": e.event_metadata,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        }
        for e in events
    ]


@audit_router.post("/session/{session_id}/events")
async def create_event(
    session_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """创建新事件"""
    event = DecisionEvent(
        id=body.get("id"),
        session_id=session_id,
        pipeline_id=body.get("pipeline_id"),
        event_type=body.get("event_type", "info"),
        stage=body.get("stage", "unknown"),
        agent_type=body.get("agent_type"),
        content=body.get("content", ""),
        event_metadata=body.get("metadata", {}),
    )

    db.add(event)
    await db.commit()
    await db.refresh(event)

    return {
        "id": event.id,
        "session_id": event.session_id,
        "event_type": event.event_type,
        "stage": event.stage,
        "content": event.content,
        "timestamp": event.timestamp.isoformat() if event.timestamp else None,
    }


# ========== 统计摘要 ==========

@audit_router.get("/stats")
async def get_audit_stats(
    db: AsyncSession = Depends(get_db),
):
    """获取全局审计统计"""
    decision_count = await db.scalar(select(func.count(DecisionRecord.id)))
    artifact_count = await db.scalar(select(func.count(ExecutionArtifact.id)))
    report_count = await db.scalar(select(func.count(AuditReport.id)))
    replay_count = await db.scalar(select(func.count(SessionReplay.id)))
    event_count = await db.scalar(select(func.count(DecisionEvent.id)))

    avg_conf_result = await db.execute(
        select(func.avg(DecisionRecord.confidence)).where(DecisionRecord.confidence.isnot(None))
    )
    avg_confidence = avg_conf_result.scalar() or 0

    return {
        "total_decisions": decision_count or 0,
        "total_artifacts": artifact_count or 0,
        "total_reports": report_count or 0,
        "total_replays": replay_count or 0,
        "total_events": event_count or 0,
        "avg_confidence": float(avg_confidence),
    }
