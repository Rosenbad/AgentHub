"""
API Key 认证中间件

支持三种密钥配置方式（优先级从高到低）：
  1. API_KEY_HASH   — SHA-256 哈希值（推荐，不明文存储）
  2. API_KEY_FILE   — 从文件读取密钥
  3. API_KEY        — 环境变量明文（开发环境可用，生产环境会输出警告）

- 未设置任何密钥时：所有请求放行（开发模式）
- 设置后：所有 /api/ 路由必须携带有效密钥
- /docs、/openapi.json、/health 等非 API 路由始终放行
"""
from __future__ import annotations

import hashlib
import hmac
import os
import logging

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("agenthub.auth")

# 最小密钥长度
_MIN_KEY_LENGTH = 16


def _load_api_key() -> tuple[str | None, str]:
    """
    加载 API Key，按优先级依次尝试 API_KEY_HASH、API_KEY_FILE、API_KEY。
    返回 (密钥明文或 None, 来源描述)。
    """
    from app.config import settings

    # 1. API_KEY_HASH: SHA-256 哈希（最安全）
    key_hash = settings.api_key_hash.strip() if settings.api_key_hash else ""
    if key_hash:
        logger.info("API Key 认证方式: SHA-256 哈希（不存储明文密钥）")
        return key_hash, "hash"

    # 2. API_KEY_FILE: 从文件读取
    key_file = settings.api_key_file.strip() if settings.api_key_file else ""
    if key_file:
        try:
            with open(key_file, "r", encoding="utf-8") as f:
                key = f.read().strip()
            if key:
                logger.info("API Key 认证方式: 文件读取 (%s)", key_file)
                return key, "file"
        except Exception as e:
            logger.error("无法读取 API_KEY_FILE '%s': %s", key_file, e)
            raise RuntimeError("无法读取 API_KEY_FILE: {}".format(e)) from e

    # 3. API_KEY: 环境变量明文
    key = settings.api_key.strip() if settings.api_key else ""
    if key:
        logger.warning(
            "⚠  API Key 从环境变量 API_KEY 读取（明文）。"
            "生产环境建议使用 API_KEY_HASH 或 API_KEY_FILE 以避免密钥泄露。"
        )
        return key, "env"

    return None, ""


# 加载密钥
_PLAINTEXT_KEY, _KEY_SOURCE = _load_api_key()
AUTH_ENABLED = bool(_PLAINTEXT_KEY)

logger.info(
    "API Key 认证: %s",
    "已启用 (来源: %s)" % _KEY_SOURCE if AUTH_ENABLED else "未启用 (设置 API_KEY / API_KEY_FILE / API_KEY_HASH 以启用)",
)


def _validate_token(token: str) -> bool:
    """验证 token 是否匹配"""
    if not token or not _PLAINTEXT_KEY:
        return False

    if len(token) < _MIN_KEY_LENGTH:
        return False

    # 哈希模式：对 token 做 SHA-256 后比较（常量时间）
    if _KEY_SOURCE == "hash":
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return hmac.compare_digest(token_hash, _PLAINTEXT_KEY)

    # 明文 / 文件模式：常量时间比较
    return hmac.compare_digest(token, _PLAINTEXT_KEY)


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """API Key 验证中间件"""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # 非 API 路由放行
        if not path.startswith("/api/"):
            return await call_next(request)

        # OPTIONS 预检请求放行（CORS）
        if request.method == "OPTIONS":
            return await call_next(request)

        if not AUTH_ENABLED:
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=401,
                detail="缺少认证令牌。请在 Authorization 头中提供 Bearer <api_key>",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header[7:]

        # 速率限制保护：对无效 token 增加短暂延迟（防暴力破解）
        if not _validate_token(token):
            import asyncio
            await asyncio.sleep(0.3)  # 300ms 延迟
            raise HTTPException(
                status_code=401,
                detail="无效的 API Key",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
