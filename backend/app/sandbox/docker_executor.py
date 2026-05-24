"""
Docker 沙箱执行器模块
在 Docker 容器中隔离执行代码
"""
import asyncio
import logging
import os
import tempfile
import uuid
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum

from .config import SandboxConfig

logger = logging.getLogger("agenthub.sandbox.docker")

# Docker 可用性标志
DOCKER_AVAILABLE = False
DOCKER_ERROR_MESSAGE = ""

from app.config import settings

# 本地执行模式：默认禁用。仅当显式设置 ALLOW_LOCAL_EXECUTION=True 时允许
# 本地执行无隔离保护，仅在受控开发环境中使用
ALLOW_LOCAL_EXECUTION = settings.allow_local_execution

try:
    import docker
    docker_client = docker.from_env()
    docker_client.ping()
    DOCKER_AVAILABLE = True
    logger.info("Docker 连接成功，沙箱模式已启用")
except Exception as e:
    DOCKER_AVAILABLE = False
    DOCKER_ERROR_MESSAGE = str(e)
    logger.warning(f"Docker 不可用: {e}，将使用本地执行模式")


class ExecutionStatus(Enum):
    """执行状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class ExecutionResult:
    """
    执行结果数据类
    """
    status: ExecutionStatus
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    execution_time: float = 0.0
    error_message: Optional[str] = None
    container_id: Optional[str] = None
    output_lines: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_success(self) -> bool:
        """判断执行是否成功"""
        return self.status == ExecutionStatus.COMPLETED and self.exit_code == 0

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "status": self.status.value,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "execution_time": self.execution_time,
            "error_message": self.error_message,
            "metadata": self.metadata,
        }


class LocalExecutor:
    """
    本地执行器（无 Docker 时的后备方案）
    注意：本地执行保留预览功能，但无法提供隔离保护
    """

    def __init__(self, config: SandboxConfig):
        self.config = config

    async def execute_code(
        self,
        code: str,
        language: str,
        working_dir: str = "/workspace",
        stdin: str = ""
    ) -> ExecutionResult:
        """在本地执行代码（不推荐用于不受信任的代码）"""
        import time
        import subprocess

        start_time = time.time()
        result = ExecutionResult(status=ExecutionStatus.RUNNING)

        # 确定执行命令
        if language.lower() in ("python", "py"):
            cmd = ["python", "-c", code]
        elif language.lower() in ("javascript", "js", "node"):
            cmd = ["node", "-e", code]
        elif language.lower() in ("bash", "shell", "sh"):
            cmd = ["bash", "-c", code]
        else:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error_message=f"不支持的语言: {language}",
            )

        try:
            # 检查命令是否在白名单内
            if self.config.allowed_commands:
                base_cmd = cmd[0]
                if base_cmd not in self.config.allowed_commands:
                    return ExecutionResult(
                        status=ExecutionStatus.FAILED,
                        error_message=f"命令 '{base_cmd}' 不在允许列表中",
                    )

            # 执行代码（Windows 兼容：使用 subprocess.run）
            cwd = working_dir if os.path.exists(working_dir) else None
            import sys
            if sys.platform == 'win32':
                process = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=self.config.timeout_seconds,
                    cwd=cwd,
                    input=stdin.encode() if stdin else None,
                )
                result.stdout = process.stdout.decode('utf-8', errors='replace')
                result.stderr = process.stderr.decode('utf-8', errors='replace')
                result.exit_code = process.returncode
                result.status = ExecutionStatus.COMPLETED
            else:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                )
                try:
                    stdout, stderr = await asyncio.wait_for(
                        process.communicate(input=stdin.encode() if stdin else None),
                        timeout=self.config.timeout_seconds
                    )
                    result.stdout = stdout.decode('utf-8', errors='replace')
                    result.stderr = stderr.decode('utf-8', errors='replace')
                    result.exit_code = process.returncode
                    result.status = ExecutionStatus.COMPLETED
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                    result.status = ExecutionStatus.TIMEOUT
                    result.error_message = f"执行超时（{self.config.timeout_seconds}秒）"

        except subprocess.TimeoutExpired:
            result.status = ExecutionStatus.TIMEOUT
            result.error_message = f"执行超时（{self.config.timeout_seconds}秒）"
        except Exception as e:
            result.status = ExecutionStatus.FAILED
            result.error_message = str(e)
            logger.exception("本地执行失败")

        result.execution_time = time.time() - start_time
        result.metadata = {
            "executor": "local",
            "mode": "unsafe_fallback",
            "warning": "本地执行模式，无隔离保护",
        }

        return result

    async def execute_code_stream(
        self,
        code: str,
        language: str,
        working_dir: str = "/workspace",
        stdin: str = "",
    ):
        """流式执行代码，逐行 yield 输出"""
        import time

        if language.lower() in ("python", "py"):
            cmd = ["python", "-c", code]
        elif language.lower() in ("javascript", "js", "node"):
            cmd = ["node", "-e", code]
        elif language.lower() in ("bash", "shell", "sh"):
            cmd = ["bash", "-c", code]
        else:
            yield {"type": "error", "data": f"不支持的语言: {language}"}
            return

        if self.config.allowed_commands:
            base_cmd = cmd[0]
            if base_cmd not in self.config.allowed_commands:
                yield {"type": "error", "data": f"命令 '{base_cmd}' 不在允许列表中"}
                return

        start_time = time.time()
        cwd = working_dir if os.path.exists(working_dir) else None

        try:
            import sys
            if sys.platform == 'win32':
                # Windows: 使用 subprocess.run 后一次性返回
                import subprocess
                process = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=self.config.timeout_seconds,
                    cwd=cwd,
                    input=stdin.encode() if stdin else None,
                )
                stdout_text = process.stdout.decode('utf-8', errors='replace')
                for line in stdout_text.splitlines():
                    yield {"type": "output", "data": line}
                stderr_text = process.stderr.decode('utf-8', errors='replace').strip()
                if stderr_text:
                    yield {"type": "stderr", "data": stderr_text}
                elapsed = time.time() - start_time
                yield {
                    "type": "exit",
                    "data": {
                        "exit_code": process.returncode,
                        "execution_time": round(elapsed, 3),
                        "executor": "local",
                    },
                }
            else:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                )
                try:
                    async for line in process.stdout:
                        yield {"type": "output", "data": line.decode("utf-8", errors="replace").rstrip("\n")}
                    stderr_data = await asyncio.wait_for(
                        process.stderr.read(), timeout=self.config.timeout_seconds
                    )
                    stderr_text = stderr_data.decode("utf-8", errors="replace").strip()
                    await process.wait()
                    elapsed = time.time() - start_time
                    if stderr_text:
                        yield {"type": "stderr", "data": stderr_text}
                    yield {
                        "type": "exit",
                        "data": {
                            "exit_code": process.returncode,
                            "execution_time": round(elapsed, 3),
                            "executor": "local",
                        },
                    }
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                    yield {"type": "error", "data": f"执行超时（{self.config.timeout_seconds}秒）"}

        except subprocess.TimeoutExpired:
            yield {"type": "error", "data": f"执行超时（{self.config.timeout_seconds}秒）"}
        except Exception as e:
            yield {"type": "error", "data": str(e)}

    async def execute_command(
        self,
        command: str,
        args: List[str]
    ) -> ExecutionResult:
        """执行白名单命令"""
        if not self.config.allowed_commands:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error_message="未配置允许的命令"
            )

        if command not in self.config.allowed_commands:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error_message=f"命令 '{command}' 不在允许列表中"
            )

        return await self.execute_code(command + " " + " ".join(args), "bash")


class DockerExecutor:
    """
    Docker 容器隔离执行器
    在 Docker 容器中安全地执行代码
    """

    def __init__(self, config: SandboxConfig):
        self.config = config
        self._client = None
        self._containers: List[str] = []  # 跟踪创建的容器

        if not DOCKER_AVAILABLE:
            logger.warning("Docker 不可用，DockerExecutor 将使用后备执行器")
            self._fallback = LocalExecutor(config)
        else:
            try:
                self._client = docker_client
                self._client.ping()
            except Exception as e:
                logger.error(f"Docker 连接失败: {e}")
                self._fallback = LocalExecutor(config)

    async def execute_code(
        self,
        code: str,
        language: str,
        working_dir: str = "/workspace",
        stdin: str = ""
    ) -> ExecutionResult:
        """
        在 Docker 容器中执行代码

        Args:
            code: 要执行的代码
            language: 代码语言
            working_dir: 工作目录
            stdin: 标准输入

        Returns:
            ExecutionResult: 执行结果
        """
        # 如果 Docker 不可用，使用后备执行器
        if self._fallback:
            logger.warning("使用本地执行器（Docker 不可用）")
            return await self._fallback.execute_code(code, language, working_dir, stdin)

        import time
        container = None
        result = ExecutionResult(status=ExecutionStatus.RUNNING)
        start_time = time.time()

        try:
            # 1. 启动容器
            container = await self._start_container()
            if container is None:
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    error_message="无法启动容器"
                )

            result.container_id = container.id
            self._containers.append(container.id)

            # 2. 确定执行命令和文件扩展名
            if language.lower() in ("python", "py"):
                filename = "/tmp/exec_code.py"
                exec_cmd = ["python", filename]
            elif language.lower() in ("javascript", "js", "node"):
                filename = "/tmp/exec_code.js"
                exec_cmd = ["node", filename]
            else:
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    error_message=f"不支持的语言: {language}"
                )

            # 3. 写入代码文件
            import base64
            code_bytes = code.encode('utf-8')
            code_b64 = base64.b64encode(code_bytes).decode('utf-8')

            container.exec_run(
                f"echo '{code_b64}' | base64 -d > {filename}",
                workdir=working_dir
            )

            # 4. 执行代码（带超时）
            exec_result = await self._execute_with_timeout(
                container,
                exec_cmd,
                stdin,
                self.config.timeout_seconds
            )

            result.stdout = exec_result.get("stdout", "")
            result.stderr = exec_result.get("stderr", "")
            result.exit_code = exec_result.get("exit_code", 0)
            result.status = exec_result.get("status", ExecutionStatus.COMPLETED)
            result.output_lines = result.stdout.split('\n')

        except Exception as e:
            result.status = ExecutionStatus.FAILED
            result.error_message = str(e)
            logger.exception("Docker 执行失败")

        finally:
            # 5. 清理容器
            if container:
                await self._cleanup_container(container)
            result.execution_time = time.time() - start_time

        result.metadata = {
            "executor": "docker",
            "docker_image": self.config.docker_image,
            "network": self.config.docker_network,
        }

        return result

    async def execute_code_stream(
        self,
        code: str,
        language: str,
        working_dir: str = "/workspace",
        stdin: str = "",
    ):
        """流式执行代码，逐行 yield 输出"""
        if self._fallback:
            async for chunk in self._fallback.execute_code_stream(code, language, working_dir, stdin):
                yield chunk
            return

        import time
        container = None
        start_time = time.time()

        try:
            container = await self._start_container()
            if container is None:
                yield {"type": "error", "data": "无法启动容器"}
                return

            yield {"type": "container", "data": container.id}

            if language.lower() in ("python", "py"):
                filename = "/tmp/exec_code.py"
                exec_cmd = ["python", "-u", filename]  # -u 无缓冲
            elif language.lower() in ("javascript", "js", "node"):
                filename = "/tmp/exec_code.js"
                exec_cmd = ["node", filename]
            else:
                yield {"type": "error", "data": f"不支持的语言: {language}"}
                return

            import base64
            code_b64 = base64.b64encode(code.encode("utf-8")).decode("utf-8")
            container.exec_run(f"echo '{code_b64}' | base64 -d > {filename}", workdir=working_dir)

            # 流式执行
            exec_stream = container.exec_run(
                exec_cmd, stdin=True, socket=True, workdir="/workspace"
            )

            if stdin:
                import socket
                try:
                    exec_stream.sock.send(stdin.encode())
                    exec_stream.sock.shutdown(socket.SHUT_WR)
                except Exception:
                    pass

            # 逐块读取输出
            while True:
                if time.time() - start_time > self.config.timeout_seconds:
                    yield {"type": "error", "data": f"执行超时（{self.config.timeout_seconds}秒）"}
                    break
                try:
                    chunk = exec_stream.output.read(4096)
                    if not chunk:
                        break
                    text = chunk.decode("utf-8", errors="replace")
                    for line in text.splitlines():
                        yield {"type": "output", "data": line}
                except Exception:
                    break

            exec_inspect = container.api.inspect_exec(exec_stream.exec_id)
            exit_code = exec_inspect.get("ExitCode", 0)
            elapsed = time.time() - start_time
            yield {
                "type": "exit",
                "data": {
                    "exit_code": exit_code,
                    "execution_time": round(elapsed, 3),
                    "executor": "docker",
                    "container_id": container.id,
                },
            }

        except Exception as e:
            yield {"type": "error", "data": str(e)}
        finally:
            if container:
                await self._cleanup_container(container)

    async def execute_command(
        self,
        command: str,
        args: List[str]
    ) -> ExecutionResult:
        """
        执行白名单命令

        Args:
            command: 命令名称
            args: 命令参数

        Returns:
            ExecutionResult: 执行结果
        """
        # 检查命令是否在白名单
        if command not in self.config.allowed_commands:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                error_message=f"命令 '{command}' 不在允许列表中"
            )

        full_command = " ".join([command] + args)
        return await self.execute_code(full_command, "bash")

    async def _start_container(self):
        """启动 Docker 容器"""
        if not self._client:
            return None

        try:
            container = self._client.containers.run(
                self.config.docker_image,
                detach=True,
                mem_limit=self.config.memory_limit,
                cpu_period=100000,
                cpu_quota=int(self.config.cpu_limit * 100000),
                network_mode=self.config.docker_network,
                volumes=self._get_volumes(),
                working_dir="/workspace",
                command="sleep 3600",  # 保持容器运行
                remove=False,
                security_opt=["no-new-privileges:true"],
                cap_drop=["ALL"],
                pids_limit=256,
                read_only=False,
            )

            await asyncio.sleep(1)

            # 检查容器状态
            container.reload()
            if container.status != "running":
                container.remove(force=True)
                return None

            return container

        except Exception as e:
            logger.error(f"启动容器失败: {e}")
            return None

    def _get_volumes(self) -> Dict[str, dict]:
        """获取挂载卷配置"""
        volumes = {}

        # 挂载项目路径（只读或读写取决于权限）
        for path in self.config.allowed_paths:
            if os.path.exists(path):
                if self.config.permission_level.value >= 2:  # PROJECT_WRITE 或更高
                    volumes[path] = {"bind": path, "mode": "rw"}
                else:
                    volumes[path] = {"bind": path, "mode": "ro"}

        # 使用容器内独立的 /tmp 目录（不挂载宿主 /tmp，避免敏感文件泄露）

        return volumes

    async def _execute_with_timeout(
        self,
        container,
        cmd: List[str],
        stdin: str,
        timeout: int
    ) -> Dict[str, Any]:
        """在容器中执行命令并处理超时"""
        import time

        try:
            # 使用 exec_run 执行命令
            exec_stream = container.exec_run(
                cmd,
                stdin=True,
                socket=True,
                workdir="/workspace"
            )

            # 如果有标准输入，发送它
            if stdin:
                import socket
                try:
                    exec_stream.sock.send(stdin.encode())
                    exec_stream.sock.shutdown(socket.SHUT_WR)
                except Exception:
                    pass

            # 收集输出
            stdout = ""
            stderr = ""
            start_time = time.time()

            # 分块读取输出
            while True:
                if time.time() - start_time > timeout:
                    # 超时
                    try:
                        exec_stream.sock.close()
                    except Exception:
                        pass
                    return {
                        "status": ExecutionStatus.TIMEOUT,
                        "stdout": stdout,
                        "stderr": stderr,
                        "exit_code": -1,
                        "error": f"执行超时（{timeout}秒）"
                    }

                try:
                    chunk = exec_stream.output.read(4096)
                    if not chunk:
                        break
                    stdout += chunk.decode('utf-8', errors='replace')
                except Exception:
                    break

            # 获取退出码
            exec_inspect = container.api.inspect_exec(exec_stream.exec_id)
            exit_code = exec_inspect.get("ExitCode", 0)

            return {
                "status": ExecutionStatus.COMPLETED,
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": exit_code,
            }

        except Exception as e:
            return {
                "status": ExecutionStatus.FAILED,
                "stdout": "",
                "stderr": str(e),
                "exit_code": -1,
            }

    async def _cleanup_container(self, container) -> None:
        """清理容器"""
        try:
            if container and container.id in self._containers:
                container.stop(timeout=5)
                container.remove(force=True)
                self._containers.remove(container.id)
                logger.debug(f"容器已清理: {container.id}")
        except Exception as e:
            logger.warning(f"清理容器失败: {e}")

    async def cleanup_all(self) -> None:
        """清理所有容器"""
        for container_id in self._containers[:]:
            try:
                container = self._client.containers.get(container_id)
                container.stop(timeout=5)
                container.remove(force=True)
                logger.debug(f"容器已清理: {container_id}")
            except Exception as e:
                logger.warning(f"清理容器 {container_id} 失败: {e}")
        self._containers.clear()


def create_executor(config: SandboxConfig) -> Any:
    """
    工厂函数：根据配置创建合适的执行器

    Args:
        config: 沙箱配置

    Returns:
        DockerExecutor 或 LocalExecutor 实例
    """
    if DOCKER_AVAILABLE:
        return DockerExecutor(config)
    elif ALLOW_LOCAL_EXECUTION:
        logger.warning("Docker 不可用，已启用本地执行模式（ALLOW_LOCAL_EXECUTION=1）: %s", DOCKER_ERROR_MESSAGE)
        return LocalExecutor(config)
    else:
        raise RuntimeError(
            "Docker 不可用，且未启用本地执行回退。"
            "请安装并启动 Docker，或设置环境变量 ALLOW_LOCAL_EXECUTION=1 允许不安全的本地执行。"
            "\nDocker 错误: {}".format(DOCKER_ERROR_MESSAGE)
        )


def check_docker_status() -> Dict[str, Any]:
    """
    检查 Docker 状态

    Returns:
        dict: Docker 状态信息，包含 local_execution_allowed 标志
    """
    return {
        "available": DOCKER_AVAILABLE,
        "error": DOCKER_ERROR_MESSAGE if not DOCKER_AVAILABLE else None,
        "version": None,
        "local_execution_allowed": ALLOW_LOCAL_EXECUTION,
    } if DOCKER_AVAILABLE else {
        "available": DOCKER_AVAILABLE,
        "error": DOCKER_ERROR_MESSAGE,
        "local_execution_allowed": ALLOW_LOCAL_EXECUTION,
    }
