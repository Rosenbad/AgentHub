"""
DAG 调度器：验证有向无环图、拓扑排序、按层级顺序执行节点
"""
import asyncio
import json
import logging
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import List, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import Workflow, WorkflowRun
from app.agents.registry import AgentRegistry
from app.events import RunEventManager

logger = logging.getLogger("agenthub.scheduler")


class CycleError(Exception):
    """DAG 中存在环"""
    pass


class DisconnectedNodeError(Exception):
    """存在无法到达的孤立节点"""
    pass


def validate_dag(nodes: List[dict], edges: List[dict]) -> bool:
    """
    验证 DAG 是否合法：
    1. 无环
    2. 所有节点都在 nodes 列表中
    """
    node_ids = {n["id"] for n in nodes}
    edge_set = {(e["source"], e["target"]) for e in edges}

    for src, tgt in edge_set:
        if src not in node_ids or tgt not in node_ids:
            raise DisconnectedNodeError("边 ({} -> {}) 引用了不存在的节点".format(src, tgt))

    in_degree = defaultdict(int)
    adjacency = defaultdict(list)
    for nid in node_ids:
        in_degree.setdefault(nid, 0)
    for src, tgt in edge_set:
        adjacency[src].append(tgt)
        in_degree[tgt] += 1

    queue = deque([nid for nid in node_ids if in_degree[nid] == 0])
    visited = 0

    while queue:
        nid = queue.popleft()
        visited += 1
        for neighbor in adjacency[nid]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if visited != len(node_ids):
        raise CycleError("DAG 中存在环，无法进行拓扑排序")

    return True


def schedule(nodes: List[dict], edges: List[dict]) -> List[List[str]]:
    """
    按拓扑层级返回执行计划，同一层级的节点可并行执行。
    返回: [[node_id, ...], [node_id, ...], ...]
    """
    validate_dag(nodes, edges)

    node_ids = {n["id"] for n in nodes}
    edge_set = {(e["source"], e["target"]) for e in edges}

    in_degree = defaultdict(int)
    adjacency = defaultdict(list)
    for nid in node_ids:
        in_degree.setdefault(nid, 0)
    for src, tgt in edge_set:
        adjacency[src].append(tgt)
        in_degree[tgt] += 1

    levels: List[List[str]] = []
    queue = deque([nid for nid in node_ids if in_degree[nid] == 0])
    visited = 0

    while queue:
        level_size = len(queue)
        level = []
        for _ in range(level_size):
            nid = queue.popleft()
            level.append(nid)
            visited += 1
            for neighbor in adjacency[nid]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        levels.append(level)

    if visited != len(node_ids):
        raise CycleError("DAG 中存在环")

    return levels


async def execute_node(node_id: str, node_type: str, config: dict, input_data: Optional[dict] = None, db=None, timeout: int = 300) -> dict:
    """执行单个节点，带全局超时保护。

    Args:
        timeout: 执行超时秒数，默认 300 秒（5 分钟）
    """
    import time as _time
    agent_cls = AgentRegistry.get_or_raise(node_type)
    agent = agent_cls()
    start = _time.time()
    try:
        result = await asyncio.wait_for(
            agent.execute(node_id, config, input_data),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        duration = round((_time.time() - start) * 1000, 1)
        logger.error("Node [%s] execution timed out after %ds", node_id, timeout)
        if db:
            try:
                from app.stats import record_agent_call
                await record_agent_call(db, node_type, duration, False, 0)
            except Exception:
                pass
        return {"node_id": node_id, "node_type": node_type, "status": "failed", "error": "Execution timed out after {}s".format(timeout)}
    duration = round((_time.time() - start) * 1000, 1)
    success = result.get("status") != "failed"
    token_usage = 0
    if hasattr(agent, 'adapter') and hasattr(agent.adapter, 'last_total_tokens'):
        token_usage = agent.adapter.last_total_tokens
    if db:
        try:
            from app.stats import record_agent_call
            await record_agent_call(db, node_type, duration, success, token_usage)
        except Exception:
            pass
    return result


async def execute_workflow(workflow: Workflow, run_id: str, db: AsyncSession) -> None:
    """
    执行工作流：按拓扑层级顺序执行节点，同层并行。

    Args:
        workflow: Workflow ORM 对象
        run_id: WorkflowRun ID
        db: 数据库 session
    """
    nodes = workflow.get_nodes()
    edges = workflow.get_edges()

    try:
        levels = schedule(nodes, edges)
    except Exception as e:
        logger.error("DAG 调度失败: %s", e)
        raise

    # 创建 / 更新 run 记录
    result = await db.execute(
        __import__("sqlalchemy").select(WorkflowRun).where(WorkflowRun.id == run_id)
    )
    run = result.scalar_one_or_none()
    if not run:
        raise ValueError("Run {} not found".format(run_id))

    run.status = "running"
    run.started_at = datetime.now(timezone.utc)
    await db.commit()

    logger.info("Starting workflow [%s] execution, %d levels", workflow.name, len(levels))

    node_outputs: Dict[str, dict] = {}

    try:
        for level_idx, level in enumerate(levels):
            logger.info("Level %d: %s", level_idx, level)

            # 收集上游数据
            tasks = []
            task_node_ids = []
            for node_id in level:
                node = next((n for n in nodes if n["id"] == node_id), None)
                if node is None:
                    continue

                node_type = node.get("type", "print")
                config = node.get("config", {})

                # 收集该节点所有上游的输出
                upstream_inputs = {}
                for edge in edges:
                    if edge["target"] == node_id and edge["source"] in node_outputs:
                        upstream_inputs[edge["source"]] = node_outputs[edge["source"]]

                input_data = upstream_inputs if upstream_inputs else None

                run.current_node = node_id
                await db.commit()

                # 发布节点开始事件
                await RunEventManager.publish_node_start(run_id, node_id, node_type)

                task_node_ids.append(node_id)
                tasks.append(execute_node(node_id, node_type, config, input_data, db=db))

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for node_id, output in zip(task_node_ids, results):
                if isinstance(output, Exception):
                    await RunEventManager.publish_node_error(run_id, node_id, "unknown", str(output))
                    node_outputs[node_id] = {"node_id": node_id, "status": "failed", "error": str(output)}
                else:
                    await RunEventManager.publish_node_done(run_id, node_id, output.get("node_type", "unknown"), output)
                    node_outputs[node_id] = output

        run.status = "completed"
        run.current_node = None
        run.finished_at = datetime.now(timezone.utc)
        run.result = {"levels": levels, "node_outputs": node_outputs}
        await db.commit()

        # 发布完成事件
        await RunEventManager.publish_run_done(run_id, "completed")

        logger.info("Workflow [%s] execution completed!", workflow.name)

    except Exception as e:
        logger.exception("Workflow [%s] execution failed: %s", workflow.name, e)
        run.status = "failed"
        run.current_node = None
        run.finished_at = datetime.now(timezone.utc)
        run.result = {"error": str(e)}
        await db.commit()
        await RunEventManager.publish_run_done(run_id, "failed")
