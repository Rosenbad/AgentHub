import os
import sqlite3
from typing import AsyncGenerator
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# DB 路径: 优先使用配置项，否则默认放在 backend/ 目录下
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_DB_PATH = settings.db_path if settings.db_path else str(_BACKEND_DIR / "agenthub.db")


def _sync_connect():
    """同步连接函数，确保使用绝对路径"""
    return sqlite3.connect(_DB_PATH, check_same_thread=False)


# 使用 creator 参数绕过 URL 路径解析问题（Windows 绝对路径兼容）
engine = create_async_engine(
    "sqlite+aiosqlite://",
    creator=_sync_connect,
    echo=False,
)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()
