"""
嵌入向量服务：通过 OpenAI 兼容 API 或 Ollama 生成文本嵌入向量

支持:
- OpenAI 兼容 API (POST /v1/embeddings)
- Ollama (POST /api/embeddings)
"""
import json
import logging
import hashlib
from typing import List, Optional, Dict
import httpx

logger = logging.getLogger("agenthub.embedding")

# Simple in-memory cache: content_hash -> embedding vector
_embedding_cache: Dict[str, List[float]] = {}


def _content_hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


async def get_embedding(
    text: str,
    base_url: str,
    api_key: str = "",
    model: str = "",
    service_type: str = "openai_compatible",
    timeout: int = 30,
) -> List[float]:
    """
    生成单条文本的嵌入向量。

    Args:
        text: 待嵌入的文本
        base_url: 模型服务基地址
        api_key: API 密钥
        model: 嵌入模型名称
        service_type: "openai_compatible" 或 "ollama"
        timeout: 请求超时秒数

    Returns:
        嵌入向量 (List[float])
    """
    cache_key = _content_hash(text)
    if cache_key in _embedding_cache:
        return _embedding_cache[cache_key]

    if service_type == "ollama":
        embedding = await _ollama_embed(text, base_url, model, timeout)
    else:
        embedding = await _openai_embed(text, base_url, api_key, model, timeout)

    if embedding:
        _embedding_cache[cache_key] = embedding

    return embedding


async def get_embeddings_batch(
    texts: List[str],
    base_url: str,
    api_key: str = "",
    model: str = "",
    service_type: str = "openai_compatible",
    timeout: int = 60,
) -> List[List[float]]:
    """
    批量生成嵌入向量。OpenAI 兼容 API 支持批量，Ollama 逐条调用。
    """
    if not texts:
        return []

    if service_type == "ollama":
        results = []
        for text in texts:
            emb = await get_embedding(text, base_url, api_key, model, service_type, timeout)
            results.append(emb)
        return results

    # OpenAI-compatible batch
    cached = {}
    uncached_texts = []
    uncached_indices = []
    for i, text in enumerate(texts):
        cache_key = _content_hash(text)
        if cache_key in _embedding_cache:
            cached[i] = _embedding_cache[cache_key]
        else:
            uncached_texts.append(text)
            uncached_indices.append(i)

    if uncached_texts:
        batch_embeddings = await _openai_embed_batch(uncached_texts, base_url, api_key, model, timeout)
        for idx, emb in zip(uncached_indices, batch_embeddings):
            if emb:
                _embedding_cache[_content_hash(texts[idx])] = emb

    results = []
    for i in range(len(texts)):
        if i in cached:
            results.append(cached[i])
        else:
            cache_key = _content_hash(texts[i])
            results.append(_embedding_cache.get(cache_key, []))
    return results


async def _openai_embed(
    text: str, base_url: str, api_key: str, model: str, timeout: int
) -> List[float]:
    """调用 OpenAI 兼容嵌入 API"""
    url = f"{base_url.rstrip('/')}/v1/embeddings"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {"input": text, "model": model or "text-embedding-ada-002"}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["data"][0]["embedding"]
    except Exception as e:
        logger.warning("OpenAI embedding failed: %s", e)
        return []


async def _openai_embed_batch(
    texts: List[str], base_url: str, api_key: str, model: str, timeout: int
) -> List[List[float]]:
    """批量调用 OpenAI 兼容嵌入 API"""
    url = f"{base_url.rstrip('/')}/v1/embeddings"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {"input": texts, "model": model or "text-embedding-ada-002"}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]
    except Exception as e:
        logger.warning("OpenAI batch embedding failed: %s", e)
        return [[] for _ in texts]


async def _ollama_embed(
    text: str, base_url: str, model: str, timeout: int
) -> List[float]:
    """调用 Ollama 嵌入 API"""
    url = f"{base_url.rstrip('/')}/api/embeddings"
    payload = {"prompt": text, "model": model or "nomic-embed-text"}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("embedding", [])
    except Exception as e:
        logger.warning("Ollama embedding failed: %s", e)
        return []


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """计算两个向量的余弦相似度"""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def clear_cache():
    """清空嵌入缓存"""
    _embedding_cache.clear()
