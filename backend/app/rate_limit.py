"""
速率限制中间件

使用滑动窗口算法，基于客户端 IP（或 API Key）进行请求限流。

环境变量:
    RATE_LIMIT_ENABLED    — 是否启用 (默认 "1")
    RATE_LIMIT_REQUESTS   — 每个窗口允许的最大请求数 (默认 60)
    RATE_LIMIT_WINDOW_SECS — 时间窗口秒数 (默认 60)
    RATE_LIMIT_CHAT_REQUESTS — 聊天端点独立限制 (默认 10，60秒窗口内最多10次)
    RATE_LIMIT_STREAM_REQUESTS — SSE 流式端点独立限制 (默认 5，60秒窗口内最多5次流式连接)
"""
import time
import logging
from collections import defaultdict, deque
from typing import Dict

from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request, HTTPException

logger = logging.getLogger("agenthub.rate_limit")

from app.config import settings

ENABLED = settings.rate_limit_enabled
GLOBAL_LIMIT = settings.rate_limit_requests
WINDOW_SECS = settings.rate_limit_window_secs
CHAT_LIMIT = settings.rate_limit_chat_requests
STREAM_LIMIT = settings.rate_limit_stream_requests

# 最大跟踪客户端数，超出时强制清理（防止 OOM）
_MAX_TRACKED_CLIENTS = 10000

# 每个客户端的请求时间戳队列: {client_id: deque([timestamp, ...])}
_buckets: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max(GLOBAL_LIMIT, CHAT_LIMIT, STREAM_LIMIT) * 2))


def _cleanup_expired(now: float, bucket: deque) -> None:
    """清除窗口外的过期记录"""
    cutoff = now - WINDOW_SECS
    while bucket and bucket[0] < cutoff:
        bucket.popleft()


def _get_client_id(request: Request) -> str:
    """获取客户端标识：优先使用 API Key，否则使用 IP"""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return "key:" + auth[7:][:16]  # 截取前16字符避免长密钥
    # X-Forwarded-For 用于反向代理
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return "ip:" + forwarded.split(",")[0].strip()
    if request.client:
        return "ip:" + (request.client.host or "unknown")
    return "ip:unknown"


def _get_limit_for_path(path: str) -> int:
    """根据路径返回对应的限制"""
    if "/messages/stream" in path:
        return STREAM_LIMIT
    if "/messages" in path or "/chat" in path:
        return CHAT_LIMIT
    return GLOBAL_LIMIT


class RateLimitMiddleware(BaseHTTPMiddleware):
    """滑动窗口速率限制中间件"""

    _request_count = 0

    async def dispatch(self, request: Request, call_next):
        if not ENABLED:
            return await call_next(request)

        # 非 API 路由不限制
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        client_id = _get_client_id(request)
        limit = _get_limit_for_path(request.url.path)
        now = time.monotonic()
        bucket = _buckets[client_id]

        # 清理过期记录
        _cleanup_expired(now, bucket)

        # 检查是否超限
        if len(bucket) >= limit:
            retry_after = int(bucket[0] + WINDOW_SECS - now) + 1
            logger.warning(
                "Rate limit hit: client=%s path=%s count=%d limit=%d",
                client_id, request.url.path, len(bucket), limit,
            )
            raise HTTPException(
                status_code=429,
                detail="请求过于频繁，请 %d 秒后重试" % retry_after,
                headers={"Retry-After": str(retry_after)},
            )

        # 记录本次请求
        bucket.append(now)

        # 每 1000 次请求清理过期 bucket，或在超限时强制淘汰最旧客户端
        RateLimitMiddleware._request_count += 1
        if RateLimitMiddleware._request_count >= 1000:
            RateLimitMiddleware._request_count = 0
            empty_keys = [k for k, v in _buckets.items() if not v]
            for k in empty_keys:
                del _buckets[k]
            # 强制淘汰：如果跟踪客户端过多，移除最老的
            if len(_buckets) > _MAX_TRACKED_CLIENTS:
                excess = len(_buckets) - _MAX_TRACKED_CLIENTS
                keys_to_remove = list(_buckets.keys())[:excess]
                for k in keys_to_remove:
                    del _buckets[k]

        return await call_next(request)


def get_bucket_stats() -> dict:
    """获取当前速率限制统计（用于监控）"""
    now = time.monotonic()
    total_clients = 0
    blocked_clients = 0
    for bucket in _buckets.values():
        _cleanup_expired(now, bucket)
        if bucket:
            total_clients += 1
    return {
        "enabled": ENABLED,
        "global_limit": GLOBAL_LIMIT,
        "chat_limit": CHAT_LIMIT,
        "stream_limit": STREAM_LIMIT,
        "window_secs": WINDOW_SECS,
        "active_clients": total_clients,
    }
