"""
沙箱模块
提供代码执行的隔离环境，防止恶意代码在宿主机直接执行
"""
from .config import (
    SandboxConfig,
    PermissionLevel,
    RiskLevel,
    AGENT_PERMISSION_MAP,
    DOCKER_IMAGES,
)
from .permission_manager import PermissionManager, permission_manager
from .operation_analyzer import (
    OperationAnalyzer,
    OperationPreview,
    AnalysisResult,
    analyzer,
)
from .preview_generator import (
    PreviewGenerator,
    OperationPreviewCard,
    RiskBadge,
    preview_generator,
)
from .docker_executor import (
    DockerExecutor,
    LocalExecutor,
    ExecutionResult,
    ExecutionStatus,
    create_executor,
    check_docker_status,
    DOCKER_AVAILABLE,
)

__all__ = [
    # 配置
    "SandboxConfig",
    "PermissionLevel",
    "RiskLevel",
    "AGENT_PERMISSION_MAP",
    "DOCKER_IMAGES",
    # 权限管理
    "PermissionManager",
    "permission_manager",
    # 操作分析
    "OperationAnalyzer",
    "OperationPreview",
    "AnalysisResult",
    "analyzer",
    # 预览生成
    "PreviewGenerator",
    "OperationPreviewCard",
    "RiskBadge",
    "preview_generator",
    # 执行器
    "DockerExecutor",
    "LocalExecutor",
    "ExecutionResult",
    "ExecutionStatus",
    "create_executor",
    "check_docker_status",
    "DOCKER_AVAILABLE",
]
