"""
OpenAI 兼容适配器: 兼容 OpenAI Chat Completions API 格式

支持:
- OpenAI API
- DeepSeek API (https://api.deepseek.com)
- 通义千问 API (DashScope)
- 任何兼容 /v1/chat/completions 的 API
"""
import json
import logging
from typing import List, Dict, Any, Optional, AsyncGenerator

import httpx

from app.adapters.base import BaseAdapter

logger = logging.getLogger("agenthub.adapters.openai")

# 最大自动续写轮次
MAX_AUTO_CONTINUES = 5


class OpenAICompatibleAdapter(BaseAdapter):
    """OpenAI 兼容 API 适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)

    def _build_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer {}".format(self.api_key)
        return headers

    def _build_payload(self, messages: list, stream: bool = False, tools=None, **kwargs) -> dict:
        temperature = kwargs.get("temperature", self.temperature)
        max_tokens = kwargs.get("max_tokens", self.max_tokens)
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        return payload

    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """非流式聊天（带重试 + 自动续写）"""
        full_text = ""
        current_messages = list(messages)

        for round_idx in range(MAX_AUTO_CONTINUES + 1):
            async def _do_request():
                client = self._get_client()
                resp = await client.post(
                    "{}/v1/chat/completions".format(self.base_url),
                    headers=self._build_headers(),
                    json=self._build_payload(current_messages, stream=False, **kwargs),
                )
                resp.raise_for_status()
                return resp.json()

            try:
                data = await self._retry_request(_do_request)
                usage = data.get("usage", {})
                self.last_prompt_tokens = usage.get("prompt_tokens", 0)
                self.last_completion_tokens = usage.get("completion_tokens", 0)
                self.last_total_tokens = usage.get("total_tokens", 0)

                choice = data.get("choices", [{}])[0]
                chunk = choice.get("message", {}).get("content", "") or ""
                finish_reason = choice.get("finish_reason", "")
                full_text += chunk

                if finish_reason == "length" and round_idx < MAX_AUTO_CONTINUES:
                    logger.info("[OpenAI] 输出被截断 (finish_reason=length), 自动续写 #%d", round_idx + 1)
                    current_messages = list(messages) + [
                        {"role": "assistant", "content": full_text},
                        {"role": "user", "content": "继续上面的内容，不要重复，直接接着写。"},
                    ]
                    continue

                return full_text

            except httpx.ConnectError:
                error_msg = "[API 连接失败] 无法连接到 {}，请检查网络或 API 地址".format(self.base_url)
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except httpx.HTTPStatusError as e:
                error_msg = "[API HTTP 错误] {} {}: {}".format(e.response.status_code, e.response.reason_phrase, e.response.text[:200])
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except Exception as e:
                logger.error("OpenAI-compatible chat failed: %s", e)
                raise

        return full_text

    async def chat_with_tools(self, messages, tools=None, **kwargs) -> dict:
        """带工具定义的聊天，返回结构化响应（含 tool_calls）"""
        async def _do_request():
            client = self._get_client()
            resp = await client.post(
                "{}/v1/chat/completions".format(self.base_url),
                headers=self._build_headers(),
                json=self._build_payload(messages, stream=False, tools=tools, **kwargs),
            )
            resp.raise_for_status()
            return resp.json()

        try:
            data = await self._retry_request(_do_request)
            usage = data.get("usage", {})
            self.last_prompt_tokens = usage.get("prompt_tokens", 0)
            self.last_completion_tokens = usage.get("completion_tokens", 0)
            self.last_total_tokens = usage.get("total_tokens", 0)

            msg = data.get("choices", [{}])[0].get("message", {})
            content = msg.get("content", "") or ""
            raw_tool_calls = msg.get("tool_calls", [])

            tool_calls = []
            for tc in raw_tool_calls:
                tool_calls.append({
                    "id": tc.get("id", ""),
                    "function": {
                        "name": tc.get("function", {}).get("name", ""),
                        "arguments": tc.get("function", {}).get("arguments", "{}"),
                    }
                })

            return {"content": content, "tool_calls": tool_calls, "raw": data}

        except httpx.ConnectError:
            error_msg = "[API 连接失败] 无法连接到 {}，请检查网络或 API 地址".format(self.base_url)
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except httpx.HTTPStatusError as e:
            error_msg = "[API HTTP 错误] {} {}: {}".format(e.response.status_code, e.response.reason_phrase, e.response.text[:200])
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except Exception as e:
            logger.error("OpenAI chat_with_tools failed: %s", e)
            raise

    async def chat_stream(
        self, messages: List[Dict[str, str]], **kwargs
    ) -> AsyncGenerator[str, None]:
        """流式聊天（带自动续写）"""
        original_messages = list(messages)
        full_collected = ""

        for round_idx in range(MAX_AUTO_CONTINUES + 1):
            finish_reason = None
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
                logger.info("[chat_stream] 请求 %s/v1/chat/completions, model=%s, max_tokens=%s, timeout=%s",
                             self.base_url, payload.get("model"), payload.get("max_tokens"), self.timeout)

            try:
                client = self._get_client()
                async with client.stream(
                    "POST",
                    "{}/v1/chat/completions".format(self.base_url),
                    headers=self._build_headers(),
                    json=payload,
                    timeout=self.timeout,
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        payload_str = line[6:]
                        if payload_str.strip() == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload_str)
                            choice = chunk.get("choices", [{}])[0]
                            delta = choice.get("delta", {})
                            content = delta.get("content", "")
                            fr = choice.get("finish_reason")
                            if fr:
                                finish_reason = fr
                            if content:
                                round_collected += content
                                yield content
                        except json.JSONDecodeError:
                            continue

            except httpx.ConnectError:
                error_msg = "[API 连接失败] 无法连接到 {}".format(self.base_url)
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except Exception as e:
                logger.error("[chat_stream] 异常, 已接收%d字符: %s", len(full_collected) + len(round_collected), e)
                raise

            full_collected += round_collected

            if finish_reason == "length" and round_idx < MAX_AUTO_CONTINUES:
                logger.info("[OpenAI] 流式输出被截断 (finish_reason=length), 自动续写 #%d, 已收集%d字符",
                            round_idx + 1, len(full_collected))
                continue

            break

    async def chat_stream_with_tools(
        self, messages: List[Dict[str, Any]], tools=None, **kwargs
    ) -> dict:
        """流式带工具聊天：收集完整响应（含 tool_calls），返回结构化结果"""
        payload = self._build_payload(messages, stream=True, tools=tools, **kwargs)
        total_content = ""
        tool_calls_acc = {}  # index -> {id, name, arguments_parts}

        try:
            client = self._get_client()
            async with client.stream(
                "POST",
                "{}/v1/chat/completions".format(self.base_url),
                headers=self._build_headers(),
                json=payload,
                timeout=self.timeout,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    payload_str = line[6:]
                    if payload_str.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload_str)
                        choice = chunk.get("choices", [{}])[0]
                        delta = choice.get("delta", {})

                        # 文本内容
                        content = delta.get("content", "")
                        if content:
                            total_content += content

                        # 工具调用增量
                        for tc_delta in delta.get("tool_calls", []):
                            idx = tc_delta.get("index", 0)
                            if idx not in tool_calls_acc:
                                tool_calls_acc[idx] = {
                                    "id": tc_delta.get("id", ""),
                                    "name": "",
                                    "arguments": "",
                                }
                            if tc_delta.get("id"):
                                tool_calls_acc[idx]["id"] = tc_delta["id"]
                            fn = tc_delta.get("function", {})
                            if fn.get("name"):
                                tool_calls_acc[idx]["name"] += fn["name"]
                            if fn.get("arguments"):
                                tool_calls_acc[idx]["arguments"] += fn["arguments"]

                    except json.JSONDecodeError:
                        continue

            # 组装结果
            tool_calls = []
            for idx in sorted(tool_calls_acc.keys()):
                tc = tool_calls_acc[idx]
                tool_calls.append({
                    "id": tc["id"],
                    "function": {"name": tc["name"], "arguments": tc["arguments"]},
                })

            return {"content": total_content, "tool_calls": tool_calls, "raw": {}}

        except httpx.ConnectError:
            error_msg = "[API 连接失败] 无法连接到 {}".format(self.base_url)
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except Exception as e:
            logger.error("[chat_stream_with_tools] 异常: %s", e)
            raise
