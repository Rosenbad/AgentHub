"""
权限分级管理模块
根据 Agent 类型管理执行权限
"""
import logging
from typing import Dict, Optional
from .config import SandboxConfig, PermissionLevel, AGENT_PERMISSION_MAP

logger = logging.getLogger("agenthub.sandbox.permission")


class PermissionManager:
    """
    权限管理器
    管理每个 Agent 的执行权限，提供权限查询和更新功能
    """

    def __init__(self):
        # 存储各 Agent 类型的自定义权限配置
        self._agent_configs: Dict[str, SandboxConfig] = {}
        # 存储各 Agent 类型的权限级别覆盖
        self._agent_permission_overrides: Dict[str, PermissionLevel] = {}

    def get_agent_permissions(
        self,
        agent_type: str,
        project_path: Optional[str] = None
    ) -> SandboxConfig:
        """
        根据 Agent 类型返回对应的沙箱配置

        Args:
            agent_type: Agent 类型标识符
            project_path: 可选的项目路径，用于设置 allowed_paths

        Returns:
            SandboxConfig: 配置好的沙箱配置
        """
        # 检查是否有自定义配置
        if agent_type in self._agent_configs:
            config = self._agent_configs[agent_type]
            logger.debug(f"使用自定义配置: {agent_type}")
            return config

        # 获取权限级别
        permission_level = self._agent_permission_overrides.get(
            agent_type,
            AGENT_PERMISSION_MAP.get(agent_type, PermissionLevel.PROJECT_WRITE)
        )

        # 创建默认配置
        config = self._create_default_config(permission_level, project_path)
        logger.debug(f"使用默认配置: {agent_type} -> {permission_level.name}")
        return config

    def _create_default_config(
        self,
        permission_level: PermissionLevel,
        project_path: Optional[str] = None
    ) -> SandboxConfig:
        """
        根据权限级别创建默认配置

        Args:
            permission_level: 权限级别
            project_path: 项目路径

        Returns:
            SandboxConfig: 配置对象
        """
        config = SandboxConfig(permission_level=permission_level)

        # 根据权限级别设置允许的路径
        if permission_level == PermissionLevel.READ_ONLY:
            config.allowed_paths = [project_path] if project_path else []
            config.allowed_commands = []

        elif permission_level == PermissionLevel.PROJECT_WRITE:
            config.allowed_paths = [project_path] if project_path else []
            config.allowed_commands = ["python", "node", "npm", "pip", "cargo"]
            config.docker_network = "none"

        elif permission_level == PermissionLevel.FULL_FS:
            config.allowed_paths = []
            config.allowed_commands = ["python", "node", "npm", "pip", "cargo", "git", "docker"]
            config.docker_network = "bridge"

        return config

    def update_agent_permission(
        self,
        agent_type: str,
        permission_level: PermissionLevel
    ) -> None:
        """
        更新特定 Agent 的权限级别

        Args:
            agent_type: Agent 类型标识符
            permission_level: 新的权限级别
        """
        self._agent_permission_overrides[agent_type] = permission_level
        logger.info(f"更新 Agent 权限: {agent_type} -> {permission_level.name}")

    def update_agent_config(
        self,
        agent_type: str,
        config: SandboxConfig
    ) -> None:
        """
        更新特定 Agent 的完整配置

        Args:
            agent_type: Agent 类型标识符
            config: 新的沙箱配置
        """
        self._agent_configs[agent_type] = config
        logger.info(f"更新 Agent 配置: {agent_type}")

    def set_agent_allowed_paths(
        self,
        agent_type: str,
        paths: list
    ) -> None:
        """
        设置 Agent 允许访问的路径

        Args:
            agent_type: Agent 类型标识符
            paths: 允许的路径列表
        """
        config = self.get_agent_permissions(agent_type)
        config.allowed_paths = paths
        self._agent_configs[agent_type] = config
        logger.debug(f"更新 {agent_type} 允许路径: {paths}")

    def check_permission(
        self,
        config: SandboxConfig,
        operation: str,
        target: str = ""
    ) -> bool:
        """
        检查操作是否在权限范围内

        Args:
            config: 沙箱配置
            operation: 操作类型 (read, write, delete, network, command)
            target: 操作目标路径或资源

        Returns:
            bool: 是否允许该操作
        """
        # 只读模式禁止所有写操作
        if config.permission_level == PermissionLevel.READ_ONLY:
            if operation in ("write", "delete", "command", "network"):
                logger.warning(f"READ_ONLY 模式拒绝操作: {operation} on {target}")
                return False

        # 项目可写模式检查路径
        elif config.permission_level == PermissionLevel.PROJECT_WRITE:
            if operation == "write":
                if config.allowed_paths and target:
                    # 检查目标路径是否在允许的路径下
                    is_allowed = any(
                        target.startswith(allowed) if allowed else True
                        for allowed in config.allowed_paths
                    )
                    if not is_allowed:
                        logger.warning(f"路径不在允许范围内: {target}")
                        return False

            elif operation == "delete":
                logger.warning(f"PROJECT_WRITE 模式拒绝删除操作: {target}")
                return False

            elif operation == "network":
                logger.warning(f"PROJECT_WRITE 模式拒绝网络操作")
                return False

        # FULL_FS 模式允许所有操作（需要用户确认危险操作）
        return True

    def check_command_allowed(
        self,
        config: SandboxConfig,
        command: str
    ) -> bool:
        """
        检查命令是否在白名单内

        Args:
            config: 沙箱配置
            command: 要执行的命令

        Returns:
            bool: 命令是否允许执行
        """
        if not config.allowed_commands:
            return False
        return command in config.allowed_commands

    def get_all_agent_permissions(self) -> Dict[str, dict]:
        """
        获取所有 Agent 的当前权限配置

        Returns:
            dict: 各 Agent 类型的权限信息
        """
        result = {}
        all_types = set(AGENT_PERMISSION_MAP.keys()) | set(self._agent_permission_overrides.keys())

        for agent_type in all_types:
            config = self.get_agent_permissions(agent_type)
            result[agent_type] = {
                "type": agent_type,
                "permission_level": config.permission_level.name,
                "permission_value": int(config.permission_level),
                "docker_image": config.docker_image,
                "timeout_seconds": config.timeout_seconds,
                "customized": agent_type in self._agent_configs or agent_type in self._agent_permission_overrides,
            }

        return result

    def reset_agent_permission(self, agent_type: str) -> None:
        """
        重置 Agent 的权限配置为默认值

        Args:
            agent_type: Agent 类型标识符
        """
        self._agent_configs.pop(agent_type, None)
        self._agent_permission_overrides.pop(agent_type, None)
        logger.info(f"重置 Agent 权限为默认值: {agent_type}")


# 全局单例实例
permission_manager = PermissionManager()
