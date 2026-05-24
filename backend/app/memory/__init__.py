"""
分层记忆系统 (Layered Memory System)

提供三层记忆架构：
- 第一层：身份记忆 (Identity Memory) ~100 tokens
- 第二层：关键事实 (Key Facts) ~500 tokens
- 第三层：历史摘要 (History Summary) 按需加载

支持：
- 上下文自动压缩
- 跨会话知识复用
- Token 优化管理
"""

from app.memory.identity_memory import IdentityMemory
from app.memory.key_facts import KeyFactsManager
from app.memory.history_manager import HistoryManager
from app.memory.cross_session import CrossSessionMemory, RetrievedKnowledge
from app.memory.compressor import ContextCompressor, CompressedContext, MessageChunk
from app.memory.memory_service import MemoryService, LayeredContext, CompressionResult

__all__ = [
    "IdentityMemory",
    "KeyFactsManager",
    "HistoryManager",
    "CrossSessionMemory",
    "RetrievedKnowledge",
    "ContextCompressor",
    "CompressedContext",
    "MessageChunk",
    "MemoryService",
    "LayeredContext",
    "CompressionResult",
]
