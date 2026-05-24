"""
上下文压缩器 (Context Compressor)

实现智能上下文压缩策略：
- 轻量压缩：保留每 3 条消息摘要一条，保留所有系统消息和关键决策
- 深度压缩：仅保留关键事实 + 问题/解决方案对 + 最终结论

压缩触发条件：
- 单会话超过 20 条消息时触发轻量压缩
- 超过 50 条消息时触发深度压缩
- 单次请求 token 超过 3000 时紧急压缩
"""
import logging
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from app.models.chat import ChatMessage
from app.models.memory import MemoryIdentity, MemoryKeyFact, MemorySummary

logger = logging.getLogger("agenthub.memory.compressor")


@dataclass
class CompressedContext:
    """压缩后的上下文"""
    original_count: int
    compressed_count: int
    compression_type: str
    content: str
    key_points: List[str] = field(default_factory=list)
    preserved_seqs: List[int] = field(default_factory=list)
    tokens_used: int = 0
    compression_ratio: float = 0.0


@dataclass
class MessageChunk:
    """消息块"""
    seq: int
    role: str
    sender: str
    content: str
    is_system: bool = False
    is_decision: bool = False
    is_question: bool = False
    is_answer: bool = False


class ContextCompressor:
    """
    上下文压缩器

    提供智能的上下文压缩功能，支持：
    - 轻量压缩：保留主要对话脉络
    - 深度压缩：只保留关键信息
    - 紧急压缩：快速减少 token 数量
    """

    LIGHT_THRESHOLD = 20
    DEEP_THRESHOLD = 50
    EMERGENCY_THRESHOLD = 3000

    def __init__(self):
        """初始化压缩器"""
        pass

    def should_compress(
        self,
        messages: List[ChatMessage],
        current_tokens: int = 0,
        auto_activate_threshold: int = 3
    ) -> Tuple[bool, str]:
        """
        判断是否需要压缩

        Args:
            messages: 消息列表
            current_tokens: 当前 token 数量
            auto_activate_threshold: 自动激活阈值（消息轮数）

        Returns:
            (是否需要压缩, 压缩类型)
        """
        msg_count = len(messages)

        if current_tokens > self.EMERGENCY_THRESHOLD:
            return True, "emergency"

        if msg_count > self.DEEP_THRESHOLD:
            return True, "deep"

        if msg_count > self.LIGHT_THRESHOLD:
            return True, "light"

        return False, ""

    def parse_messages(self, messages: List[ChatMessage]) -> List[MessageChunk]:
        """
        解析消息，提取关键特征

        Args:
            messages: ChatMessage 对象列表

        Returns:
            MessageChunk 对象列表
        """
        chunks = []

        for msg in messages:
            chunk = MessageChunk(
                seq=msg.seq,
                role=msg.role,
                sender=msg.sender,
                content=msg.content,
                is_system=msg.role == "system",
            )

            content_lower = msg.content.lower()

            if any(kw in content_lower for kw in ["决定", "决策", "结论", "确定", "最终"]):
                chunk.is_decision = True

            if any(kw in content_lower for kw in ["怎么", "如何", "为什么", "什么", "?", "？"]):
                chunk.is_question = True

            if msg.role == "agent" and any(
                kw in content_lower for kw in ["可以", "应该", "推荐", "使用", "建议", "完成"]
            ):
                chunk.is_answer = True

            chunks.append(chunk)

        return chunks

    def compress_light(self, messages: List[ChatMessage]) -> CompressedContext:
        """
        轻量压缩

        保留每 3 条消息摘要一条，保留所有系统消息和关键决策

        Args:
            messages: ChatMessage 对象列表

        Returns:
            CompressedContext 对象
        """
        if not messages:
            return CompressedContext(
                original_count=0,
                compressed_count=0,
                compression_type="light",
                content="",
                tokens_used=0,
            )

        chunks = self.parse_messages(messages)
        preserved = []
        key_points = []

        system_msgs = [c for c in chunks if c.is_system]
        preserved.extend(system_msgs)

        decision_msgs = [c for c in chunks if c.is_decision]
        preserved.extend(decision_msgs)

        remaining = [c for c in chunks if not c.is_system and not c.is_decision]

        for i in range(0, len(remaining), 3):
            group = remaining[i:i+3]
            if group:
                preserved.append(group[0])
                summary = self._summarize_group(group)
                key_points.append(summary)

        preserved.sort(key=lambda c: c.seq)

        content_parts = []
        for chunk in preserved:
            role_label = self._get_role_label(chunk.role, chunk.sender)
            content_parts.append(f"{role_label}: {chunk.content[:300]}")

        content = "\n".join(content_parts)

        compressed_count = len(preserved)
        original_count = len(messages)
        ratio = compressed_count / original_count if original_count > 0 else 1.0

        return CompressedContext(
            original_count=original_count,
            compressed_count=compressed_count,
            compression_type="light",
            content=content,
            key_points=key_points,
            preserved_seqs=[c.seq for c in preserved],
            tokens_used=len(content) // 2,
            compression_ratio=ratio,
        )

    def compress_deep(self, messages: List[ChatMessage]) -> CompressedContext:
        """
        深度压缩

        仅保留关键事实 + 问题/解决方案对 + 最终结论

        Args:
            messages: ChatMessage 对象列表

        Returns:
            CompressedContext 对象
        """
        if not messages:
            return CompressedContext(
                original_count=0,
                compressed_count=0,
                compression_type="deep",
                content="",
                tokens_used=0,
            )

        chunks = self.parse_messages(messages)
        preserved = []
        key_points = []

        preserved.extend([c for c in chunks if c.is_system])

        preserved.extend([c for c in chunks if c.is_decision])

        qa_pairs = self._extract_qa_pairs(chunks)
        preserved.extend(qa_pairs)

        important_agents = [c for c in chunks if c.role == "agent" and len(c.content) > 100][:5]
        preserved.extend(important_agents)

        preserved.sort(key=lambda c: c.seq)

        content_parts = []
        for chunk in preserved:
            role_label = self._get_role_label(chunk.role, chunk.sender)
            content_parts.append(f"{role_label}: {chunk.content[:200]}")

        content = "\n".join(content_parts)

        if qa_pairs:
            key_points.append("问答对已保留")
        if any(c.is_decision for c in preserved):
            key_points.append("关键决策已保留")

        compressed_count = len(preserved)
        original_count = len(messages)
        ratio = compressed_count / original_count if original_count > 0 else 1.0

        return CompressedContext(
            original_count=original_count,
            compressed_count=compressed_count,
            compression_type="deep",
            content=content,
            key_points=key_points,
            preserved_seqs=[c.seq for c in preserved],
            tokens_used=len(content) // 2,
            compression_ratio=ratio,
        )

    def compress_emergency(
        self,
        messages: List[ChatMessage],
        target_tokens: int = 1500
    ) -> CompressedContext:
        """
        紧急压缩

        快速减少 token 数量到目标值

        Args:
            messages: ChatMessage 对象列表
            target_tokens: 目标 token 数量

        Returns:
            CompressedContext 对象
        """
        if not messages:
            return CompressedContext(
                original_count=0,
                compressed_count=0,
                compression_type="emergency",
                content="",
                tokens_used=0,
            )

        chunks = self.parse_messages(messages)
        preserved = []
        key_points = []

        preserved.extend([c for c in chunks if c.is_system or c.is_decision])

        target_msgs = len(messages) - len(preserved)
        step = max(1, target_msgs // target_tokens)

        for i, chunk in enumerate(chunks):
            if chunk.is_system or chunk.is_decision:
                continue
            if i % step == 0:
                preserved.append(chunk)

        preserved.sort(key=lambda c: c.seq)

        content_parts = []
        for chunk in preserved:
            role_label = self._get_role_label(chunk.role, chunk.sender)
            content_parts.append(f"{role_label}: {chunk.content[:150]}")

        content = "\n".join(content_parts)

        compressed_count = len(preserved)
        original_count = len(messages)
        ratio = compressed_count / original_count if original_count > 0 else 1.0

        key_points.append(f"紧急压缩：原始 {original_count} 条，保留 {compressed_count} 条")

        return CompressedContext(
            original_count=original_count,
            compressed_count=compressed_count,
            compression_type="emergency",
            content=content,
            key_points=key_points,
            preserved_seqs=[c.seq for c in preserved],
            tokens_used=len(content) // 2,
            compression_ratio=ratio,
        )

    def _summarize_group(self, group: List[MessageChunk]) -> str:
        """
        总结一组消息

        Args:
            group: MessageChunk 列表

        Returns:
            摘要字符串
        """
        if not group:
            return ""

        user_msgs = [c.content[:100] for c in group if c.role == "user"]
        agent_msgs = [c.content[:100] for c in group if c.role == "agent"]

        if user_msgs:
            return f"用户询问: {user_msgs[0]}"
        if agent_msgs:
            return f"Agent 回复: {agent_msgs[0]}"

        return group[0].content[:100]

    def _extract_qa_pairs(self, chunks: List[MessageChunk]) -> List[MessageChunk]:
        """
        提取问答对

        Args:
            chunks: MessageChunk 列表

        Returns:
            问答对中的消息块列表
        """
        pairs = []
        current_q = None

        for chunk in chunks:
            if chunk.is_question:
                current_q = chunk
            elif current_q and (chunk.is_answer or chunk.role == "agent"):
                pairs.append(current_q)
                pairs.append(chunk)
                current_q = None

        return pairs

    def _get_role_label(self, role: str, sender: str) -> str:
        """
        获取角色标签

        Args:
            role: 角色
            sender: 发送者

        Returns:
            标签字符串
        """
        if role == "system":
            return "[系统]"
        elif role == "user":
            return "[用户]"
        elif role == "agent":
            return f"[{sender}]"
        return f"[{role}]"

    def build_context_prompt(
        self,
        identity: Optional[MemoryIdentity],
        facts: List[MemoryKeyFact],
        compressed: CompressedContext,
        max_history_tokens: int = 2000
    ) -> str:
        """
        构建完整的上下文提示

        整合三层记忆生成发送给 LLM 的上下文

        Args:
            identity: 身份记忆
            facts: 关键事实列表
            compressed: 压缩后的上下文
            max_history_tokens: 历史消息最大 token 数

        Returns:
            完整的上下文提示字符串
        """
        parts = []

        if identity:
            identity_parts = []
            if identity.agent_role:
                identity_parts.append(f"【角色】{identity.agent_role}")
            if identity.system_prompt:
                identity_parts.append(f"【系统指令】{identity.system_prompt}")
            prefs = identity.user_preferences
            if prefs:
                pref_str = "\n".join([f"- {k}: {v}" for k, v in prefs.items()])
                identity_parts.append(f"【用户偏好】\n{pref_str}")

            if identity_parts:
                parts.append("=== 身份记忆 ===\n" + "\n".join(identity_parts))

        if facts:
            fact_parts = ["=== 关键事实 ==="]
            for fact in facts[:10]:
                stars = "★" * fact.importance
                fact_parts.append(f"- [{stars}] {fact.fact_key}: {fact.fact_value}")
            parts.append("\n".join(fact_parts))

        if compressed.content:
            available_tokens = max_history_tokens - sum(len(p) for p in parts)
            history_content = compressed.content[:available_tokens * 2]

            parts.append("=== 对话历史 ===")
            parts.append(history_content)

            if compressed.key_points:
                parts.append("\n【本次对话要点】")
                for point in compressed.key_points[:5]:
                    parts.append(f"- {point}")

        return "\n\n".join(parts)

    def estimate_tokens(self, text: str) -> int:
        """
        估算文本 token 数量

        Args:
            text: 文本内容

        Returns:
            估算的 token 数量
        """
        return len(text) // 2

    def get_compression_stats(
        self,
        messages: List[ChatMessage]
    ) -> Dict[str, Any]:
        """
        获取压缩统计信息

        Args:
            messages: 消息列表

        Returns:
            统计信息字典
        """
        total_chars = sum(len(msg.content) for msg in messages)
        total_tokens = total_chars // 2

        system_count = sum(1 for msg in messages if msg.role == "system")
        user_count = sum(1 for msg in messages if msg.role == "user")
        agent_count = sum(1 for msg in messages if msg.role == "agent")

        return {
            "total_messages": len(messages),
            "total_chars": total_chars,
            "estimated_tokens": total_tokens,
            "by_role": {
                "system": system_count,
                "user": user_count,
                "agent": agent_count,
            },
            "should_compress": self.should_compress(messages, total_tokens)[0],
            "compression_type": self.should_compress(messages, total_tokens)[1],
            "thresholds": {
                "light": self.LIGHT_THRESHOLD,
                "deep": self.DEEP_THRESHOLD,
                "emergency": self.EMERGENCY_THRESHOLD,
            },
        }
