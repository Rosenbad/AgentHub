from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class BaseResponse(BaseModel):
    """通用响应基类：提供统一的响应字段"""
    message: str = "ok"


# ========== DAG 结构 ==========

class NodeSchema(BaseModel):
    id: str
    type: str = "print"
    config: Dict[str, Any] = {}


class EdgeSchema(BaseModel):
    source: str
    target: str


class DAGSchema(BaseModel):
    nodes: List[NodeSchema]
    edges: List[EdgeSchema]


# ========== Workflow ==========

class WorkflowCreate(BaseModel):
    name: str
    description: str = ""
    dag: DAGSchema


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    dag: Optional[DAGSchema] = None


class WorkflowResponse(BaseModel):
    id: str
    name: str
    description: str
    dag: DAGSchema
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_workflow(cls, workflow):
        dag_data = workflow.dag
        return cls(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description or "",
            dag=DAGSchema(
                nodes=[NodeSchema(**n) for n in dag_data.get("nodes", [])],
                edges=[EdgeSchema(**e) for e in dag_data.get("edges", [])],
            ),
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
        )


# ========== WorkflowRun ==========

class WorkflowRunResponse(BaseModel):
    id: str
    workflow_id: str
    status: str
    current_node: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_run(cls, run):
        return cls(
            id=run.id,
            workflow_id=run.workflow_id,
            status=run.status,
            current_node=run.current_node,
            result=run.result,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )


# ========== Chat Session ==========

class ChatSessionCreate(BaseModel):
    title: str = Field(default="新对话", max_length=256)
    mode: str = Field(default="single", max_length=16)  # single / group
    agents: List[str] = Field(default=[], max_length=20)
    agent_configs: Optional[List[Dict[str, Any]]] = None  # 每个 agent 的配置，与 agents 索引对应


class ChatSessionUpdate(BaseModel):
    title: Optional[str] = None
    agents: Optional[List[str]] = None
    agent_configs: Optional[List[Dict[str, Any]]] = None


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    mode: str
    agents: List[str]
    agent_configs: List[Dict[str, Any]] = []
    created_at: datetime
    updated_at: datetime
    last_message: Optional[str] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_session(cls, session):
        last_msg = ""
        if session.messages:
            last_msg = session.messages[-1].content[:80] if session.messages else ""
        return cls(
            id=session.id,
            title=session.title,
            mode=session.mode,
            agents=session.agent_list,
            agent_configs=session.agent_configs_list,
            created_at=session.created_at,
            updated_at=session.updated_at,
            last_message=last_msg,
        )


# ========== Chat Message ==========

class ChatMessageCreate(BaseModel):
    content: str = Field(max_length=50000)  # 用户消息上限 50k 字符
    agent_type: Optional[str] = Field(default=None, max_length=64)  # 指定回复的 Agent 类型，None 表示所有 Agent 依次回复


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    seq: int
    role: str
    sender: str
    content: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_message(cls, msg):
        return cls(
            id=msg.id,
            session_id=msg.session_id,
            seq=msg.seq,
            role=msg.role,
            sender=msg.sender,
            content=msg.content,
            metadata=msg.meta,
            created_at=msg.created_at,
        )


# ========== Code Review ==========

class ReviewAnalyzeRequest(BaseModel):
    code: str = Field(max_length=200000)  # 代码审查上限 200k 字符
    language: str = Field(default="python", max_length=32)
    modes: Optional[List[str]] = None
    file_path: Optional[str] = Field(default=None, max_length=512)
    session_id: Optional[str] = None


class ReviewIssueResponse(BaseModel):
    id: str
    severity: int
    severity_label: str
    severity_color: str
    category: str
    title: str
    description: str
    file_path: str
    line_start: int
    line_end: int
    code_snippet: str
    suggestion: str
    auto_fixable: bool
    rule_id: str
    cwe_id: str
    owasp_category: str


class ReviewResultResponse(BaseModel):
    reviewer_name: str
    issues: List[ReviewIssueResponse]
    execution_time_ms: float
    code_lines: int
    error_message: str
    stats: Dict[str, int]


class ReviewAnalyzeResponse(BaseModel):
    review_id: str
    result: Dict[str, Any]
    scores: Dict[str, float]
    summary: str
    execution_time_ms: float


class ReviewHistoryResponse(BaseModel):
    id: str
    session_id: Optional[str]
    file_path: str
    language: str
    scores: Dict[str, float]
    modes: List[str]
    status: str
    execution_time_ms: float
    created_at: Optional[str]
    issue_count: int = 0


# ========== Model Service ==========

class ModelServiceCreate(BaseModel):
    name: str = Field(max_length=64)
    display_name: str = Field(max_length=128)
    service_type: str = Field(max_length=32)  # "ollama" or "openai_compatible"
    base_url: str = Field(max_length=512)
    api_key: str = ""
    default_model: str = ""
    description: str = ""


class ModelServiceUpdate(BaseModel):
    display_name: Optional[str] = None
    service_type: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    default_model: Optional[str] = None
    description: Optional[str] = None


class ModelServiceResponse(BaseModel):
    id: str
    name: str
    display_name: str
    service_type: str
    base_url: str
    api_key: str
    default_model: str
    description: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True, "protected_namespaces": ()}


class AgentModelBindingCreate(BaseModel):
    agent_type: str = Field(max_length=64)
    model_service_id: str
    override_model: Optional[str] = None
    override_temperature: Optional[float] = None
    override_max_tokens: Optional[int] = None


class AgentModelBindingResponse(BaseModel):
    id: str
    agent_type: str
    model_service_id: str
    model_service_name: str = ""
    override_model: Optional[str] = None
    override_temperature: Optional[float] = None
    override_max_tokens: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True, "protected_namespaces": ()}


# ========== External Agent ==========

class ExternalAgentCreate(BaseModel):
    name: str = Field(max_length=128)
    adapter_type: str = Field(max_length=32)  # claude_code / codex / custom
    cli_path: str = ""
    working_dir: str = ""
    api_key: str = ""
    env_vars: Dict[str, str] = {}
    skill_tags: List[str] = []
    description: str = ""


class ExternalAgentUpdate(BaseModel):
    name: Optional[str] = None
    cli_path: Optional[str] = None
    working_dir: Optional[str] = None
    api_key: Optional[str] = None
    env_vars: Optional[Dict[str, str]] = None
    skill_tags: Optional[List[str]] = None
    description: Optional[str] = None


class ExternalAgentResponse(BaseModel):
    id: str
    name: str
    adapter_type: str
    cli_path: str
    working_dir: str
    skill_tags: List[str]
    description: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
