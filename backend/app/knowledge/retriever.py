"""
知识检索器：BM25 + 向量相似度混合检索

支持两种检索模式：
1. BM25 关键词匹配（默认，无需外部依赖）
2. 嵌入向量余弦相似度（需要配置 embedding 服务）
3. 混合模式（BM25 + 向量，加权融合）

过期过滤与可信度加权：
- 知识条目可设置 valid_until 过期时间，过期条目自动排除
- trust_score (1-10) 作为评分加权因子，低可信度条目降权
"""
import os
import re
import math
import json
import logging
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
from pathlib import Path

logger = logging.getLogger("agenthub.retriever")


def _normalize_path(p: str) -> str:
    """统一路径格式：规范化分隔符 + 去除末尾斜杠"""
    return os.path.normcase(os.path.normpath(p))


@dataclass
class RetrievedChunk:
    """检索结果数据类"""
    id: str
    title: str
    content: str
    category: str
    relevance_score: float
    file_references: List[str]
    relevance_tags: List[str]
    embedding_score: float = 0.0


class BM25:
    """
    BM25 算法的简化实现

    BM25 是一种经典的信息检索算法，用于计算文档与查询之间的相关性评分。
    """
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_lengths: List[int] = []
        self.avg_doc_length: float = 0.0
        self.doc_term_freqs: List[Dict[str, int]] = []
        self.doc_count: int = 0
        self.idf: Dict[str, float] = {}
        self.corpus_size: int = 0

    def fit(self, corpus: List[str]):
        """
        构建 BM25 索引

        Args:
            corpus: 文档内容列表
        """
        self.corpus_size = len(corpus)
        self.doc_lengths = []
        self.doc_term_freqs = []
        term_doc_freq: Dict[str, int] = defaultdict(int)

        for doc in corpus:
            tokens = self._tokenize(doc)
            self.doc_lengths.append(len(tokens))

            term_freq: Dict[str, int] = defaultdict(int)
            for token in tokens:
                term_freq[token] += 1

            self.doc_term_freqs.append(dict(term_freq))

            for token in set(tokens):
                term_doc_freq[token] += 1

        self.avg_doc_length = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0

        for term, df in term_doc_freq.items():
            self.idf[term] = math.log((self.corpus_size - df + 0.5) / (df + 0.5) + 1)

    def _tokenize(self, text: str) -> List[str]:
        """分词：中英文混合分词（中文逐字切分，英文按词切分）"""
        text = text.lower()
        # 中文字符逐字切分，英文/数字按词切分
        tokens = re.findall(r'[一-鿿]|[a-z0-9_]+', text)
        return tokens

    def score(self, query: str, doc_index: int) -> float:
        """
        计算单个文档的 BM25 评分

        Args:
            query: 查询文本
            doc_index: 文档索引

        Returns:
            float: 相关性评分
        """
        if doc_index >= len(self.doc_term_freqs) or doc_index >= len(self.doc_lengths):
            return 0.0

        query_tokens = self._tokenize(query)
        doc_term_freq = self.doc_term_freqs[doc_index]
        doc_length = self.doc_lengths[doc_index]

        score = 0.0
        for term in query_tokens:
            if term not in self.idf:
                continue

            tf = doc_term_freq.get(term, 0)
            if tf == 0:
                continue

            idf = self.idf[term]
            numerator = tf * (self.k1 + 1)
            denominator = tf + self.k1 * (1 - self.b + self.b * doc_length / self.avg_doc_length)
            score += idf * (numerator / denominator)

        return score


class KnowledgeRetriever:
    """
    知识检索器

    基于 BM25 算法实现轻量级向量检索，支持按类别和标签过滤。
    """

    STOP_WORDS = {
        '的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也',
        '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这', '那',
        '他', '她', '它', '们', '这个', '那个', '吗', '呢', '吧', '啊', '哦', '嗯', '呀',
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should',
        'may', 'might', 'must', 'shall', 'can', 'need', 'dare', 'ought', 'used',
        'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into',
        'through', 'during', 'before', 'after', 'above', 'below', 'between', 'under',
        'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why',
        'how', 'all', 'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no',
        'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 'just',
        'and', 'but', 'if', 'or', 'because', 'while', 'although', 'though', 'unless',
        'until', 'that', 'which', 'who', 'whom', 'this', 'these', 'those', 'what',
        'it', 'its', 'and', 'or', 'if', 'else', 'when', 'then', 'there', 'here',
    }

    def __init__(self):
        self.indices: Dict[str, BM25] = {}
        self.corpus: Dict[str, List[dict]] = {}

    def build_index(self, project_path: str, knowledge_items: List[dict]) -> None:
        """
        构建项目的关键词索引

        Args:
            project_path: 项目路径
            knowledge_items: 知识项列表，每项包含 id, title, content, category, tags 等
        """
        if not knowledge_items:
            return

        corpus_texts = []
        for item in knowledge_items:
            combined_text = f"{item.get('title', '')} {item.get('content', '')} {' '.join(item.get('relevance_tags', []))}"
            corpus_texts.append(combined_text)

        bm25 = BM25()
        bm25.fit(corpus_texts)

        key = _normalize_path(project_path)
        self.indices[key] = bm25
        self.corpus[key] = knowledge_items

    def load_from_db(self) -> None:
        """从数据库加载所有知识项并构建索引（启动时调用）"""
        import sqlite3
        try:
            from app.database import _DB_PATH
            conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
            conn.row_factory = sqlite3.Row

            # 获取所有有知识项的项目路径
            rows = conn.execute(
                "SELECT DISTINCT project_path FROM project_knowledge"
            ).fetchall()

            for row in rows:
                project_path = row[0]
                items = conn.execute(
                    "SELECT id, title, content, category, relevance_tags, file_references, valid_until, trust_score "
                    "FROM project_knowledge WHERE project_path = ?",
                    (project_path,)
                ).fetchall()

                knowledge_items = []
                for item in items:
                    import json as _json
                    tags = _json.loads(item['relevance_tags']) if item['relevance_tags'] else []
                    refs = _json.loads(item['file_references']) if item['file_references'] else []
                    knowledge_items.append({
                        'id': item['id'],
                        'title': item['title'],
                        'content': item['content'],
                        'category': item['category'],
                        'relevance_tags': tags,
                        'file_references': refs,
                        'valid_until': item['valid_until'],
                        'trust_score': item['trust_score'] or 5,
                    })

                if knowledge_items:
                    self.build_index(project_path, knowledge_items)
                    logger.info("Loaded %d knowledge items for %s (normalized: %s)", len(knowledge_items), project_path, _normalize_path(project_path))

            conn.close()
        except Exception as e:
            logger.warning("Failed to load knowledge from DB: %s", e)

    def _is_expired(self, item: dict) -> bool:
        """检查知识条目是否已过期"""
        valid_until = item.get('valid_until')
        if valid_until is None:
            return False
        if isinstance(valid_until, str):
            try:
                valid_until = datetime.fromisoformat(valid_until)
            except (ValueError, TypeError):
                return False
        if valid_until.tzinfo is None:
            valid_until = valid_until.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) > valid_until

    def _trust_weight(self, item: dict) -> float:
        """根据 trust_score 计算权重因子 (0.5 ~ 1.5)"""
        trust = item.get('trust_score', 5)
        # trust 1 -> 0.5, trust 5 -> 1.0, trust 10 -> 1.5
        return 0.5 + (trust - 1) * 0.1

    def retrieve(
        self,
        project_path: str,
        query: str,
        category: Optional[str] = None,
        top_k: int = 5,
        include_expired: bool = False,
    ) -> List[RetrievedChunk]:
        """
        根据查询检索最相关的知识块

        Args:
            project_path: 项目路径
            query: 自然语言查询
            category: 可选的类别过滤
            top_k: 返回结果数量
            include_expired: 是否包含已过期条目（默认 False）

        Returns:
            List[RetrievedChunk]: 检索结果列表
        """
        key = _normalize_path(project_path)
        if key not in self.indices:
            return []

        bm25 = self.indices[key]
        knowledge_items = self.corpus.get(key, [])

        filtered_items = knowledge_items
        if category:
            filtered_items = [item for item in knowledge_items if item.get('category') == category]

        if not filtered_items:
            return []

        query_tokens = self._filter_stop_words(self._tokenize(query))

        scores: List[Tuple[int, float]] = []
        for idx, item in enumerate(knowledge_items):
            if category and item.get('category') != category:
                continue

            # 过滤已过期条目
            if not include_expired and self._is_expired(item):
                continue

            combined_text = f"{item.get('title', '')} {item.get('content', '')} {' '.join(item.get('relevance_tags', []))}"
            item_tokens = set(self._filter_stop_words(self._tokenize(combined_text)))

            overlap = len(query_tokens & item_tokens)
            if overlap > 0:
                base_score = bm25.score(query, idx)
                tag_bonus = overlap * 0.5
                trust_factor = self._trust_weight(item)
                final_score = (base_score + tag_bonus) * trust_factor
                scores.append((idx, final_score))

        scores.sort(key=lambda x: x[1], reverse=True)

        results: List[RetrievedChunk] = []
        for idx, score in scores[:top_k]:
            item = knowledge_items[idx]
            results.append(RetrievedChunk(
                id=item.get('id', ''),
                title=item.get('title', ''),
                content=item.get('content', ''),
                category=item.get('category', ''),
                relevance_score=round(score, 4),
                file_references=item.get('file_references', []),
                relevance_tags=item.get('relevance_tags', [])
            ))

        return results

    def retrieve_by_tags(
        self,
        project_path: str,
        tags: List[str],
        top_k: int = 5
    ) -> List[RetrievedChunk]:
        """
        根据标签检索知识

        Args:
            project_path: 项目路径
            tags: 标签列表
            top_k: 返回结果数量

        Returns:
            List[RetrievedChunk]: 检索结果列表
        """
        key = _normalize_path(project_path)
        if key not in self.corpus:
            return []

        knowledge_items = self.corpus[key]
        scores: List[Tuple[int, int]] = []

        for idx, item in enumerate(knowledge_items):
            item_tags = set(item.get('relevance_tags', []))
            tag_overlap = len(set(tags) & item_tags)
            if tag_overlap > 0:
                scores.append((idx, tag_overlap))

        scores.sort(key=lambda x: x[1], reverse=True)

        results: List[RetrievedChunk] = []
        for idx, _ in scores[:top_k]:
            item = knowledge_items[idx]
            results.append(RetrievedChunk(
                id=item.get('id', ''),
                title=item.get('title', ''),
                content=item.get('content', ''),
                category=item.get('category', ''),
                relevance_score=1.0,
                file_references=item.get('file_references', []),
                relevance_tags=item.get('relevance_tags', [])
            ))

        return results

    def _tokenize(self, text: str) -> List[str]:
        """分词处理"""
        text = text.lower()
        tokens = re.findall(r'[一-鿿]|[a-z0-9_]+', text)
        return tokens

    def _filter_stop_words(self, tokens: List[str]) -> set:
        """过滤停用词（中文单字不过滤，仅过滤英文停用词和单字母）"""
        return set(
            token for token in tokens
            if token not in self.STOP_WORDS
            and (len(token) > 1 or '一' <= token <= '鿿')
        )

    async def retrieve_hybrid(
        self,
        project_path: str,
        query: str,
        query_embedding: List[float],
        category: Optional[str] = None,
        top_k: int = 5,
        bm25_weight: float = 0.4,
        embedding_weight: float = 0.6,
        include_expired: bool = False,
    ) -> List[RetrievedChunk]:
        """
        混合检索：BM25 + 嵌入向量余弦相似度加权融合。

        Args:
            project_path: 项目路径
            query: 自然语言查询
            query_embedding: 查询文本的嵌入向量
            category: 可选的类别过滤
            top_k: 返回结果数量
            bm25_weight: BM25 分数权重
            embedding_weight: 向量相似度权重
            include_expired: 是否包含已过期条目

        Returns:
            List[RetrievedChunk]: 检索结果列表
        """
        from app.knowledge.embedding_service import cosine_similarity

        key = _normalize_path(project_path)
        if key not in self.corpus:
            return []

        knowledge_items = self.corpus[key]
        bm25 = self.indices.get(key)

        scores: List[Tuple[int, float, float, float]] = []  # idx, final, bm25, emb

        for idx, item in enumerate(knowledge_items):
            if category and item.get('category') != category:
                continue

            # 过滤已过期条目
            if not include_expired and self._is_expired(item):
                continue

            # BM25 score
            bm25_score = bm25.score(query, idx) if bm25 else 0.0

            # Embedding score
            item_embedding = item.get('embedding', [])
            emb_score = 0.0
            if item_embedding and query_embedding:
                try:
                    emb = json.loads(item_embedding) if isinstance(item_embedding, str) else item_embedding
                    emb_score = cosine_similarity(query_embedding, emb)
                except (json.JSONDecodeError, TypeError):
                    emb_score = 0.0

            trust_factor = self._trust_weight(item)
            final_score = (bm25_weight * bm25_score + embedding_weight * emb_score) * trust_factor
            if final_score > 0:
                scores.append((idx, final_score, bm25_score, emb_score))

        scores.sort(key=lambda x: x[1], reverse=True)

        results: List[RetrievedChunk] = []
        for idx, final_score, bm25_s, emb_s in scores[:top_k]:
            item = knowledge_items[idx]
            results.append(RetrievedChunk(
                id=item.get('id', ''),
                title=item.get('title', ''),
                content=item.get('content', ''),
                category=item.get('category', ''),
                relevance_score=round(final_score, 4),
                file_references=item.get('file_references', []),
                relevance_tags=item.get('relevance_tags', []),
                embedding_score=round(emb_s, 4),
            ))

        return results

    def retrieve_any(
        self,
        query: str,
        top_k: int = 5,
        include_expired: bool = False,
    ) -> List[RetrievedChunk]:
        """
        跨项目检索：在所有已索引项目中搜索最相关的知识块。
        适用于 Agent 执行时没有明确 project_path 的场景。

        Args:
            query: 自然语言查询
            top_k: 返回结果数量
            include_expired: 是否包含已过期条目

        Returns:
            List[RetrievedChunk]: 检索结果列表
        """
        all_results: List[Tuple[float, RetrievedChunk]] = []

        if not self.indices:
            logger.debug("retrieve_any: no indices loaded, returning empty")
            return []

        for project_path in self.indices:
            chunks = self.retrieve(project_path, query, top_k=top_k, include_expired=include_expired)
            for chunk in chunks:
                all_results.append((chunk.relevance_score, chunk))

        all_results.sort(key=lambda x: x[0], reverse=True)
        return [chunk for _, chunk in all_results[:top_k]]

    def get_health_stats(self, project_path: str) -> dict:
        """
        获取项目知识库健康状态统计

        Returns:
            dict: 包含 total, expired, stale, low_trust 等统计信息
        """
        knowledge_items = self.corpus.get(_normalize_path(project_path), [])
        if not knowledge_items:
            return {"total": 0, "expired": 0, "stale": 0, "low_trust": 0, "healthy": 0}

        now = datetime.now(timezone.utc)
        expired = 0
        stale = 0
        low_trust = 0

        for item in knowledge_items:
            if self._is_expired(item):
                expired += 1
                continue

            trust = item.get('trust_score', 5)
            if trust < 4:
                low_trust += 1

            valid_until = item.get('valid_until')
            if valid_until:
                if isinstance(valid_until, str):
                    try:
                        valid_until = datetime.fromisoformat(valid_until)
                    except (ValueError, TypeError):
                        valid_until = None
                if valid_until:
                    if valid_until.tzinfo is None:
                        valid_until = valid_until.replace(tzinfo=timezone.utc)
                    days_left = (valid_until - now).days
                    if 0 < days_left <= 7:
                        stale += 1

        return {
            "total": len(knowledge_items),
            "expired": expired,
            "stale": stale,
            "low_trust": low_trust,
            "healthy": len(knowledge_items) - expired - low_trust,
        }


retriever_instance = KnowledgeRetriever()


def get_retriever() -> KnowledgeRetriever:
    """获取全局检索器实例"""
    return retriever_instance
