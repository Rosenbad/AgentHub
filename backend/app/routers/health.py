"""
健康检查端点

提供应用和依赖的健康状态检查，用于监控和运维。
"""
import os
import time
import logging

from fastapi import APIRouter

from app.database import _DB_PATH
from app.agents.registry import AgentRegistry
from app.sandbox.docker_executor import DOCKER_AVAILABLE, DOCKER_ERROR_MESSAGE

logger = logging.getLogger("agenthub.health")
health_router = APIRouter(tags=["Health"])

_START_TIME = time.time()


@health_router.get("/health")
async def health_check():
    """
    基础健康检查：返回应用存活状态。
    用于 Kubernetes liveness probe 或负载均衡健康检查。
    """
    return {
        "status": "ok",
        "uptime_seconds": round(time.time() - _START_TIME, 1),
    }


@health_router.get("/health/knowledge")
async def knowledge_health():
    """知识库检索器诊断：查看索引状态和测试检索"""
    from app.knowledge import get_retriever
    import sqlite3
    from app.database import _DB_PATH

    retriever = get_retriever()

    # 检查数据库文件
    import os
    db_exists = os.path.exists(_DB_PATH)
    db_size = os.path.getsize(_DB_PATH) if db_exists else 0

    # 检查所有表
    tables = []
    db_items = []
    snapshot_list = []
    db_error = None
    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]

        if 'project_knowledge' in tables:
            rows = conn.execute("SELECT project_path, COUNT(*) as cnt FROM project_knowledge GROUP BY project_path").fetchall()
            db_items = [{"project_path": r[0], "count": r[1]} for r in rows]
        else:
            db_items = [{"warning": "project_knowledge table does not exist"}]

        if 'project_context_snapshot' in tables:
            snapshots = conn.execute("SELECT project_path, created_at FROM project_context_snapshot ORDER BY ROWID DESC LIMIT 3").fetchall()
            snapshot_list = [{"project_path": r[0], "created_at": r[1]} for r in snapshots]
        else:
            snapshot_list = [{"warning": "project_context_snapshot table does not exist"}]

        conn.close()
    except Exception as e:
        db_error = str(e)

    return {
        "db_path": _DB_PATH,
        "db_exists": db_exists,
        "db_size_bytes": db_size,
        "db_tables": tables,
        "db_error": db_error,
        "retriever_indices": len(retriever.indices),
        "indexed_project_keys": list(retriever.indices.keys()),
        "corpus_sizes": {k: len(v) for k, v in retriever.corpus.items()},
        "db_knowledge": db_items,
        "db_snapshots": snapshot_list,
    }


@health_router.get("/health/db-test")
async def db_test():
    """直接测试数据库写入能力"""
    import sqlite3
    import uuid
    from datetime import datetime, timezone
    from app.database import _DB_PATH

    results = {"db_path": _DB_PATH}

    # 测试写入 project_context_snapshot
    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        test_id = str(uuid.uuid4())
        test_path = "__health_test__"
        test_content = '{"test": true}'
        test_version = datetime.now().strftime("%Y%m%d%H%M%S")
        now_iso = datetime.now(timezone.utc).isoformat()

        conn.execute(
            "INSERT INTO project_context_snapshot (id, project_path, snapshot_content, version, created_at) VALUES (?, ?, ?, ?, ?)",
            (test_id, test_path, test_content, test_version, now_iso)
        )
        conn.commit()

        # 验证写入
        row = conn.execute("SELECT id, project_path FROM project_context_snapshot WHERE id = ?", (test_id,)).fetchone()
        results["snapshot_write"] = "ok" if row else "FAILED"
        results["snapshot_read_back"] = {"id": row[0], "path": row[1]} if row else None

        # 清理测试数据
        conn.execute("DELETE FROM project_context_snapshot WHERE id = ?", (test_id,))
        conn.commit()

        # 检查现有数据量
        cnt = conn.execute("SELECT COUNT(*) FROM project_context_snapshot").fetchone()[0]
        results["total_snapshots"] = cnt

        conn.close()
    except Exception as e:
        results["snapshot_write"] = "ERROR"
        results["error"] = str(e)

    return results


@health_router.get("/health/detailed")
async def health_detailed():
    """
    详细健康检查：检查所有依赖的状态。
    用于 Kubernetes readiness probe 或运维监控。

    返回:
    - status: "healthy" | "degraded" | "unhealthy"
    - checks: 各依赖检查结果
    """
    checks = {}

    # 1. 数据库
    db_path = _DB_PATH
    db_ok = os.path.exists(db_path) and os.path.getsize(db_path) > 0
    checks["database"] = {
        "status": "ok" if db_ok else "error",
        "path": db_path,
        "size_bytes": os.path.getsize(db_path) if db_ok else 0,
    }

    # 2. Docker
    checks["docker"] = {
        "status": "ok" if DOCKER_AVAILABLE else "unavailable",
        "error": DOCKER_ERROR_MESSAGE if not DOCKER_AVAILABLE else None,
    }

    # 3. Agents
    agents = AgentRegistry.list_types()
    checks["agents"] = {
        "status": "ok",
        "count": len(agents),
        "types": list(agents.keys()),
    }

    # 4. Knowledge Retriever
    try:
        from app.knowledge import get_retriever
        retriever = get_retriever()
        checks["knowledge"] = {
            "status": "ok" if retriever.indices else "empty",
            "indexed_projects": len(retriever.indices),
            "project_keys": list(retriever.indices.keys()),
            "total_items": sum(len(v) for v in retriever.corpus.values()),
        }
    except Exception as e:
        checks["knowledge"] = {"status": "error", "error": str(e)}

    # 综合状态
    all_ok = all(c.get("status") == "ok" for c in checks.values())
    has_critical_failure = not db_ok
    overall = "healthy" if all_ok else ("unhealthy" if has_critical_failure else "degraded")

    return {
        "status": overall,
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "checks": checks,
    }
