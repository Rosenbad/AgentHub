"""
Anthropic API 适配器: 支持 Claude 系列模型及兼容接口

API 格式: https://docs.anthropic.com/en/api/messages
端点: {base_url}/v1/messages
"""
import json
import logging
from typing import List, Dict, Any, Optional, AsyncGenerator

import httpx

from app.adapters.base import BaseAdapter

logger = logging.getLogger("agenthub.adapters.anthropic")


class AnthropicAdapter(BaseAdapter):
    """Anthropic Claude API 适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.anthropic_version = config.get("anthropic_version", "2023-06-01") if config else "2023-06-01"

    def _build_headers(self) -> dict:
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": self.anthropic_version,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def _convert_messages(self, messages: List[Dict[str, Any]]) -> tuple:
        """将 OpenAI 格式消息转为 Anthropic 格式，分离 system 和 messages"""
        system = ""
        anthropic_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            elif msg["role"] == "tool":
                # 工具结果 → Anthropic user message with tool_result content block
                anthropic_messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": msg.get("tool_call_id", ""),
                        "content": msg.get("content", ""),
                    }]
                })
            elif msg["role"] == "assistant" and msg.get("tool_calls"):
                # 助手消息含 tool_calls → Anthropic assistant with tool_use blocks
                content_blocks = []
                if msg.get("content"):
                    content_blocks.append({"type": "text", "text": msg["content"]})
                for tc in msg["tool_calls"]:
                    content_blocks.append({
                        "type": "tool_use",
                        "id": tc.get("id", ""),
                        "name": tc.get("function", {}).get("name", ""),
                        "input": json.loads(tc.get("function", {}).get("arguments", "{}")),
                    })
                anthropic_messages.append({"role": "assistant", "content": content_blocks})
            else:
                anthropic_messages.append({
                    "role": msg["role"],
                    "content": msg.get("content", ""),
                })
        return system, anthropic_messages

    def _build_payload(self, messages: List[Dict[str, Any]], stream: bool = False, tools=None, **kwargs) -> dict:
        max_tokens = kwargs.get("max_tokens", self.max_tokens)
        temperature = kwargs.get("temperature", self.temperature)
        system, anthropic_messages = self._convert_messages(messages)

        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": anthropic_messages,
            "stream": stream,
        }
        if system:
            payload["system"] = system
        if tools:
            payload["tools"] = tools
        return payload

    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """非流式聊天（带重试 + 自动续写）"""
        max_continues = kwargs.pop("max_continues", 5)
        full_text = ""
        current_messages = list(messages)

        for round_idx in range(max_continues + 1):
            async def _do_request():
                client = self._get_client()
                resp = await client.post(
                    "{}/v1/messages".format(self.base_url),
                    headers=self._build_headers(),
                    json=self._build_payload(current_messages, stream=False, **kwargs),
                )
                resp.raise_for_status()
                return resp.json()

            try:
                data = await self._retry_request(_do_request)

                usage = data.get("usage", {})
                self.last_prompt_tokens = usage.get("input_tokens", 0)
                self.last_completion_tokens = usage.get("output_tokens", 0)
                self.last_total_tokens = self.last_prompt_tokens + self.last_completion_tokens

                content_blocks = data.get("content", [])
                text_parts = [b.get("text", "") for b in content_blocks if b.get("type") == "text"]
                chunk = "".join(text_parts)
                full_text += chunk

                stop_reason = data.get("stop_reason", "")
                if stop_reason == "max_tokens" and round_idx < max_continues:
                    logger.info("[Anthropic] 输出被截断 (stop_reason=max_tokens), 自动续写 #%d", round_idx + 1)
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
                logger.error("Anthropic chat failed: %s", e)
                raise

        return full_text

    async def chat_with_tools(self, messages, tools=None, **kwargs) -> dict:
        """带工具定义的聊天，返回结构化响应（含 tool_calls）"""
        async def _do_request():
            client = self._get_client()
            resp = await client.post(
                "{}/v1/messages".format(self.base_url),
                headers=self._build_headers(),
                json=self._build_payload(messages, stream=False, tools=tools, **kwargs),
            )
            resp.raise_for_status()
            return resp.json()

        try:
            data = await self._retry_request(_do_request)

            usage = data.get("usage", {})
            self.last_prompt_tokens = usage.get("input_tokens", 0)
            self.last_completion_tokens = usage.get("output_tokens", 0)
            self.last_total_tokens = self.last_prompt_tokens + self.last_completion_tokens

            content_blocks = data.get("content", [])
            text_parts = []
            tool_calls = []
            for block in content_blocks:
                if block.get("type") == "text":
                    text_parts.append(block.get("text", ""))
                elif block.get("type") == "tool_use":
                    tool_calls.append({
                        "id": block.get("id", ""),
                        "function": {
                            "name": block.get("name", ""),
                            "arguments": json.dumps(block.get("input", {}), ensure_ascii=False),
                        }
                    })

            return {
                "content": "".join(text_parts),
                "tool_calls": tool_calls,
                "raw": data,
            }

        except httpx.ConnectError:
            error_msg = "[API 连接失败] 无法连接到 {}".format(self.base_url)
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except httpx.HTTPStatusError as e:
            error_msg = "[API HTTP 错误] {} {}: {}".format(e.response.status_code, e.response.reason_phrase, e.response.text[:200])
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except Exception as e:
            logger.error("Anthropic chat_with_tools failed: %s", e)
            raise

    async def chat_stream(
        self, messages: List[Dict[str, str]], **kwargs
    ) -> AsyncGenerator[str, None]:
        """流式聊天（带自动续写）"""
        max_continues = kwargs.pop("max_continues", 5)
        original_messages = list(messages)
        full_collected = ""

        for round_idx in range(max_continues + 1):
            stop_reason = None
            round_collected = ""
            try:
                # 构建续写上下文：原始消息 + 已有输出 + 继续提示
                if round_idx == 0:
                    call_messages = original_messages
                else:
                    call_messages = original_messages + [
                        {"role": "assistant", "content": full_collected},
                        {"role": "user", "content": "继续上面的内容，不要重复，直接接着写。"},
                    ]

                client = self._get_client()
                async with client.stream(
                    "POST",
                    "{}/v1/messages".format(self.base_url),
                    headers=self._build_headers(),
                    json=self._build_payload(call_messages, stream=True, **kwargs),
                    timeout=self.timeout,
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        payload_str = line[6:]
                        try:
                            event = json.loads(payload_str)
                            event_type = event.get("type", "")

                            if event_type == "content_block_delta":
                                delta = event.get("delta", {})
                                text = delta.get("text", "")
                                if text:
                                    round_collected += text
                                    yield text
                            elif event_type == "message_delta":
                                stop_reason = event.get("delta", {}).get("stop_reason", "")
                            elif event_type == "message_stop":
                                break
                        except json.JSONDecodeError:
                            continue

            except httpx.ConnectError:
                error_msg = "[API 连接失败] 无法连接到 {}".format(self.base_url)
                logger.error(error_msg)
                raise ConnectionError(error_msg)
            except Exception as e:
                logger.error("Anthropic chat_stream failed: %s", e)
                raise

            full_collected += round_collected

            if stop_reason == "max_tokens" and round_idx < max_continues:
                logger.info("[Anthropic] 流式输出被截断 (stop_reason=max_tokens), 自动续写 #%d", round_idx + 1)
                continue

            break

    async def chat_stream_with_tools(
        self, messages: List[Dict[str, Any]], tools=None, **kwargs
    ) -> dict:
        """流式带工具聊天：收集完整响应（含 tool_use blocks），返回结构化结果"""
        payload = self._build_payload(messages, stream=True, tools=tools, **kwargs)
        total_content = ""
        tool_calls = []
        current_tool = None

        try:
            client = self._get_client()
            async with client.stream(
                "POST",
                "{}/v1/messages".format(self.base_url),
                headers=self._build_headers(),
                json=payload,
                timeout=self.timeout,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    payload_str = line[6:]
                    try:
                        event = json.loads(payload_str)
                        event_type = event.get("type", "")

                        if event_type == "content_block_start":
                            block = event.get("content_block", {})
                            if block.get("type") == "tool_use":
                                current_tool = {
                                    "id": block.get("id", ""),
                                    "function": {"name": block.get("name", ""), "arguments": ""},
                                }
                        elif event_type == "content_block_delta":
                            delta = event.get("delta", {})
                            if delta.get("type") == "text_delta":
                                total_content += delta.get("text", "")
                            elif delta.get("type") == "input_json_delta":
                                if current_tool:
                                    current_tool["function"]["arguments"] += delta.get("partial_json", "")
                        elif event_type == "content_block_stop":
                            if current_tool:
                                tool_calls.append(current_tool)
                                current_tool = None
                        elif event_type == "message_stop":
                            break
                    except json.JSONDecodeError:
                        continue

            return {"content": total_content, "tool_calls": tool_calls, "raw": {}}

        except httpx.ConnectError:
            error_msg = "[API 连接失败] 无法连接到 {}".format(self.base_url)
            logger.error(error_msg)
            raise ConnectionError(error_msg)
        except Exception as e:
            logger.error("Anthropic chat_stream_with_tools failed: %s", e)
            raise
