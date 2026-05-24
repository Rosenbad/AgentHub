"""
沙箱 API 路由
提供代码分析、预览和执行的 API 接口
"""
import json
import logging
from typing import List, Optional
from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..sandbox import (
    SandboxConfig,
    PermissionLevel,
    RiskLevel,
    permission_manager,
    analyzer,
    preview_generator,
    create_executor,
    check_docker_status,
    DOCKER_AVAILABLE,
    ExecutionResult,
    OperationPreview,
)

logger = logging.getLogger("agenthub.routers.sandbox")

sandbox_router = APIRouter()


# ============ 请求/响应模型 ============

class AnalyzeRequest(BaseModel):
    """代码分析请求"""
    code: str = Field(max_length=200000)
    language: str = Field(default="python", max_length=32)
    agent_type: Optional[str] = Field(default=None, max_length=64)


class OperationPreviewResponse(BaseModel):
    """操作预览响应"""
    id: str
    operation_type: str
    code_snippet: str
    line_number: int
    risk_level: str
    risk_label: str
    description: str
    safe_alternative: Optional[str] = None
    requires_confirmation: bool


class AnalyzeResponse(BaseModel):
    """分析响应"""
    total_operations: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    overall_risk_level: str
    overall_risk_label: str
    can_auto_execute: bool
    operations: List[OperationPreviewResponse]
    warnings: List[str]


class PreviewRequest(BaseModel):
    """预览生成请求"""
    operations: List[dict]
    analysis_result: Optional[dict] = None


class PreviewCardResponse(BaseModel):
    """预览卡片响应"""
    title: str
    subtitle: str
    summary: dict
    execution_summary: str
    operations: dict
    warnings: List[str]
    ui: dict


class ExecuteRequest(BaseModel):
    """执行请求"""
    code: str = Field(max_length=200000)
    language: str = Field(default="python", max_length=32)
    agent_type: str = Field(default="code", max_length=64)
    confirmed_operations: List[str] = []  # 用户确认的操作 ID
    auto_approve_safe: bool = True
    working_dir: Optional[str] = Field(default=None, max_length=512)
    stdin: str = Field(default="", max_length=10000)


class ExecutionResponse(BaseModel):
    """执行响应"""
    status: str
    stdout: str
    stderr: str
    exit_code: int
    execution_time: float
    error_message: Optional[str] = None
    container_id: Optional[str] = None
    docker_available: bool
    metadata: dict


class SandboxConfigRequest(BaseModel):
    """沙箱配置请求"""
    agent_type: str
    permission_level: Optional[int] = None
    docker_image: Optional[str] = None
    memory_limit: Optional[str] = None
    timeout_seconds: Optional[int] = None
    allowed_commands: Optional[List[str]] = None


class SandboxStatusResponse(BaseModel):
    """沙箱状态响应"""
    docker_available: bool
    docker_error: Optional[str] = None
    agent_permissions: dict


# ============ API 端点 ============

@sandbox_router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_operations(request: AnalyzeRequest) -> AnalyzeResponse:
    """
    分析代码中的操作，返回预览

    分析代码并检测其中的危险操作，返回按风险级别分组的结果。
    """
    try:
        # 执行代码分析
        result = analyzer.analyze_code(request.code, request.language)

        # 转换为响应格式
        operations = []
        for op in result.operations:
            risk_label = {
                RiskLevel.CRITICAL: "🔴 致命",
                RiskLevel.HIGH: "🟠 高危",
                RiskLevel.MEDIUM: "🟡 中等",
                RiskLevel.LOW: "🟢 低风险",
            }.get(op.risk_level, "⚪ 未知")

            operations.append(OperationPreviewResponse(
                id=f"op_{op.line_number}",
                operation_type=op.operation_type,
                code_snippet=op.code_snippet,
                line_number=op.line_number,
                risk_level=op.risk_level.name,
                risk_label=risk_label,
                description=op.description,
                safe_alternative=op.safe_alternative,
                requires_confirmation=op.requires_confirmation,
            ))

        risk_label = {
            RiskLevel.CRITICAL: "🔴 致命",
            RiskLevel.HIGH: "🟠 高危",
            RiskLevel.MEDIUM: "🟡 中等",
            RiskLevel.LOW: "🟢 低风险",
        }.get(result.overall_risk_level, "⚪ 未知")

        return AnalyzeResponse(
            total_operations=result.total_operations,
            critical_count=result.critical_count,
            high_count=result.high_count,
            medium_count=result.medium_count,
            low_count=result.low_count,
            overall_risk_level=result.overall_risk_level.name,
            overall_risk_label=risk_label,
            can_auto_execute=result.can_auto_execute,
            operations=operations,
            warnings=result.warnings,
        )

    except Exception as e:
        logger.exception("代码分析失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.post("/preview", response_model=PreviewCardResponse)
async def generate_preview_card(request: PreviewRequest) -> PreviewCardResponse:
    """
    生成用户确认卡片

    根据分析结果生成用户友好的确认界面数据
    """
    try:
        # 重建操作预览对象
        operations = []
        for op_data in request.operations:
            operations.append(OperationPreview(
                operation_type=op_data.get("operation_type", "unknown"),
                code_snippet=op_data.get("code_snippet", ""),
                line_number=op_data.get("line_number", 0),
                risk_level=RiskLevel[op_data.get("risk_level", "LOW")],
                requires_confirmation=op_data.get("requires_confirmation", True),
                description=op_data.get("description", ""),
                safe_alternative=op_data.get("safe_alternative"),
            ))

        # 生成预览卡片
        card = preview_generator.generate_preview(operations)
        return PreviewCardResponse(**preview_generator.generate_json_output(card))

    except Exception as e:
        logger.exception("生成预览卡片失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.post("/execute", response_model=ExecutionResponse)
async def execute_with_confirmation(
    request: ExecuteRequest,
    background_tasks: BackgroundTasks = None
) -> ExecutionResponse:
    """
    执行代码（需确认危险操作）

    如果代码包含危险操作，需要用户确认后才能执行。
    可以设置 auto_approve_safe=True 自动批准低风险操作。
    """
    try:
        # 1. 分析代码
        analysis_result = analyzer.analyze_code(request.code, request.language)

        # 2. 检查是否有需要确认但未确认的危险操作
        unconfirmed_dangerous = []
        for op in analysis_result.operations:
            if op.requires_confirmation and f"op_{op.line_number}" not in request.confirmed_operations:
                unconfirmed_dangerous.append(op)

        if unconfirmed_dangerous and not request.auto_approve_safe:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "存在未确认的危险操作",
                    "operations": [
                        {
                            "line": op.line_number,
                            "description": op.description,
                            "risk_level": op.risk_level.name,
                        }
                        for op in unconfirmed_dangerous
                    ]
                }
            )

        # 3. 如果 auto_approve_safe=True，自动确认低风险操作
        if request.auto_approve_safe:
            confirmed_ids = set(request.confirmed_operations)
            for op in analysis_result.operations:
                if not op.requires_confirmation:
                    confirmed_ids.add(f"op_{op.line_number}")
            request.confirmed_operations = list(confirmed_ids)

        # 4. 获取 Agent 的沙箱配置
        config = permission_manager.get_agent_permissions(request.agent_type)

        # 5. 如果代码有危险操作且不是自动批准，发出警告日志
        if analysis_result.critical_count > 0:
            logger.warning(
                f"执行包含 {analysis_result.critical_count} 个致命操作的代码，"
                f"Agent: {request.agent_type}"
            )

        # 6. 创建执行器并执行
        executor = create_executor(config)
        result = await executor.execute_code(
            code=request.code,
            language=request.language,
            working_dir=request.working_dir or "/workspace",
            stdin=request.stdin,
        )

        # 7. 返回结果
        return ExecutionResponse(
            status=result.status.value,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
            execution_time=result.execution_time,
            error_message=result.error_message,
            container_id=result.container_id,
            docker_available=DOCKER_AVAILABLE,
            metadata={
                **result.metadata,
                "analysis": {
                    "total_operations": analysis_result.total_operations,
                    "risk_level": analysis_result.overall_risk_level.name,
                    "confirmed_operations": request.confirmed_operations,
                }
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("代码执行失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.post("/execute/stream")
async def execute_stream(request: ExecuteRequest):
    """
    流式执行代码（SSE）

    返回 text/event-stream，事件类型：
    - analysis: 风险分析结果
    - execution_start: 执行器类型
    - output: 逐行输出
    - execution_end: 执行结束状态
    - done: 流结束
    """
    async def event_generator():
        try:
            # 1. 分析
            analysis_result = analyzer.analyze_code(request.code, request.language)
            yield _sse_event("analysis", {
                "total_operations": analysis_result.total_operations,
                "risk_level": analysis_result.overall_risk_level.name,
                "can_auto_execute": analysis_result.can_auto_execute,
                "warnings": analysis_result.warnings,
            })

            # 2. 获取配置 & 创建执行器
            config = permission_manager.get_agent_permissions(request.agent_type)
            executor = create_executor(config)
            executor_type = "docker" if hasattr(executor, "_client") else "local"
            yield _sse_event("execution_start", {"executor": executor_type})

            # 3. 流式执行
            async for chunk in executor.execute_code_stream(
                code=request.code,
                language=request.language,
                working_dir=request.working_dir or "/workspace",
                stdin=request.stdin,
            ):
                yield _sse_event(chunk["type"], chunk["data"])

            yield _sse_event("done", {"status": "completed"})

        except Exception as e:
            logger.exception("流式执行失败")
            yield _sse_event("error", str(e))
            yield _sse_event("done", {"status": "failed"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _sse_event(event: str, data) -> str:
    """格式化 SSE 事件"""
    if isinstance(data, (dict, list)):
        data_str = json.dumps(data, ensure_ascii=False)
    else:
        data_str = str(data)
    return f"event: {event}\ndata: {data_str}\n\n"


@sandbox_router.get("/status", response_model=SandboxStatusResponse)
async def get_sandbox_status() -> SandboxStatusResponse:
    """
    获取沙箱状态

    返回 Docker 可用性和各 Agent 的权限配置
    """
    try:
        status = check_docker_status()
        agent_permissions = permission_manager.get_all_agent_permissions()

        return SandboxStatusResponse(
            docker_available=status["available"],
            docker_error=status.get("error"),
            agent_permissions=agent_permissions,
        )

    except Exception as e:
        logger.exception("获取沙箱状态失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.post("/config")
async def update_sandbox_config(request: SandboxConfigRequest) -> dict:
    """
    更新沙箱配置

    修改特定 Agent 的沙箱权限和执行参数
    """
    try:
        agent_type = request.agent_type

        if request.permission_level is not None:
            permission_level = PermissionLevel(request.permission_level)
            permission_manager.update_agent_permission(agent_type, permission_level)

        # 获取当前配置并更新特定字段
        config = permission_manager.get_agent_permissions(agent_type)

        if request.docker_image is not None:
            config.docker_image = request.docker_image
        if request.memory_limit is not None:
            config.memory_limit = request.memory_limit
        if request.timeout_seconds is not None:
            config.timeout_seconds = request.timeout_seconds
        if request.allowed_commands is not None:
            config.allowed_commands = request.allowed_commands

        permission_manager.update_agent_config(agent_type, config)

        return {
            "success": True,
            "message": f"Agent '{agent_type}' 的配置已更新",
            "config": config.to_dict(),
        }

    except Exception as e:
        logger.exception("更新沙箱配置失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.post("/config/reset/{agent_type}")
async def reset_agent_config(agent_type: str) -> dict:
    """
    重置 Agent 配置为默认值

    Args:
        agent_type: Agent 类型标识符
    """
    try:
        permission_manager.reset_agent_permission(agent_type)
        return {
            "success": True,
            "message": f"Agent '{agent_type}' 的配置已重置为默认值",
        }
    except Exception as e:
        logger.exception(f"重置 Agent '{agent_type}' 配置失败")
        raise HTTPException(status_code=500, detail=str(e))


@sandbox_router.get("/images")
async def get_available_images() -> dict:
    """
    获取可用的 Docker 镜像列表
    """
    from ..sandbox import DOCKER_IMAGES

    return {
        "images": [
            {"id": key, "name": value}
            for key, value in DOCKER_IMAGES.items()
        ]
    }
