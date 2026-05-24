"""
跨会话记忆 (Cross-Session Memory)

使用 TF-IDF + 余弦相似度实现轻量级向量检索
存储项目知识：架构决策、编码规范、常见问题解决方案
新会话启动时根据项目路径检索相关知识
"""
import logging
import hashlib
import math
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from collections import Counter

from sqlalchemy import select, delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import MemoryCrossSession

logger = logging.getLogger("agenthub.memory.crosssession")


@dataclass
class RetrievedKnowledge:
    """检索到的知识"""
    id: str
    knowledge_type: str
    content: str
    relevance_score: float
    use_count: int
    created_at: datetime


class CrossSessionMemory:
    """
    跨会话记忆管理器

    使用 TF-IDF + 余弦相似度实现知识检索
    支持按项目路径组织知识，支持相关性反馈
    """

    def __init__(self, db: AsyncSession):
        """
        初始化跨会话记忆管理器

        Args:
            db: 数据库会话
        """
        self.db = db

    def _tokenize(self, text: str) -> List[str]:
        """
        简单的中文/英文分词

        Args:
            text: 输入文本

        Returns:
            分词列表
        """
        text = text.lower()
        text = re.sub(r'[^\w\s\u4e00-\u9fff]', ' ', text)
        tokens = text.split()
        tokens = [t for t in tokens if len(t) > 1]
        return tokens

    def _compute_tf(self, tokens: List[str]) -> Dict[str, float]:
        """
        计算词频 (Term Frequency)

        Args:
            tokens: 分词列表

        Returns:
            词频字典
        """
        total = len(tokens)
        if total == 0:
            return {}
        counter = Counter(tokens)
        return {word: count / total for word, count in counter.items()}

    def _compute_idf(self, documents: List[List[str]]) -> Dict[str, float]:
        """
        计算逆文档频率 (Inverse Document Frequency)

        Args:
            documents: 文档列表

        Returns:
            IDF 字典
        """
        n_docs = len(documents)
        if n_docs == 0:
            return {}

        df = Counter()
        for doc in documents:
            unique_words = set(doc)
            for word in unique_words:
                df[word] += 1

        return {
            word: math.log(n_docs / (df[word] + 1)) + 1
            for word in df
        }

    def _compute_tfidf(self, tokens: List[str], idf: Dict[str, float]) -> Dict[str, float]:
        """
        计算 TF-IDF

        Args:
            tokens: 分词列表
            idf: IDF 字典

        Returns:
            TF-IDF 字典
        """
        tf = self._compute_tf(tokens)
        return {word: tf_val * idf.get(word, 1) for word, tf_val in tf.items()}

    def _cosine_similarity(
        self,
        vec1: Dict[str, float],
        vec2: Dict[str, float]
    ) -> float:
        """
        计算余弦相似度

        Args:
            vec1: 向量1
            vec2: 向量2

        Returns:
            相似度分数 [0, 1]
        """
        if not vec1 or not vec2:
            return 0.0

        common_words = set(vec1.keys()) & set(vec2.keys())
        if not common_words:
            return 0.0

        dot_product = sum(vec1[word] * vec2[word] for word in common_words)

        norm1 = math.sqrt(sum(v ** 2 for v in vec1.values()))
        norm2 = math.sqrt(sum(v ** 2 for v in vec2.values()))

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)

    def _compute_feature_hash(self, content: str) -> str:
        """
        计算内容特征哈希（用于快速比对）

        Args:
            content: 内容文本

        Returns:
            哈希字符串
        """
        tokens = self._tokenize(content)
        key_terms = sorted(tokens[:10])
        return hashlib.md5(" ".join(key_terms).encode()).hexdigest()[:16]

    async def store_knowledge(
        self,
        project_path: str,
        knowledge_type: str,
        content: str,
        relevance_score: int = 0
    ) -> MemoryCrossSession:
        """
        存储跨会话知识

        Args:
            project_path: 项目路径
            knowledge_type: 知识类型（architecture/convention/pattern）
            content: 知识内容
            relevance_score: 初始相关性评分

        Returns:
            创建的 MemoryCrossSession 对象
        """
        knowledge = MemoryCrossSession(
            project_path=project_path,
            knowledge_type=knowledge_type,
            content=content,
            feature_hash=self._compute_feature_hash(content),
            relevance_score=relevance_score,
        )
        self.db.add(knowledge)
        await self.db.commit()
        await self.db.refresh(knowledge)
        logger.info(f"Stored cross-session knowledge: {project_path}/{knowledge_type}")
        return knowledge

    async def get_by_project(
        self,
        project_path: str,
        knowledge_type: Optional[str] = None
    ) -> List[MemoryCrossSession]:
        """
        获取项目的所有知识

        Args:
            project_path: 项目路径
            knowledge_type: 知识类型（可选）

        Returns:
            MemoryCrossSession 对象列表
        """
        query = select(MemoryCrossSession).where(
            MemoryCrossSession.project_path == project_path
        )
        if knowledge_type:
            query = query.where(MemoryCrossSession.knowledge_type == knowledge_type)

        query = query.order_by(MemoryCrossSession.relevance_score.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def retrieve_relevant(
        self,
        project_path: str,
        query: str,
        top_k: int = 5,
        knowledge_type: Optional[str] = None,
        min_score: float = 0.0
    ) -> List[RetrievedKnowledge]:
        """
        检索相关知识

        Args:
            project_path: 项目路径
            query: 查询文本
            top_k: 返回数量限制
            knowledge_type: 知识类型筛选
            min_score: 最小相似度阈值

        Returns:
            RetrievedKnowledge 对象列表
        """
        all_knowledge = await self.get_by_project(project_path, knowledge_type)

        if not all_knowledge:
            return []

        # 查询为空时返回全部（按创建时间倒序）
        if not query or not query.strip():
            results = []
            for k in all_knowledge[:top_k]:
                results.append(RetrievedKnowledge(
                    id=k.id,
                    knowledge_type=k.knowledge_type,
                    content=k.content,
                    relevance_score=1.0,
                    use_count=k.use_count,
                    created_at=k.created_at,
                ))
            return results

        if not all_knowledge:
            return []

        query_tokens = self._tokenize(query)
        query_tfidf = self._compute_tfidf(query_tokens, {})

        doc_tokens = [self._tokenize(k.content) for k in all_knowledge]
        all_tokens = query_tokens + doc_tokens
        idf = self._compute_idf(all_tokens) if len(all_tokens) > 1 else {}

        query_vec = self._compute_tfidf(query_tokens, idf)

        scored = []
        for k in all_knowledge:
            k_tokens = self._tokenize(k.content)
            k_vec = self._compute_tfidf(k_tokens, idf)
            score = self._cosine_similarity(query_vec, k_vec)

            combined_score = score * 0.7 + (k.relevance_score / 100) * 0.3

            if combined_score >= min_score:
                scored.append((combined_score, k))

        scored.sort(key=lambda x: x[0], reverse=True)

        results = []
        for score, k in scored[:top_k]:
            results.append(RetrievedKnowledge(
                id=k.id,
                knowledge_type=k.knowledge_type,
                content=k.content,
                relevance_score=round(score, 3),
                use_count=k.use_count,
                created_at=k.created_at,
            ))

        return results

    async def update_relevance(
        self,
        knowledge_id: str,
        helpful: bool
    ) -> Optional[MemoryCrossSession]:
        """
        根据用户反馈更新相关性评分

        Args:
            knowledge_id: 知识 ID
            helpful: 是否有帮助

        Returns:
            更新后的 MemoryCrossSession 对象或 None
        """
        result = await self.db.execute(
            select(MemoryCrossSession).where(MemoryCrossSession.id == knowledge_id)
        )
        knowledge = result.scalar_one_or_none()

        if knowledge is None:
            return None

        delta = 10 if helpful else -5
        knowledge.relevance_score = max(0, min(100, knowledge.relevance_score + delta))

        if helpful:
            knowledge.use_count += 1

        knowledge.last_used = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(knowledge)

        return knowledge

    async def increment_use(self, knowledge_id: str) -> Optional[MemoryCrossSession]:
        """
        增加知识使用计数

        Args:
            knowledge_id: 知识 ID

        Returns:
            更新后的 MemoryCrossSession 对象或 None
        """
        result = await self.db.execute(
            select(MemoryCrossSession).where(MemoryCrossSession.id == knowledge_id)
        )
        knowledge = result.scalar_one_or_none()

        if knowledge is None:
            return None

        knowledge.use_count += 1
        knowledge.last_used = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(knowledge)

        return knowledge

    async def delete(self, knowledge_id: str) -> bool:
        """
        删除知识

        Args:
            knowledge_id: 知识 ID

        Returns:
            是否删除成功
        """
        result = await self.db.execute(
            delete(MemoryCrossSession).where(MemoryCrossSession.id == knowledge_id)
        )
        await self.db.commit()
        return result.rowcount > 0

    async def delete_by_project(self, project_path: str) -> int:
        """
        删除项目的所有知识

        Args:
            project_path: 项目路径

        Returns:
            删除的知识数量
        """
        result = await self.db.execute(
            delete(MemoryCrossSession).where(
                MemoryCrossSession.project_path == project_path
            )
        )
        await self.db.commit()
        return result.rowcount

    async def get_statistics(self, project_path: str) -> Dict[str, Any]:
        """
        获取项目知识统计

        Args:
            project_path: 项目路径

        Returns:
            统计信息字典
        """
        all_knowledge = await self.get_by_project(project_path)

        type_counts = Counter(k.knowledge_type for k in all_knowledge)
        total_uses = sum(k.use_count for k in all_knowledge)
        avg_score = (
            sum(k.relevance_score for k in all_knowledge) / len(all_knowledge)
            if all_knowledge else 0
        )

        return {
            "total_knowledge": len(all_knowledge),
            "by_type": dict(type_counts),
            "total_uses": total_uses,
            "average_relevance_score": round(avg_score, 2),
            "most_used": max(
                (k.content[:50] for k in all_knowledge),
                key=lambda x: next((k.use_count for k in all_knowledge if k.content[:50] == x), 0),
                default=""
            ),
        }

    async def auto_extract_architecture(
        self,
        project_path: str,
        messages: List[str]
    ) -> List[MemoryCrossSession]:
        """
        从对话中自动提取架构知识

        Args:
            project_path: 项目路径
            messages: 消息内容列表

        Returns:
            提取的知识列表
        """
        extracted = []

        arch_keywords = ["架构", "架构设计", "模块", "组件", "层次", "分层"]
        conv_keywords = ["规范", "风格", "约定", "规则", "注意"]
        pattern_keywords = ["模式", "方案", "设计模式", "最佳实践"]

        for i, msg in enumerate(messages):
            msg_lower = msg.lower()

            if any(kw in msg for kw in arch_keywords):
                knowledge = await self.store_knowledge(
                    project_path=project_path,
                    knowledge_type="architecture",
                    content=msg[:500],
                    relevance_score=5,
                )
                extracted.append(knowledge)

            elif any(kw in msg for kw in conv_keywords):
                knowledge = await self.store_knowledge(
                    project_path=project_path,
                    knowledge_type="convention",
                    content=msg[:500],
                    relevance_score=5,
                )
                extracted.append(knowledge)

            elif any(kw in msg for kw in pattern_keywords):
                knowledge = await self.store_knowledge(
                    project_path=project_path,
                    knowledge_type="pattern",
                    content=msg[:500],
                    relevance_score=5,
                )
                extracted.append(knowledge)

        return extracted

    def format_for_context(
        self,
        retrieved: List[RetrievedKnowledge]
    ) -> str:
        """
        格式化检索结果用于构建上下文

        Args:
            retrieved: RetrievedKnowledge 列表

        Returns:
            格式化的上下文字符串
        """
        if not retrieved:
            return ""

        parts = ["【跨会话知识】"]
        for i, k in enumerate(retrieved, 1):
            parts.append(f"\n{i}. [{k.knowledge_type}] (相关度: {k.relevance_score:.2f})")
            parts.append(f"   {k.content[:200]}")

        return "\n".join(parts)
