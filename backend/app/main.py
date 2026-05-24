import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

# 加载 .env 环境变量（必须在 import agents 之前）
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.database import engine, Base
from app.models import Workflow, WorkflowRun, ChatSession, ChatMessage, Pipeline, MemoryIdentity, MemoryKeyFact, MemorySummary, MemoryCrossSession, ModelService, AgentModelBinding, AgentStats, ExternalAgent, Skill  # noqa: F401 — ensure models are registered
from app.models.knowledge import ProjectKnowledge, ProjectContextSnapshot, ContextInjectionLog  # noqa: F401 — ensure knowledge tables are registered
from app.agents import BaseAgent, AgentRegistry  # noqa: F401 — ensure agents are registered
from app.config import settings as _s
from app.auth import ApiKeyMiddleware, AUTH_ENABLED as _auth_enabled
from app.rate_limit import RateLimitMiddleware, ENABLED as _rate_limit_enabled
from app.routers import (
    workflow_router,
    run_router,
    agent_router,
    chat_router,
    preview_router,
    review_router,
    marketplace_router,
    audit_router,
    sandbox_router,
    knowledge_router,
    memory_router,
    pipeline_router,
    settings_router,
    skills_router,
)
from app.routers.external_agents import router as external_agents_router
from app.routers.negotiation import negotiation_router
from app.routers.filesystem import filesystem_router

logger = logging.getLogger("agenthub")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时创建数据库表（使用同步 sqlite3 + SQLAlchemy creator 方式，避免 URL 路径解析问题）
    import sqlite3 as _sqlite3
    from sqlalchemy import create_engine as _create_engine
    from app.database import _DB_PATH

    def _creator():
        return _sqlite3.connect(_DB_PATH, check_same_thread=False)

    _sync_engine = _create_engine("sqlite://", creator=_creator)
    Base.metadata.create_all(_sync_engine)
    _sync_engine.dispose()

    # 自动迁移：为已有表添加缺失的列（SQLite 不支持 IF NOT EXISTS ADD COLUMN，需先检查）
    _ALLOWED_TABLES = {"project_knowledge"}
    _ALLOWED_COLUMNS = {"valid_until", "trust_score"}
    _ALLOWED_DEFS = {"DATETIME", "INTEGER DEFAULT 5"}

    def _column_exists(conn, table: str, column: str) -> bool:
        if table not in _ALLOWED_TABLES:
            raise ValueError(f"Migration table not in allowlist: {table}")
        cols = {row[1] for row in conn.execute("PRAGMA table_info(?)", (table,)).fetchall()}
        return column in cols

    _mig_conn = _sqlite3.connect(_DB_PATH)
    try:
        _migrations = [
            ("project_knowledge", "valid_until", "DATETIME"),
            ("project_knowledge", "trust_score", "INTEGER DEFAULT 5"),
        ]
        for _tbl, _col, _col_def in _migrations:
            if _tbl not in _ALLOWED_TABLES or _col not in _ALLOWED_COLUMNS or _col_def not in _ALLOWED_DEFS:
                logger.error("Migration rejected: %s.%s (%s) not in allowlist", _tbl, _col, _col_def)
                continue
            if not _column_exists(_mig_conn, _tbl, _col):
                _mig_conn.execute(f"ALTER TABLE {_tbl} ADD COLUMN {_col} {_col_def}")
                logger.info("Migration: added %s.%s (%s)", _tbl, _col, _col_def)
        _mig_conn.commit()
    except Exception as e:
        logger.warning("Migration check failed (non-fatal): %s", e)
    finally:
        _mig_conn.close()

    # Verify tables actually exist
    try:
        _conn = _sqlite3.connect(_DB_PATH)
        _tables = [t[0] for t in _conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        _conn.close()
        logger.info("DB path: %s | Tables: %s | Size: %d bytes",
                     _DB_PATH, _tables, os.path.getsize(_DB_PATH))
    except Exception as e:
        logger.error("DB verification failed: %s", e)

    # Seed agent_stats for all registered agent types (zero-initialized)
    import uuid as _uuid
    from datetime import datetime as _dt, timezone as _tz
    _now = _dt.now(_tz.utc).isoformat()
    _conn = _sqlite3.connect(_DB_PATH)
    existing = {r[0] for r in _conn.execute("SELECT agent_type FROM agent_stats").fetchall()}
    for _at in AgentRegistry.list_types():
        if _at not in existing:
            _conn.execute(
                "INSERT INTO agent_stats (id, agent_type, call_count, total_duration_ms, success_count, fail_count, token_usage, created_at, updated_at) VALUES (?, ?, 0, 0, 0, 0, 0, ?, ?)",
                (str(_uuid.uuid4()), _at, _now, _now)
            )
    _conn.commit()
    _conn.close()

    # 同步内置技能到数据库
    from app.skills.manager import get_skill_manager as _get_skill_manager
    _sm = _get_skill_manager()
    _sm.seed_builtin_skills()
    _sm.load_custom_skills()

    # 从数据库加载知识库索引（恢复重启前的知识）
    from app.knowledge import get_retriever as _get_retriever
    _retriever = _get_retriever()
    _retriever.load_from_db()

    # 打印已注册的 Agent 类型
    registered = AgentRegistry.list_types()
    logger.info("Registered agents: %s", list(registered.keys()))

    yield


app = FastAPI(
    title="AgentHub",
    description="AI Agent 工作流引擎",
    version="0.2.0",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理：记录完整日志，但只返回安全信息给客户端"""
    from fastapi import HTTPException
    if isinstance(exc, HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=getattr(exc, "headers", None),
        )
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
    )


# CORS 配置：从 settings / 环境变量读取
logger.info("CORS origins: %s (credentials=%s)", _s.cors_origins, _s.cors_credentials)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_s.cors_origins,
    allow_credentials=_s.cors_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 速率限制中间件（在认证之前执行，防止未认证请求消耗服务器资源）
app.add_middleware(RateLimitMiddleware)
logger.info("Rate limiting: %s", "enabled" if _rate_limit_enabled else "disabled")

# API Key 认证中间件（仅当环境变量 API_KEY / API_KEY_FILE / API_KEY_HASH 设置时激活）
app.add_middleware(ApiKeyMiddleware)
logger.info("API Key auth: %s", "enabled" if _auth_enabled else "disabled (set API_KEY / API_KEY_FILE / API_KEY_HASH to enable)")

app.include_router(workflow_router, prefix="/api/workflows", tags=["Workflows"])
app.include_router(run_router, prefix="/api/workflows", tags=["Runs"])
app.include_router(agent_router, prefix="/api/agents", tags=["Agents"])
app.include_router(chat_router, prefix="/api/chat", tags=["Chat"])
app.include_router(preview_router, prefix="/api/preview", tags=["Preview"])
app.include_router(review_router, prefix="/api/review", tags=["Review"])
app.include_router(marketplace_router, prefix="/api/marketplace", tags=["Marketplace"])
app.include_router(audit_router, prefix="/api/audit", tags=["Audit"])
app.include_router(sandbox_router, prefix="/api/sandbox", tags=["Sandbox"])
app.include_router(knowledge_router, prefix="/api/knowledge", tags=["Knowledge"])
app.include_router(memory_router, prefix="/api/memory", tags=["Memory"])
app.include_router(settings_router, prefix="/api/settings", tags=["Settings"])
app.include_router(external_agents_router, prefix="/api/settings", tags=["External Agents"])
app.include_router(negotiation_router, prefix="/api/negotiation", tags=["Negotiation"])
app.include_router(skills_router, prefix="/api/skills", tags=["Skills"])
app.include_router(filesystem_router)
from app.routers.health import health_router

# pipeline_router 已在构造函数中设置了 prefix="/api/pipeline"，不再重复添加
app.include_router(pipeline_router)

# 健康检查（无需 /api/ 前缀，直接 /health）
app.include_router(health_router)

# ===== 日志配置 =====
# 控制台输出保持原有格式；文件输出使用结构化 JSON 格式
_log_level = _s.log_level.upper()
_backend_dir = Path(__file__).resolve().parent.parent  # backend/ 目录
_log_file = _s.log_file or str(_backend_dir / "logs" / "agenthub.log")
_log_max_bytes = _s.log_max_bytes  # 默认 10MB
_log_backup_count = _s.log_backup_count

# 确保日志目录存在
_log_dir = os.path.dirname(_log_file)
if _log_dir:
    os.makedirs(_log_dir, exist_ok=True)

# 控制台 handler
_console_handler = logging.StreamHandler()
_console_handler.setLevel(_log_level)
_console_handler.setFormatter(logging.Formatter(
    "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
))

# 文件 handler（JSON 格式，便于日志分析）
import json as _json
from logging.handlers import RotatingFileHandler

class _JsonFormatter(logging.Formatter):
    def format(self, record):
        obj = {
            "ts": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info and record.exc_info[1]:
            obj["exc"] = str(record.exc_info[1])
        return _json.dumps(obj, ensure_ascii=False)

_file_handler = RotatingFileHandler(
    _log_file, maxBytes=_log_max_bytes, backupCount=_log_backup_count, encoding="utf-8"
)
_file_handler.setLevel(_log_level)
_file_handler.setFormatter(_JsonFormatter())

# 应用到根 logger
_root_logger = logging.getLogger()
_root_logger.setLevel(_log_level)
_root_logger.handlers.clear()
_root_logger.addHandler(_console_handler)
_root_logger.addHandler(_file_handler)

logger.info("Logging configured: level=%s file=%s", _log_level, _log_file)