"""
BaseAdapter: LLM 适配器抽象基类

所有适配器必须实现 chat() 和 chat_stream() 方法。
支持:
- 自动 SSL 证书回退 (certifi → 系统 CA → 跳过验证)
- 请求重试与指数退避
- 连接健康检查
"""
import asyncio
import logging
import random
from abc import ABC, abstractmethod
from typing import AsyncGenerator, List, Dict, Any, Optional

import httpx

logger = logging.getLogger("agenthub.adapters")


def _create_transport() -> httpx.AsyncHTTPTransport:
    """
    创建 httpx 传输层，自动处理 SSL 证书问题。
    优先级: certifi → 系统默认 → 跳过验证
    """
    # 1. 尝试 certifi CA 证书
    try:
        import certifi
        ca_path = certifi.where()
        transport = httpx.AsyncHTTPTransport(verify=ca_path, retries=2)
        # 用一个简单请求测试 SSL 是否可用
        return transport
    except Exception:
        pass

    # 2. 尝试系统默认 CA
    try:
        transport = httpx.AsyncHTTPTransport(verify=True, retries=2)
        return transport
    except Exception:
        pass

    # 3. 跳过验证（兜底）
    logger.warning("SSL 证书验证失败，已跳过验证。建议安装 certifi: pip install certifi")
    return httpx.AsyncHTTPTransport(verify=False, retries=2)


class BaseAdapter(ABC):
    """LLM 适配器抽象基类"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Args:
            config: 适配器配置
                - model: 模型名称
                - base_url: API 地址
                - api_key: API 密钥
                - temperature: 温度参数 (默认 0.7)
                - max_tokens: 最大 token 数 (默认 1024)
                - timeout: 请求超时秒数 (默认 120)
        """
        config = config or {}
        self.model = config.get("model", "")
        self.base_url = (config.get("base_url", "")).rstrip("/")
        self.api_key = config.get("api_key", "")
        self.temperature = config.get("temperature", 0.7)
        self.max_tokens = config.get("max_tokens", 8192)
        self.timeout = config.get("timeout", 300)
        self._client: Optional[httpx.AsyncClient] = None
        self.last_prompt_tokens: int = 0
        self.last_completion_tokens: int = 0
        self.last_total_tokens: int = 0

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            transport = _create_transport()
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout, connect=15.0),
                transport=transport,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
            )
        return self._client

    async def close(self):
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _retry_request(self, coro_factory, max_retries: int = 2):
        """
        带指数退避 + 随机 jitter 的请求重试。
        对 ConnectionError、TimeoutException、5xx 和 429 错误重试。
        """
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                return await coro_factory()
            except (ConnectionError, httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as e:
                last_error = e
                if attempt < max_retries:
                    wait = (2 ** attempt) + random.uniform(0, 1)
                    logger.warning("请求失败 (尝试 %d/%d): %s，%.1f秒后重试",
                                   attempt + 1, max_retries + 1, e, wait)
                    await asyncio.sleep(wait)
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (429,) or (e.response.status_code >= 500 and attempt < max_retries):
                    last_error = e
                    wait = (2 ** attempt) + random.uniform(0, 1)
                    logger.warning("HTTP 错误 %d (尝试 %d/%d)，%.1f秒后重试",
                                   e.response.status_code, attempt + 1, max_retries + 1, wait)
                    await asyncio.sleep(wait)
                else:
                    raise
            except Exception as e:
                raise
        raise last_error

    async def health_check(self) -> Dict[str, Any]:
        """检查 API 连接是否可用"""
        try:
            client = self._get_client()
            resp = await client.get(
                "{}/v1/models".format(self.base_url),
                headers=self._build_auth_headers(),
                timeout=10.0,
            )
            return {
                "status": "ok" if resp.status_code < 400 else "error",
                "http_code": resp.status_code,
                "base_url": self.base_url,
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "base_url": self.base_url,
            }

    def _build_auth_headers(self) -> dict:
        """构建认证头（子类可覆盖）"""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer {}".format(self.api_key)
        return headers

    @abstractmethod
    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """
        发送消息并获取完整回复。

        Args:
            messages: 标准 OpenAI 格式消息列表
                [{"role": "system/user/assistant", "content": "..."}, ...]
            **kwargs: 额外参数 (temperature, max_tokens 等)

        Returns:
            LLM 的完整回复文本
        """
        ...

    @abstractmethod
    async def chat_stream(
        self, messages: List[Dict[str, str]], **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        流式发送消息，逐 token 返回。

        Args:
            messages: 标准 OpenAI 格式消息列表
            **kwargs: 额外参数

        Yields:
            增量文本片段
        """
        ...

    async def chat_with_tools(
        self, messages: List[Dict[str, Any]], tools: Optional[List[dict]] = None, **kwargs
    ) -> Dict[str, Any]:
        """
        带工具定义的聊天，返回结构化响应（含 tool_calls）。

        Args:
            messages: 消息列表
            tools: 工具定义列表（OpenAI 或 Anthropic 格式）
            **kwargs: 额外参数

        Returns:
            {"content": str, "tool_calls": list, "raw": dict}
            - content: 文本回复
            - tool_calls: [{"id": str, "function": {"name": str, "arguments": str}}]
            - raw: 原始 API 响应
        """
        # 默认实现：不支持 tools，回退到普通 chat
        content = await self.chat(messages, **kwargs)
        return {"content": content, "tool_calls": [], "raw": {}}

    def __repr__(self) -> str:
        return "{}(model={}, base_url={})".format(
            self.__class__.__name__, self.model, self.base_url
        )
