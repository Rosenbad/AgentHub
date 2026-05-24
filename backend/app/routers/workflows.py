import json
import re
from typing import List, Dict, Optional, Any

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.workflow import Workflow
from app.schemas import WorkflowCreate, WorkflowUpdate, WorkflowResponse
from app.scheduler import validate_dag
from app.agents.registry import AgentRegistry
from app.adapters import create_adapter
from app.adapters.factory import create_adapter_from_db

logger = logging.getLogger("agenthub.workflows")
workflow_router = APIRouter()


AGENT_TYPE_INFO = {
    "print": "打印输出：将上游数据打印到日志或控制台",
    "llm": "大语言模型：使用LLM进行文本生成、推理、对话等通用任务",
    "search": "搜索：从互联网或知识库搜索信息",
    "save": "保存：将结果保存为文件或报告",
    "code": "代码执行：编写和运行代码",
    "preview": "预览：预览HTML/前端页面",
    "deploy": "部署：将应用部署到服务器",
    "orchestrator": "编排器：协调多个Agent的协作",
    "dataanalysis": "数据分析：对数据进行分析和可视化",
    "contentwriter": "内容写作：撰写文章、报告等",
    "translator": "翻译：多语言翻译",
    "summarizer": "摘要生成：生成文本摘要",
    "research": "研究调研：深度研究和调研分析",
}


def _build_system_prompt(agent_types):
    descriptions = []
    for atype in agent_types:
        desc = AGENT_TYPE_INFO.get(atype, atype)
        descriptions.append("- `{}`: {}".format(atype, desc))

    return """你是一个工作流设计专家。根据用户的自然语言描述，生成一个DAG（有向无环图）工作流结构。

## 可用的节点类型
{agent_types}

## 输出格式
请严格按照以下JSON格式输出，不要包含任何其他文字：
```json
{{{{
    "name": "工作流名称",
    "description": "工作流描述",
    "dag": {{{{
        "nodes": [
            {{{{"id": "node1", "type": "search", "label": "搜索新闻", "config": {{{{"query": "最新AI新闻"}}}}}}}},
            {{{{"id": "node2", "type": "llm", "label": "分析内容", "config": {{{{"prompt": "分析以下新闻内容"}}}}}}}}
        ],
        "edges": [
            {{{{"source": "node1", "target": "node2"}}}}
        ]
    }}}}
}}}}
```

## 规则
1. 每个节点必须有唯一的id（如node1, node2...）、type（必须是上面列出的类型之一）、label（中文显示名）、config（相关参数）
2. 每条边必须有source（源节点id）和target（目标节点id）
3. 节点必须形成有效的DAG（无环），按逻辑顺序连接
4. 使用中文作为label和description的语言
5. 只输出JSON，不要包含解释文字
6. config中的参数要具体、可执行，不要留空或写占位符

## 示例1 - 简单任务
用户描述: "帮我搜索最新的AI新闻，然后总结一下"
输出:
```json
{{{{
    "name": "AI新闻搜索与总结",
    "description": "搜索最新AI新闻并生成摘要",
    "dag": {{{{
        "nodes": [
            {{{{"id": "node1", "type": "search", "label": "搜索AI新闻", "config": {{{{"query": "最新人工智能新闻 2024"}}}}}}}},
            {{{{"id": "node2", "type": "llm", "label": "总结新闻", "config": {{{{"prompt": "请总结以下新闻的要点，每条新闻用一句话概括"}}}}}}}}
        ],
        "edges": [
            {{{{"source": "node1", "target": "node2"}}}}
        ]
    }}}}
}}}}
```

## 示例2 - 复杂任务
用户描述: "分析这个Python项目的代码质量，生成报告，然后部署到服务器"
输出:
```json
{{{{
    "name": "代码质量分析与部署",
    "description": "分析代码质量、生成报告、自动部署",
    "dag": {{{{
        "nodes": [
            {{{{"id": "node1", "type": "code", "label": "代码静态分析", "config": {{{{"task": "运行pylint和mypy检查代码质量"}}}}}}}},
            {{{{"id": "node2", "type": "llm", "label": "生成分析报告", "config": {{{{"prompt": "根据代码分析结果，生成详细的代码质量报告"}}}}}}}},
            {{{{"id": "node3", "type": "save", "label": "保存报告", "config": {{{{"filename": "code_quality_report.md"}}}}}}}},
            {{{{"id": "node4", "type": "deploy", "label": "部署应用", "config": {{{{"target": "production"}}}}}}}}
        ],
        "edges": [
            {{{{"source": "node1", "target": "node2"}}}},
            {{{{"source": "node2", "target": "node3"}}}},
            {{{{"source": "node3", "target": "node4"}}}}
        ]
    }}}}
}}}}
```""".format(agent_types="\n".join(descriptions))


@workflow_router.post("/", response_model=WorkflowResponse)
async def create_workflow(body: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    """创建工作流"""
    logger.info("Creating workflow: name=%s", body.name)
    try:
        validate_dag(
            [n.model_dump() for n in body.dag.nodes],
            [e.model_dump() for e in body.dag.edges],
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail="DAG 验证失败: {}".format(e))

    workflow = Workflow(
        name=body.name,
        description=body.description,
        dag_json=body.dag.model_dump_json(),
    )
    db.add(workflow)
    await db.commit()
    await db.refresh(workflow)
    logger.info("Workflow created: id=%s", workflow.id)
    return WorkflowResponse.from_orm_workflow(workflow)


@workflow_router.get("/", response_model=List[WorkflowResponse])
async def list_workflows(db: AsyncSession = Depends(get_db)):
    """获取工作流列表"""
    result = await db.execute(select(Workflow).order_by(Workflow.created_at.desc()))
    workflows = result.scalars().all()
    return [WorkflowResponse.from_orm_workflow(w) for w in workflows]


@workflow_router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    """获取单个工作流"""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return WorkflowResponse.from_orm_workflow(workflow)


@workflow_router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(workflow_id: str, body: WorkflowUpdate, db: AsyncSession = Depends(get_db)):
    """更新工作流"""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")

    if body.name is not None:
        workflow.name = body.name
    if body.description is not None:
        workflow.description = body.description
    if body.dag is not None:
        try:
            validate_dag(
                [n.model_dump() for n in body.dag.nodes],
                [e.model_dump() for e in body.dag.edges],
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail="DAG 验证失败: {}".format(e))
        workflow.dag_json = body.dag.model_dump_json()

    await db.commit()
    await db.refresh(workflow)
    logger.info("Workflow updated: id=%s", workflow.id)
    return WorkflowResponse.from_orm_workflow(workflow)


@workflow_router.delete("/{workflow_id}")
async def delete_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    """删除工作流"""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")

    await db.delete(workflow)
    await db.commit()
    logger.info("Workflow deleted: id=%s", workflow_id)
    return {"message": "删除成功"}


def _get_valid_agent_types():
    registered = AgentRegistry.list_types()
    if registered:
        return list(registered.keys())
    return list(AGENT_TYPE_INFO.keys())


async def _generate_via_llm(prompt, name, model_service_id=None):
    """使用LLM生成工作流DAG"""
    valid_types = _get_valid_agent_types()
    system_prompt = _build_system_prompt(valid_types)

    user_message = "请根据以下描述生成工作流：\n\n{}".format(prompt)
    if name:
        user_message += "\n\n工作流名称：{}".format(name)

    if model_service_id:
        from app.database import async_session
        from app.models.model_service import ModelService
        async with async_session() as db:
            svc_result = await db.execute(select(ModelService).where(ModelService.id == model_service_id))
            service = svc_result.scalar_one_or_none()
        if service:
            adapter = create_adapter(config={
                "service_type": service.service_type,
                "base_url": service.base_url,
                "api_key": service.api_key or "",
                "model": service.default_model,
                "timeout": 180,
            })
        else:
            adapter = create_adapter(config={"timeout": 180})
    else:
        adapter = create_adapter(config={"timeout": 180})
    reply = await adapter.chat([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ])

    dag = _parse_llm_response(reply)
    if dag is None:
        raise ValueError("无法从LLM响应中解析出有效的工作流结构")

    dag = _normalize_dag(dag, prompt, name)
    _validate_dag_structure(dag)
    return dag


def _parse_llm_response(reply):
    """从LLM响应中提取JSON DAG结构"""
    json_match = re.search(r'\{[\s\S]*\}', reply)
    if not json_match:
        logger.warning("No JSON found in LLM response")
        return None

    try:
        data = json.loads(json_match.group(0))
    except json.JSONDecodeError:
        logger.warning("Failed to parse JSON from LLM response")
        return None

    dag = data.get("dag")
    if dag is None:
        if "nodes" in data and "edges" in data:
            dag = data
        else:
            return None

    if "nodes" not in dag or "edges" not in dag:
        return None

    if not isinstance(dag["nodes"], list) or not isinstance(dag["edges"], list):
        return None

    if len(dag["nodes"]) == 0:
        return None

    return {
        "name": data.get("name", ""),
        "description": data.get("description", ""),
        "dag": dag,
    }


def _normalize_dag(dag, prompt, name):
    """规范化DAG：自动生成ID、修正类型、填充label"""
    valid_types = _get_valid_agent_types()

    nodes = dag["dag"]["nodes"]
    edges = dag["dag"]["edges"]

    for i, node in enumerate(nodes):
        if "id" not in node or not node["id"]:
            node["id"] = "node{}".format(i + 1)
        if "label" not in node or not node["label"]:
            node["label"] = node.get("type", "节点{}".format(i + 1))
        if "config" not in node:
            node["config"] = {}
        node_type = node.get("type", "llm")
        if node_type not in valid_types:
            node["type"] = "llm"

    for edge in edges:
        if "source" not in edge:
            edge["source"] = ""
        if "target" not in edge:
            edge["target"] = ""

    if not dag.get("name"):
        dag["name"] = name or "AI生成的工作流"
    if not dag.get("description"):
        dag["description"] = "根据描述自动生成：{}".format(prompt)

    return dag


def _validate_dag_structure(dag):
    """验证DAG结构合法性"""
    nodes = dag["dag"]["nodes"]
    edges = dag["dag"]["edges"]

    node_ids = {n["id"] for n in nodes}
    for e in edges:
        if e["source"] not in node_ids:
            raise ValueError("边引用了不存在的源节点: {}".format(e["source"]))
        if e["target"] not in node_ids:
            raise ValueError("边引用了不存在的目标节点: {}".format(e["target"]))

    try:
        validate_dag(nodes, edges)
    except Exception as e:
        raise ValueError("DAG验证失败: {}".format(e))


def _generate_mock_dag(prompt, name):
    """当LLM不可用时，根据关键词生成模拟工作流"""
    keyword_map = [
        (["搜索", "search"], "search"),
        (["分析", "analysis", "analyze"], "dataanalysis"),
        (["保存", "save", "导出", "export"], "save"),
        (["写", "生成", "create", "write", "撰写"], "contentwriter"),
        (["翻译", "translate"], "translator"),
        (["摘要", "summarize", "summary"], "summarizer"),
        (["研究", "research", "调研"], "research"),
        (["代码", "code", "编程"], "code"),
        (["部署", "deploy", "发布"], "deploy"),
        (["预览", "preview"], "preview"),
        (["编排", "orchestrat", "协调"], "orchestrator"),
    ]

    matched_types = []
    for keywords, agent_type in keyword_map:
        for kw in keywords:
            if kw.lower() in prompt.lower():
                if agent_type not in matched_types:
                    matched_types.append(agent_type)
                break

    if not matched_types:
        matched_types = ["llm", "print"]

    node_labels = {
        "search": "搜索信息",
        "dataanalysis": "分析数据",
        "save": "保存结果",
        "contentwriter": "生成内容",
        "translator": "翻译内容",
        "summarizer": "生成摘要",
        "research": "调研分析",
        "code": "编写代码",
        "deploy": "部署发布",
        "preview": "预览结果",
        "orchestrator": "任务编排",
        "llm": "LLM处理",
        "print": "输出结果",
    }

    nodes = []
    edges = []

    for i, atype in enumerate(matched_types):
        node_id = "node{}".format(i + 1)
        nodes.append({
            "id": node_id,
            "type": atype,
            "label": node_labels.get(atype, atype),
            "config": {},
        })
        if i > 0:
            edges.append({
                "source": "node{}".format(i),
                "target": node_id,
            })

    if not name:
        name = "AI生成的工作流"

    dag = {
        "name": name,
        "description": "根据描述自动生成：{}".format(prompt),
        "dag": {
            "nodes": nodes,
            "edges": edges,
        },
    }

    try:
        _validate_dag_structure(dag)
    except Exception:
        pass

    return dag


@workflow_router.post("/generate")
async def generate_workflow_from_prompt(body: Dict[str, Any]):
    """
    AI辅助生成工作流：根据自然语言描述自动生成 DAG 工作流结构。

    请求体:
    {
        "prompt": "搜索最新AI新闻，分析内容后保存为报告",
        "name": "AI新闻分析工作流"  // 可选，不提供则自动生成
    }

    返回:
    {
        "name": "工作流名称",
        "description": "工作流描述",
        "dag": {
            "nodes": [
                {"id": "node1", "type": "search", "label": "搜索新闻", "config": {...}},
                ...
            ],
            "edges": [
                {"source": "node1", "target": "node2"},
                ...
            ]
        }
    }
    """
    prompt = body.get("prompt", "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="prompt 不能为空")

    name = body.get("name", "").strip() or None
    model_service_id = body.get("model_service_id", "").strip() or None

    try:
        dag = await _generate_via_llm(prompt, name, model_service_id)
        logger.info("Workflow generated via LLM for prompt: %s", prompt[:80])
    except Exception as e:
        logger.warning("LLM generation failed: %s, falling back to mock generation", e)
        dag = _generate_mock_dag(prompt, name)
        logger.info("Workflow generated via mock for prompt: %s", prompt[:80])

    return dag
