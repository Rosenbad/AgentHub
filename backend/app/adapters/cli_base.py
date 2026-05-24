"""
CLI Adapter: 基于子进程的适配器基类

用于接入 Claude Code、Codex 等 CLI 工具。
通过 asyncio.create_subprocess_exec 管理进程生命周期。
"""
import asyncio
import logging
import os
import shutil
from abc import abstractmethod
from typing import Any, AsyncGenerator, Dict, List, Optional

from app.adapters.base import BaseAdapter

logger = logging.getLogger("agenthub.adapters.cli")


class CLIAdapter(BaseAdapter):
    """CLI 子进程适配器基类。

    子类必须实现:
      - _build_command(prompt, **kwargs) -> List[str]
      - _parse_output(stdout, stderr) -> str
      - _messages_to_prompt(messages) -> str
      - _parse_stream_line(line) -> Optional[str]
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        config = config or {}
        self.cli_path: str = config.get("cli_path", "")
        self.working_dir: str = config.get("working_dir", "")
        self.env_vars: Dict[str, str] = config.get("env_vars", {})
        self._process: Optional[asyncio.subprocess.Process] = None

    def _get_client(self):
        """CLI 适配器不使用 httpx。"""
        return None

    async def close(self):
        """终止运行中的子进程。"""
        if self._process and self._process.returncode is None:
            try:
                self._process.terminate()
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self._process.kill()
            except ProcessLookupError:
                pass
        self._process = None

    # ── 子类必须实现 ──

    @abstractmethod
    def _build_command(self, prompt: str, **kwargs) -> List[str]:
        """构建 CLI 命令参数列表。"""
        ...

    @abstractmethod
    def _parse_output(self, stdout: str, stderr: str) -> str:
        """解析 CLI 输出为文本回复。"""
        ...

    @abstractmethod
    def _messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        """将 OpenAI 格式消息转换为单个 prompt 字符串。"""
        ...

    @abstractmethod
    def _parse_stream_line(self, line: str) -> Optional[str]:
        """解析单行 stdout 输出为流式增量文本。返回 None 跳过该行。"""
        ...

    # ── 安全与环境 ──

    # 危险 shell 字符，禁止出现在命令参数中
    _DANGEROUS_CHARS = set('|;&$`\\><(){}[]!#~\'"')

    def _validate_cli_path(self) -> str:
        """校验 CLI 路径合法性，返回解析后的绝对路径。"""
        path = self.cli_path
        if not path:
            raise ValueError("cli_path 未配置")

        resolved = shutil.which(path)
        if not resolved:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                resolved = os.path.abspath(path)
            else:
                raise FileNotFoundError("CLI 不存在或不可执行: {}".format(path))
        if ".." in resolved:
            raise ValueError("CLI 路径包含非法字符: {}".format(resolved))
        return resolved

    @staticmethod
    def _sanitize_arg(arg: str) -> str:
        """清理命令参数，移除危险 shell 字符。

        使用 shlex.quote 风格的转义，但更严格：直接拒绝包含危险字符的参数。
        """
        dangerous = CLIAdapter._DANGEROUS_CHARS
        for ch in arg:
            if ch in dangerous:
                raise ValueError("命令参数包含非法字符 '{}': {}".format(ch, arg[:100]))
        return arg

    def _validate_command(self, cmd: List[str]) -> List[str]:
        """验证完整命令列表，确保所有参数安全。"""
        validated = [cmd[0]]  # cmd[0] 已由 _validate_cli_path 处理
        for arg in cmd[1:]:
            validated.append(self._sanitize_arg(arg))
        return validated

    def _build_env(self) -> Dict[str, str]:
        """构建子进程环境变量。"""
        env = os.environ.copy()
        env.update(self.env_vars)
        if self.api_key:
            env["ANTHROPIC_API_KEY"] = self.api_key
        return env

    # ── 核心方法 ──

    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        prompt = self._messages_to_prompt(messages)
        cmd = self._build_command(prompt, **kwargs)
        cmd[0] = self._validate_cli_path()
        cmd = self._validate_command(cmd)

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.working_dir or None,
                env=self._build_env(),
            )
            self._process = proc

            timeout = kwargs.get("timeout", self.timeout)
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
            return self._parse_output(
                stdout.decode("utf-8", errors="replace"),
                stderr.decode("utf-8", errors="replace"),
            )
        except asyncio.TimeoutError:
            await self.close()
            raise TimeoutError("CLI 执行超时 ({}s)".format(self.timeout))
        finally:
            self._process = None

    async def chat_stream(
        self, messages: List[Dict[str, str]], **kwargs
    ) -> AsyncGenerator[str, None]:
        prompt = self._messages_to_prompt(messages)
        cmd = self._build_command(prompt, **kwargs)
        cmd[0] = self._validate_cli_path()
        cmd = self._validate_command(cmd)

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.working_dir or None,
            env=self._build_env(),
        )
        self._process = proc

        try:
            async for line in proc.stdout:
                decoded = line.decode("utf-8", errors="replace").strip()
                if decoded:
                    delta = self._parse_stream_line(decoded)
                    if delta:
                        yield delta
        except Exception as e:
            yield "[CLI 流式错误] {}".format(e)
        finally:
            await self.close()
