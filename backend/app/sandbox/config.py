"""
沙箱配置模块
定义沙箱的权限级别、配置结构和默认值
"""
from enum import IntEnum
from dataclasses import dataclass, field
from typing import List


class PermissionLevel(IntEnum):
    """
    权限级别枚举
    数值越高，权限越大
    """
    READ_ONLY = 1      # 只读：仅能读取指定文件
    PROJECT_WRITE = 2  # 项目可写：可修改当前项目文件
    FULL_FS = 3        # 完整访问：全文件系统（高风险）


class RiskLevel(IntEnum):
    """
    风险级别枚举
    """
    LOW = 1      # 低风险：普通代码执行
    MEDIUM = 2  # 中等：网络请求等
    HIGH = 3    # 高危：文件删除、权限修改
    CRITICAL = 4  # 致命：系统命令执行


@dataclass
class SandboxConfig:
    """
    沙箱配置数据类
    定义代码执行环境的各项参数
    """
    # 启用/禁用沙箱
    enabled: bool = True

    # 权限级别
    permission_level: PermissionLevel = PermissionLevel.PROJECT_WRITE

    # Docker 配置
    docker_image: str = "python:3.11-slim"  # 默认 Python 沙箱镜像
    docker_network: str = "none"  # 网络隔离：禁用网络
    memory_limit: str = "512m"  # 内存限制
    cpu_limit: float = 1.0  # CPU 核心限制
    timeout_seconds: int = 60  # 执行超时时间（秒）

    # 允许的命令白名单
    allowed_commands: List[str] = field(default_factory=lambda: ["python", "node", "npm", "pip", "cargo"])

    # 允许访问的路径白名单
    allowed_paths: List[str] = field(default_factory=list)

    # 危险操作拦截模式
    block_delete_patterns: List[str] = field(default_factory=lambda: [
        "rm -rf /",
        "del /f /s /q",
        "format",
        "shutil.rmtree",
        "rmtree",
    ])

    # 网络操作拦截模式
    block_network_patterns: List[str] = field(default_factory=lambda: [
        "curl",
        "wget",
        "requests.get",
        "requests.post",
        "requests.put",
        "requests.delete",
        "fetch(",
        "http.request",
        "urllib.request",
    ])

    def to_dict(self) -> dict:
        """转换为字典格式，用于 JSON 序列化"""
        return {
            "enabled": self.enabled,
            "permission_level": int(self.permission_level),
            "docker_image": self.docker_image,
            "docker_network": self.docker_network,
            "memory_limit": self.memory_limit,
            "cpu_limit": self.cpu_limit,
            "timeout_seconds": self.timeout_seconds,
            "allowed_commands": self.allowed_commands,
            "allowed_paths": self.allowed_paths,
            "block_delete_patterns": self.block_delete_patterns,
            "block_network_patterns": self.block_network_patterns,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SandboxConfig":
        """从字典创建配置对象"""
        config = cls()
        for key, value in data.items():
            if hasattr(config, key):
                if key == "permission_level":
                    setattr(config, key, PermissionLevel(value))
                else:
                    setattr(config, key, value)
        return config


# Agent 类型到权限级别的默认映射
AGENT_PERMISSION_MAP = {
    "llm": PermissionLevel.PROJECT_WRITE,
    "code": PermissionLevel.PROJECT_WRITE,
    "search": PermissionLevel.READ_ONLY,
    "print": PermissionLevel.READ_ONLY,
    "security": PermissionLevel.READ_ONLY,  # 安全审查只需只读
    "devops": PermissionLevel.FULL_FS,  # DevOps 需要更多权限
    "deploy": PermissionLevel.PROJECT_WRITE,
    "review": PermissionLevel.READ_ONLY,
}

# Docker 镜像配置
DOCKER_IMAGES = {
    "python:3.11-slim": "Python 3.11 精简版",
    "python:3.10-slim": "Python 3.10 精简版",
    "node:20-alpine": "Node.js 20 Alpine",
    "node:18-alpine": "Node.js 18 Alpine",
    "python:3.11": "Python 3.11 完整版",
    "golang:1.21-alpine": "Go 1.21 Alpine",
    "rust:1.70-slim": "Rust 1.70",
}
