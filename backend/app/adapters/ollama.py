"""
Ollama 适配器: 本地 Ollama 服务 (http://localhost:11434)
"""
import json
import logging
from typing import List, Dict, Any, Optional, AsyncGenerator

import httpx

from app.adapters.base import BaseAdapter

logger = logging.getLogger("agenthub.adapters.ollama")

# 最大自动续写轮次
MAX_AUTO_CONTINUES = 5


class OllamaAdapter(BaseAdapter):
    """Ollama 本地 LLM 适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        # Ollama 默认值
        if not self.model:
            self.model = "qwen3.5:9b"
        if not self.base_url:
            self.base_url = "http://localhost:11434"

    def _build_headers(self) -> dict:
        return {"Content-Type": "application/json"}

    def _build_payload(self, messages: list, stream: bool = False, tools=None, **kwargs) -> dict:
        temperature = kwargs.get("temperature", self.temperature)
        max_tokens = kwargs.get("max_tokens", self.max_tokens)
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if tools:
            payload["tools"] = tools
        return payload

    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """非流式聊天（带重试 + 自动续写）"""
        full_text = ""
        current_messages = list(messages)

        for round_idx in range(MAX_AUTO_CONTINUES + 1):
            async def _do_request():
                client = self._get_client()
                resp = await client.post(
                    "{}/api/chat".format(self.base_url),
                    headers=self._build_headers(),
                    json=self._build_payload(current_messages, stream=False, **kwargs),
                )
                resp.raise_for_status()
                return resp.json()

            try:
                data = await self._retry_request(_do_request)
                self.last_prompt_tokens = data.get("prompt_eval_count", 0)
                self.last_completion_tokens = data.get("eval_count", 0)
                self.last_total_tokens = self.last_prompt_tokens + self.last_completion_tokens

                chunk = data.get("message", {}).get("content", "")
                done = data.get("done", True)
                full_text += chunk

                # Ollama: done_reason == "length" 表示被截断
                done_reason = data.get("done_reason", "")
                if (done_reason == "length" or (not done and chunk)) and round_idx < MAX_AUTO_CONTINUES:
                    logger.info("[Ollama] 输出被截断 (done_reason=%s), 自动续写 #%d", done_reason, round_idx + 1)
                    current_messages = list(messages) + [
                        {"role": "assistant", "content": full_text},
                        {"role": "user", "content": "继续上面的内容，不要重复，直接接着写。"},
                    ]
                    continue

                return full_text

            except httpx.ConnectError:
                error_msg = "[Ollama 连接失败] 无法连接到 {}，请确认 Ollama 是否运行 (ollama serve)".format(self.base_url)
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except Exception as e:
                logger.error("Ollama chat failed: %s", e)
                raise

        return full_text

    async def chat_with_tools(self, messages, tools=None, **kwargs) -> dict:
        """带工具定义的聊天，返回结构化响应（含 tool_calls）"""
        async def _do_request():
            client = self._get_client()
            resp = await client.post(
                "{}/api/chat".format(self.base_url),
                headers=self._build_headers(),
                json=self._build_payload(messages, stream=False, tools=tools, **kwargs),
            )
            resp.raise_for_status()
            return resp.json()

        try:
            data = await self._retry_request(_do_request)
            self.last_prompt_tokens = data.get("prompt_eval_count", 0)
            self.last_completion_tokens = data.get("eval_count", 0)
            self.last_total_tokens = self.last_prompt_tokens + self.last_completion_tokens

            msg = data.get("message", {})
            content = msg.get("content", "")
            raw_tool_calls = msg.get("tool_calls", [])

            tool_calls = []
            for tc in raw_tool_calls:
                fn = tc.get("function", {})
                tool_calls.append({
                    "id": tc.get("id", ""),
                    "function": {
                        "name": fn.get("name", ""),
                        "arguments": json.dumps(fn.get("arguments", {}), ensure_ascii=False),
                    }
                })

            return {"content": content, "tool_calls": tool_calls, "raw": data}

        except httpx.ConnectError:
            error_msg = "[Ollama 连接失败] 无法连接到 {}".format(self.base_url)
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except Exception as e:
            logger.error("Ollama chat_with_tools failed: %s", e)
            raise

    async def chat_stream(
        self, messages: List[Dict[str, str]], **kwargs
    ) -> AsyncGenerator[str, None]:
        """流式聊天（带自动续写）"""
        original_messages = list(messages)
        full_collected = ""

        for round_idx in range(MAX_AUTO_CONTINUES + 1):
            done = False
            done_reason = ""
            round_collected = ""

            if round_idx == 0:
                call_messages = original_messages
            else:
                call_messages = original_messages + [
                    {"role": "assistant", "content": full_collected},
                    {"role": "user", "content": "继续上面的内容，不要重复，直接接着写。"},
                ]

            payload = self._build_payload(call_messages, stream=True, **kwargs)
            if round_idx == 0:
                logger.info("[Ollama chat_stream] 请求 %s/api/chat, model=%s, num_predict=%s, timeout=%s",
                             self.base_url, payload.get("model"), payload.get("options", {}).get("num_predict"), self.timeout)

            try:
                client = self._get_client()
                async with client.stream(
                    "POST",
                    "{}/api/chat".format(self.base_url),
                    headers=self._build_headers(),
                    json=payload,
                    timeout=self.timeout,
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = json.loads(line)
                            content = chunk.get("message", {}).get("content", "")
                            done = chunk.get("done", False)
                            done_reason = chunk.get("done_reason", "")
                            if content:
                                round_collected += content
                                yield content
                        except json.JSONDecodeError:
                            continue

            except httpx.ConnectError:
                error_msg = "[Ollama 连接失败] 无法连接到 {}".format(self.base_url)
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except Exception as e:
                logger.error("[Ollama chat_stream] 异常, 已接收%d字符: %s", len(full_collected) + len(round_collected), e)
                raise

            full_collected += round_collected

            if done_reason == "length" and round_idx < MAX_AUTO_CONTINUES:
                logger.info("[Ollama] 流式输出被截断 (done_reason=length), 自动续写 #%d, 已收集%d字符",
                            round_idx + 1, len(full_collected))
                continue

            break
