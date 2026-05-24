"""
知识库 API 路由

提供项目扫描、知识管理、检索和上下文注入的 API 接口。
"""
import json
import uuid
import logging
from datetime import datetime, timezone
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.knowledge import ProjectKnowledge, ProjectContextSnapshot, ContextInjectionLog
from app.models.model_service import ModelService
from app.knowledge import (
    ProjectContext,
    ProjectScanner,
    scan_project,
    get_retriever,
    create_context_injector,
    InjectionResult,
    chunk_text,
    chunk_code,
    get_embedding,
    get_embeddings_batch,
)

logger = logging.getLogger("agenthub.knowledge")
knowledge_router = APIRouter()


class ScanProjectRequest(BaseModel):
    project_path: str = Field(..., description="项目根目录路径")


class ProjectContextResponse(BaseModel):
    project_path: str
    project_name: str
    tech_stack: List[str]
    architecture: str
    source_dirs: List[str]
    test_dirs: List[str]
    config_files: dict
    coding_conventions: dict
    ci_cd_config: dict
    key_dependencies: List[str]
    build_commands: dict
    last_modified: Optional[str] = None
    project_description: str = ""
    directory_tree: str = ""
    entry_points: List[str] = []
    api_routes: List[dict] = []
    db_models: List[dict] = []
    code_symbols: List[dict] = []
    env_variables: List[str] = []
    runtime_versions: dict = {}
    all_dependencies: List[str] = []


class RetrievedChunkResponse(BaseModel):
    id: str
    title: str
    content: str
    category: str
    relevance_score: float
    file_references: List[str]
    relevance_tags: List[str]


class AddKnowledgeRequest(BaseModel):
    project_path: str
    category: str
    title: str
    content: str
    tags: List[str] = Field(default_factory=list)
    file_references: List[str] = Field(default_factory=list)
    valid_until: Optional[str] = Field(None, description="过期时间 ISO 格式，空表示永不过期")
    trust_score: int = Field(5, ge=1, le=10, description="可信度评分 1-10")


class InjectContextRequest(BaseModel):
    agent_type: str
    project_path: str
    task_description: str


class UploadDocumentRequest(BaseModel):
    project_path: str
    filename: str
    content: str
    category: str = "document"
    tags: List[str] = Field(default_factory=list)
    max_chunk_size: int = 500
    generate_embeddings: bool = False
    embedding_service_id: Optional[str] = None


class HybridRetrieveRequest(BaseModel):
    project_path: str
    query: str
    category: Optional[str] = None
    top_k: int = 5
    embedding_service_id: Optional[str] = None
    bm25_weight: float = 0.4
    embedding_weight: float = 0.6


class GenerateEmbeddingsRequest(BaseModel):
    project_path: str
    embedding_service_id: Optional[str] = None


class InjectionResultResponse(BaseModel):
    system_prompt_addition: str
    retrieved_knowledge: List[dict]
    confidence: float
    injected_at: Optional[str] = None


class KnowledgeListResponse(BaseModel):
    items: List[dict]
    total: int


def _knowledge_to_dict(knowledge: ProjectKnowledge) -> dict:
    """将 ProjectKnowledge 转换为字典"""
    return {
        'id': knowledge.id,
        'project_path': knowledge.project_path,
        'category': knowledge.category,
        'title': knowledge.title,
        'content': knowledge.content,
        'file_references': knowledge.file_references or [],
        'relevance_tags': knowledge.relevance_tags or [],
        'valid_until': knowledge.valid_until.isoformat() if knowledge.valid_until else None,
        'trust_score': knowledge.trust_score,
        'created_at': knowledge.created_at.isoformat() if knowledge.created_at else None,
        'updated_at': knowledge.updated_at.isoformat() if knowledge.updated_at else None,
        'use_count': knowledge.use_count,
    }


def _context_to_dict(context: ProjectContext) -> dict:
    """将 ProjectContext 转换为字典"""
    try:
        last_modified = context.last_modified.isoformat() if context.last_modified else None
    except Exception:
        last_modified = None
    return {
        'project_path': context.project_path,
        'project_name': context.project_name,
        'tech_stack': context.tech_stack or [],
        'architecture': context.architecture or 'unknown',
        'source_dirs': context.source_dirs or [],
        'test_dirs': context.test_dirs or [],
        'config_files': context.config_files or {},
        'coding_conventions': context.coding_conventions or {},
        'ci_cd_config': context.ci_cd_config or {},
        'key_dependencies': context.key_dependencies or [],
        'build_commands': context.build_commands or {},
        'last_modified': last_modified,
        'project_description': context.project_description or '',
        'directory_tree': context.directory_tree or '',
        'entry_points': context.entry_points or [],
        'api_routes': context.api_routes or [],
        'db_models': context.db_models or [],
        'code_symbols': context.code_symbols or [],
        'env_variables': context.env_variables or [],
        'runtime_versions': context.runtime_versions or {},
        'all_dependencies': context.all_dependencies or [],
    }


@knowledge_router.post("/scan", response_model=ProjectContextResponse)
async def scan_project_endpoint(request: ScanProjectRequest, db: AsyncSession = Depends(get_db)):
    """
    扫描项目并生成项目上下文

    分析项目结构、技术栈、编码规范、CI/CD 配置等信息，
    并将扫描结果存储到数据库和知识库索引中。
    """
    import sqlite3 as _sqlite3
    from app.database import _DB_PATH

    project_path = Path(request.project_path)

    if not project_path.exists():
        raise HTTPException(status_code=400, detail=f"项目路径不存在: {request.project_path}")

    if not project_path.is_dir():
        raise HTTPException(status_code=400, detail=f"项目路径不是目录: {request.project_path}")

    logger.info("开始扫描项目: %s (DB: %s)", request.project_path, _DB_PATH)

    # 1. 扫描项目
    try:
        context = scan_project(str(project_path))
        logger.info("扫描完成: tech_stack=%s, architecture=%s, knowledge_items=%d",
                     context.tech_stack, context.architecture,
                     len(_extract_knowledge_from_context(context)))
    except Exception as e:
        logger.exception("扫描项目失败: %s", e)
        raise HTTPException(status_code=500, detail="扫描项目失败: {}".format(str(e)))

    # 2. 保存到数据库（使用同步 sqlite3 作为后备，避免 async session 问题）
    save_ok = False
    index_ok = False

    try:
        await _save_project_context(db, context)
        save_ok = True
        logger.info("项目快照已保存 (async)")
    except Exception as e:
        logger.warning("async 保存快照失败，尝试同步方式: %s", e)

    if not save_ok:
        # 同步后备
        try:
            _conn = _sqlite3.connect(_DB_PATH, check_same_thread=False)
            _snapshot_id = str(uuid.uuid4())
            _version = datetime.now().strftime("%Y%m%d%H%M%S")
            _content = json.dumps(_context_to_dict(context), ensure_ascii=False)
            _conn.execute(
                "INSERT INTO project_context_snapshot (id, project_path, snapshot_content, version, created_at) VALUES (?, ?, ?, ?, ?)",
                (_snapshot_id, context.project_path, _content, _version, datetime.now(timezone.utc).isoformat())
            )
            _conn.commit()
            _conn.close()
            save_ok = True
            logger.info("项目快照已保存 (sync fallback)")
        except Exception as e2:
            logger.error("同步保存快照也失败: %s", e2)

    try:
        await _index_project_knowledge(db, context)
        index_ok = True
        logger.info("项目知识已索引 (async)")
    except Exception as e:
        logger.warning("async 索引知识失败，尝试同步方式: %s", e)

    if not index_ok:
        # 同步后备
        try:
            _conn = _sqlite3.connect(_DB_PATH, check_same_thread=False)
            _knowledge_items = _extract_knowledge_from_context(context)
            _indexed = []
            for item in _knowledge_items:
                _kid = str(uuid.uuid4())
                _conn.execute(
                    "INSERT INTO project_knowledge (id, project_path, category, title, content, file_references, relevance_tags, chunk_index, total_chunks, trust_score, use_count, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, 5, 0, ?)",
                    (_kid, context.project_path, item['category'], item['title'], item['content'],
                     json.dumps(item.get('file_references', []), ensure_ascii=False),
                     json.dumps(item.get('relevance_tags', []), ensure_ascii=False),
                     datetime.now(timezone.utc).isoformat())
                )
                _indexed.append({
                    'id': _kid, 'title': item['title'], 'content': item['content'],
                    'category': item['category'],
                    'file_references': item.get('file_references', []),
                    'relevance_tags': item.get('relevance_tags', []),
                    'valid_until': None, 'trust_score': 5,
                })
            _conn.commit()
            _conn.close()
            # 构建内存索引
            retriever = get_retriever()
            retriever.build_index(context.project_path, _indexed)
            index_ok = True
            logger.info("项目知识已索引 (sync fallback, %d items)", len(_indexed))
        except Exception as e2:
            logger.error("同步索引知识也失败: %s", e2)

    # 3. 验证数据已写入
    try:
        _conn = _sqlite3.connect(_DB_PATH, check_same_thread=False)
        _snap_cnt = _conn.execute("SELECT COUNT(*) FROM project_context_snapshot").fetchone()[0]
        _know_cnt = _conn.execute("SELECT COUNT(*) FROM project_knowledge").fetchone()[0]
        _conn.close()
        logger.info("数据库验证: snapshots=%d, knowledge=%d, save_ok=%s, index_ok=%s",
                     _snap_cnt, _know_cnt, save_ok, index_ok)
    except Exception as e:
        logger.error("数据库验证失败: %s", e)

    # 4. 重新加载检索器索引（确保 Agent 能获取最新项目）
    try:
        retriever = get_retriever()
        retriever.load_from_db()
        logger.info("检索器索引已重新加载")
    except Exception as e:
        logger.warning("重新加载检索器索引失败: %s", e)

    return ProjectContextResponse(**_context_to_dict(context))


async def _save_project_context(db: AsyncSession, context: ProjectContext):
    """保存项目上下文快照到数据库"""
    try:
        snapshot_id = str(uuid.uuid4())
        version = datetime.now().strftime("%Y%m%d%H%M%S")

        snapshot = ProjectContextSnapshot(
            id=snapshot_id,
            project_path=context.project_path,
            snapshot_content=json.dumps(_context_to_dict(context), ensure_ascii=False),
            version=version,
        )
        db.add(snapshot)
        await db.commit()
    except Exception as e:
        logger.error("Failed to save project context snapshot: %s", e)
        # Don't re-raise — snapshot failure shouldn't fail the scan


async def _index_project_knowledge(db: AsyncSession, context: ProjectContext):
    """将项目上下文索引到知识库"""
    try:
        knowledge_items = _extract_knowledge_from_context(context)
        indexed_items = []

        for item in knowledge_items:
            knowledge_id = str(uuid.uuid4())
            knowledge = ProjectKnowledge(
                id=knowledge_id,
                project_path=context.project_path,
                category=item['category'],
                title=item['title'],
                content=item['content'],
                file_references=item.get('file_references', []),
                relevance_tags=item.get('relevance_tags', []),
            )
            db.add(knowledge)
            indexed_items.append({
                'id': knowledge_id,
                'title': item['title'],
                'content': item['content'],
                'category': item['category'],
                'file_references': item.get('file_references', []),
                'relevance_tags': item.get('relevance_tags', []),
                'valid_until': None,
                'trust_score': 5,
            })

        await db.commit()

        retriever = get_retriever()
        retriever.build_index(context.project_path, indexed_items)
        logger.info("Indexed %d knowledge items for %s", len(indexed_items), context.project_path)
    except Exception as e:
        logger.error("Failed to index project knowledge: %s", e)
        # Don't re-raise — indexing failure shouldn't fail the scan


def _extract_knowledge_from_context(context: ProjectContext) -> List[dict]:
    """从项目上下文提取知识项 — 生成丰富的知识库内容"""
    knowledge_items = []

    # 1. 项目基本信息
    info_parts = [f"项目名称: {context.project_name}"]
    if context.project_description:
        info_parts.append(f"项目描述: {context.project_description}")
    info_parts.append(f"项目路径: {context.project_path}")
    if context.runtime_versions:
        versions = ', '.join(f"{k}={v}" for k, v in context.runtime_versions.items())
        info_parts.append(f"运行时版本: {versions}")
    knowledge_items.append({
        'category': 'project_info',
        'title': f"项目: {context.project_name}",
        'content': "\n".join(info_parts),
        'file_references': [],
        'relevance_tags': [context.project_name, 'project', 'info'],
    })

    # 2. 技术栈
    if context.tech_stack:
        content_parts = [f"技术栈: {', '.join(context.tech_stack)}"]
        content_parts.append(f"架构: {context.architecture}")
        if context.runtime_versions:
            versions = ', '.join(f"{k}={v}" for k, v in context.runtime_versions.items())
            content_parts.append(f"运行时: {versions}")
        knowledge_items.append({
            'category': 'tech_stack',
            'title': f"技术栈: {', '.join(context.tech_stack)}",
            'content': "\n".join(content_parts),
            'file_references': _find_tech_stack_files(context),
            'relevance_tags': context.tech_stack + [context.architecture],
        })

    # 3. 架构与目录
    arch_parts = [f"架构: {context.architecture}"]
    if context.source_dirs:
        arch_parts.append(f"源码目录: {', '.join(context.source_dirs)}")
    if context.test_dirs:
        arch_parts.append(f"测试目录: {', '.join(context.test_dirs)}")
    if context.entry_points:
        arch_parts.append(f"入口文件: {', '.join(context.entry_points[:10])}")
    knowledge_items.append({
        'category': 'architecture',
        'title': f"架构: {context.architecture}",
        'content': "\n".join(arch_parts),
        'file_references': [],
        'relevance_tags': [context.architecture, 'architecture', 'structure'],
    })

    # 4. 目录树
    if context.directory_tree:
        knowledge_items.append({
            'category': 'directory',
            'title': "目录结构",
            'content': f"项目目录结构:\n{context.directory_tree}",
            'file_references': [],
            'relevance_tags': ['directory', 'structure', 'tree'],
        })

    # 5. 全量依赖
    if context.all_dependencies:
        # 分块存储，每块 30 个依赖
        deps = context.all_dependencies
        for i in range(0, len(deps), 30):
            chunk = deps[i:i+30]
            chunk_idx = i // 30
            knowledge_items.append({
                'category': 'dependency',
                'title': f"依赖 ({len(deps)} 个) [{chunk_idx+1}]",
                'content': "项目依赖: " + ", ".join(chunk),
                'file_references': _find_dependency_files(context),
                'relevance_tags': context.tech_stack + ['dependency'],
            })

    # 6. API 路由
    if context.api_routes:
        route_lines = []
        for r in context.api_routes:
            route_lines.append(f"{r['method']} {r['path']} -> {r['handler']} ({r['file']})")
        knowledge_items.append({
            'category': 'api_routes',
            'title': f"API 路由 ({len(context.api_routes)} 条)",
            'content': "API 路由列表:\n" + "\n".join(route_lines),
            'file_references': list(set(r['file'] for r in context.api_routes)),
            'relevance_tags': ['api', 'route', 'endpoint', 'http'],
        })

    # 7. 数据库模型
    if context.db_models:
        model_lines = []
        for m in context.db_models:
            fields_str = ', '.join(m['fields'][:10])
            model_lines.append(f"{m['name']} (表: {m['table']}) 字段: [{fields_str}] ({m['file']})")
        knowledge_items.append({
            'category': 'db_models',
            'title': f"数据模型 ({len(context.db_models)} 个)",
            'content': "数据库模型:\n" + "\n".join(model_lines),
            'file_references': list(set(m['file'] for m in context.db_models)),
            'relevance_tags': ['database', 'model', 'orm', 'table'],
        })

    # 8. 代码符号
    if context.code_symbols:
        symbol_lines = []
        for s in context.code_symbols:
            if s['type'] == 'class':
                methods = ', '.join(s.get('methods', [])[:5])
                symbol_lines.append(f"class {s['name']} [{methods}] ({s['file']})")
            else:
                args = ', '.join(s.get('args', [])[:3])
                symbol_lines.append(f"def {s['name']}({args}) ({s['file']})")
        knowledge_items.append({
            'category': 'code_symbols',
            'title': f"代码结构 ({len(context.code_symbols)} 个符号)",
            'content': "代码符号:\n" + "\n".join(symbol_lines[:50]),
            'file_references': list(set(s['file'] for s in context.code_symbols))[:10],
            'relevance_tags': ['code', 'class', 'function', 'symbol'],
        })

    # 9. 编码规范
    if context.coding_conventions:
        convention_texts = [f"{k}: {v}" for k, v in context.coding_conventions.items()]
        knowledge_items.append({
            'category': 'convention',
            'title': "编码规范",
            'content': "编码规范: " + "; ".join(convention_texts),
            'file_references': list(context.config_files.keys()),
            'relevance_tags': list(context.coding_conventions.keys()),
        })

    # 10. 构建命令 + CI/CD
    build_parts = []
    if context.build_commands:
        cmd_texts = [f"{k}: {v}" for k, v in context.build_commands.items()]
        build_parts.append("构建命令: " + "; ".join(cmd_texts))
    if context.ci_cd_config:
        ci_texts = [f"{k}: {v}" for k, v in context.ci_cd_config.items()]
        build_parts.append("CI/CD: " + "; ".join(ci_texts))
    if build_parts:
        knowledge_items.append({
            'category': 'build',
            'title': "构建与部署",
            'content': "\n".join(build_parts),
            'file_references': [],
            'relevance_tags': ['build', 'command', 'ci', 'deploy'],
        })

    # 11. 环境变量
    if context.env_variables:
        knowledge_items.append({
            'category': 'env',
            'title': f"环境变量 ({len(context.env_variables)} 个)",
            'content': "项目使用的环境变量: " + ", ".join(context.env_variables),
            'file_references': [],
            'relevance_tags': ['env', 'environment', 'config'],
        })

    return knowledge_items


def _find_tech_stack_files(context: ProjectContext) -> List[str]:
    """查找技术栈相关的配置文件"""
    files = []
    stack_to_file = {
        'node': 'package.json',
        'python': 'requirements.txt',
        'rust': 'Cargo.toml',
        'typescript': 'tsconfig.json',
        'vue': 'package.json',
        'react': 'package.json',
    }
    for stack in context.tech_stack:
        if stack in stack_to_file:
            files.append(stack_to_file[stack])
    return list(set(files))


def _find_dependency_files(context: ProjectContext) -> List[str]:
    """查找依赖相关的文件"""
    files = []
    if 'node' in context.tech_stack:
        files.extend(['package.json', 'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml'])
    if 'python' in context.tech_stack:
        files.extend(['requirements.txt', 'pyproject.toml', 'Pipfile'])
    return [f for f in files if Path(context.project_path).joinpath(f).exists()]


@knowledge_router.get("/{project_path:path}", response_model=KnowledgeListResponse)
async def get_project_knowledge(
    project_path: str,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    获取项目的知识库内容

    Args:
        project_path: 项目路径
        category: 可选的类别过滤（tech_stack, architecture, convention, dependency, ci_cd）

    Returns:
        知识项列表和总数
    """
    query = select(ProjectKnowledge).where(ProjectKnowledge.project_path == project_path)

    if category:
        query = query.where(ProjectKnowledge.category == category)

    query = query.order_by(ProjectKnowledge.created_at.desc())

    result = await db.execute(query)
    knowledge_list = result.scalars().all()

    return KnowledgeListResponse(
        items=[_knowledge_to_dict(k) for k in knowledge_list],
        total=len(knowledge_list)
    )


@knowledge_router.post("/retrieve", response_model=List[RetrievedChunkResponse])
async def retrieve_knowledge(
    project_path: str,
    query: str,
    category: Optional[str] = None,
    top_k: int = 5,
):
    """
    检索相关知识

    Args:
        project_path: 项目路径
        query: 自然语言查询
        category: 可选的类别过滤
        top_k: 返回结果数量

    Returns:
        检索结果列表
    """
    retriever = get_retriever()

    chunks = retriever.retrieve(
        project_path=project_path,
        query=query,
        category=category,
        top_k=top_k
    )

    return [
        RetrievedChunkResponse(
            id=chunk.id,
            title=chunk.title,
            content=chunk.content,
            category=chunk.category,
            relevance_score=chunk.relevance_score,
            file_references=chunk.file_references,
            relevance_tags=chunk.relevance_tags,
        )
        for chunk in chunks
    ]


@knowledge_router.post("/add", response_model=dict)
async def add_knowledge(
    request: AddKnowledgeRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    手动添加知识到项目知识库

    Args:
        request: 知识项信息

    Returns:
        添加的知识项
    """
    knowledge_id = str(uuid.uuid4())

    valid_until_dt = None
    if request.valid_until:
        try:
            valid_until_dt = datetime.fromisoformat(request.valid_until)
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="valid_until 格式无效，需 ISO 格式")

    knowledge = ProjectKnowledge(
        id=knowledge_id,
        project_path=request.project_path,
        category=request.category,
        title=request.title,
        content=request.content,
        file_references=request.file_references,
        relevance_tags=request.tags,
        valid_until=valid_until_dt,
        trust_score=request.trust_score,
    )

    db.add(knowledge)
    await db.commit()
    await db.refresh(knowledge)

    retriever = get_retriever()
    if request.project_path in retriever.corpus:
        retriever.corpus[request.project_path].append({
            'id': knowledge_id,
            'title': request.title,
            'content': request.content,
            'category': request.category,
            'file_references': request.file_references,
            'relevance_tags': request.tags,
            'valid_until': valid_until_dt.isoformat() if valid_until_dt else None,
            'trust_score': request.trust_score,
        })
        retriever.build_index(request.project_path, retriever.corpus[request.project_path])

    return {'id': knowledge_id, 'message': '知识添加成功'}


@knowledge_router.post("/inject", response_model=InjectionResultResponse)
async def inject_context(
    request: InjectContextRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    为 Agent 注入上下文

    根据 Agent 类型和任务描述，从知识库检索相关信息并生成注入上下文。

    Args:
        request: 注入请求信息

    Returns:
        注入结果
    """
    retriever = get_retriever()
    injector = create_context_injector(retriever)

    result = injector.inject_for_agent(
        agent_type=request.agent_type,
        project_path=request.project_path,
        task_description=request.task_description
    )

    log_id = str(uuid.uuid4())
    injection_log = ContextInjectionLog(
        id=log_id,
        project_path=request.project_path,
        agent_type=request.agent_type,
        task_description=request.task_description,
        injected_knowledge_ids=[item['id'] for item in result.retrieved_knowledge],
        confidence=int(result.confidence * 100),
    )
    db.add(injection_log)
    await db.commit()

    return InjectionResultResponse(**result.to_dict())


@knowledge_router.post("/upload", response_model=dict)
async def upload_document(
    request: UploadDocumentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    上传文档到知识库（自动分块）

    将文档内容按语义边界切分为多个知识块，并存入数据库。
    可选生成嵌入向量以支持向量检索。
    """
    # Detect language for chunking
    ext = Path(request.filename).suffix.lower()
    lang_map = {
        '.py': 'python', '.js': 'javascript', '.ts': 'typescript',
        '.vue': 'vue', '.jsx': 'javascript', '.tsx': 'typescript',
        '.java': 'java', '.go': 'go', '.rs': 'rust', '.rb': 'ruby',
        '.php': 'php', '.c': 'c', '.cpp': 'cpp', '.cs': 'csharp',
    }
    language = lang_map.get(ext, '')

    if language:
        chunks = chunk_code(request.content, language=language, max_chunk_size=request.max_chunk_size)
    else:
        chunks = chunk_text(request.content, max_chunk_size=request.max_chunk_size)

    if not chunks:
        raise HTTPException(status_code=400, detail="文档内容为空")

    # Optionally generate embeddings
    embeddings = []
    if request.generate_embeddings and request.embedding_service_id:
        svc_result = await db.execute(select(ModelService).where(ModelService.id == request.embedding_service_id))
        svc = svc_result.scalar_one_or_none()
        if svc:
            chunk_texts = [c.content for c in chunks]
            embeddings = await get_embeddings_batch(
                chunk_texts,
                base_url=svc.base_url,
                api_key=svc.api_key or "",
                model=svc.default_model or "",
                service_type=svc.service_type,
            )

    created_ids = []
    for i, chunk in enumerate(chunks):
        knowledge_id = str(uuid.uuid4())
        embedding_json = json.dumps(embeddings[i]) if i < len(embeddings) and embeddings[i] else None

        knowledge = ProjectKnowledge(
            id=knowledge_id,
            project_path=request.project_path,
            category=request.category,
            title=f"{request.filename} (chunk {i + 1}/{len(chunks)})",
            content=chunk.content,
            file_references=[request.filename],
            relevance_tags=request.tags,
            chunk_index=i,
            total_chunks=len(chunks),
            embedding=embedding_json,
        )
        db.add(knowledge)
        created_ids.append(knowledge_id)

    await db.commit()

    # Update retriever index
    retriever = get_retriever()
    existing = retriever.corpus.get(request.project_path, [])
    for i, chunk in enumerate(chunks):
        existing.append({
            'id': created_ids[i],
            'title': f"{request.filename} (chunk {i + 1}/{len(chunks)})",
            'content': chunk.content,
            'category': request.category,
            'file_references': [request.filename],
            'relevance_tags': request.tags,
            'embedding': json.dumps(embeddings[i]) if i < len(embeddings) and embeddings[i] else None,
            'valid_until': None,
            'trust_score': 5,
        })
    retriever.build_index(request.project_path, existing)

    return {
        'filename': request.filename,
        'chunks_created': len(chunks),
        'embeddings_generated': len([e for e in embeddings if e]),
        'knowledge_ids': created_ids,
    }


@knowledge_router.post("/retrieve-hybrid", response_model=List[RetrievedChunkResponse])
async def retrieve_knowledge_hybrid(
    request: HybridRetrieveRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    混合检索：BM25 关键词匹配 + 嵌入向量相似度

    需要指定 embedding_service_id 以启用向量检索部分。
    """
    retriever = get_retriever()

    query_embedding = []
    if request.embedding_service_id:
        svc_result = await db.execute(select(ModelService).where(ModelService.id == request.embedding_service_id))
        svc = svc_result.scalar_one_or_none()
        if svc:
            query_embedding = await get_embedding(
                request.query,
                base_url=svc.base_url,
                api_key=svc.api_key or "",
                model=svc.default_model or "",
                service_type=svc.service_type,
            )

    if query_embedding:
        chunks = await retriever.retrieve_hybrid(
            project_path=request.project_path,
            query=request.query,
            query_embedding=query_embedding,
            category=request.category,
            top_k=request.top_k,
            bm25_weight=request.bm25_weight,
            embedding_weight=request.embedding_weight,
        )
    else:
        # Fallback to BM25 only
        chunks = retriever.retrieve(
            project_path=request.project_path,
            query=request.query,
            category=request.category,
            top_k=request.top_k,
        )

    return [
        RetrievedChunkResponse(
            id=chunk.id,
            title=chunk.title,
            content=chunk.content,
            category=chunk.category,
            relevance_score=chunk.relevance_score,
            file_references=chunk.file_references,
            relevance_tags=chunk.relevance_tags,
        )
        for chunk in chunks
    ]


@knowledge_router.post("/generate-embeddings", response_model=dict)
async def generate_embeddings(
    request: GenerateEmbeddingsRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    为项目的现有知识项生成嵌入向量

    遍历项目的所有知识条目，为没有嵌入向量的条目生成向量。
    """
    if not request.embedding_service_id:
        raise HTTPException(status_code=400, detail="需要指定 embedding_service_id")

    svc_result = await db.execute(select(ModelService).where(ModelService.id == request.embedding_service_id))
    svc = svc_result.scalar_one_or_none()
    if not svc:
        raise HTTPException(status_code=404, detail="嵌入服务不存在")

    result = await db.execute(
        select(ProjectKnowledge)
        .where(ProjectKnowledge.project_path == request.project_path)
        .where(ProjectKnowledge.embedding.is_(None))
    )
    knowledge_items = result.scalars().all()

    if not knowledge_items:
        return {'updated': 0, 'message': '所有知识项已有嵌入向量'}

    texts = [k.content for k in knowledge_items]
    embeddings = await get_embeddings_batch(
        texts,
        base_url=svc.base_url,
        api_key=svc.api_key or "",
        model=svc.default_model or "",
        service_type=svc.service_type,
    )

    updated = 0
    for k, emb in zip(knowledge_items, embeddings):
        if emb:
            k.embedding = json.dumps(emb)
            updated += 1

    await db.commit()

    # Update retriever index
    retriever = get_retriever()
    if request.project_path in retriever.corpus:
        for item in retriever.corpus[request.project_path]:
            if not item.get('embedding'):
                # Find matching knowledge item
                for k in knowledge_items:
                    if k.id == item.get('id'):
                        item['embedding'] = k.embedding
                        break
        retriever.build_index(request.project_path, retriever.corpus[request.project_path])

    return {'updated': updated, 'total': len(knowledge_items)}


@knowledge_router.delete("/{knowledge_id}")
async def delete_knowledge(
    knowledge_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    删除知识项

    Args:
        knowledge_id: 知识项 ID

    Returns:
        删除结果
    """
    result = await db.execute(
        select(ProjectKnowledge).where(ProjectKnowledge.id == knowledge_id)
    )
    knowledge = result.scalar_one_or_none()

    if not knowledge:
        raise HTTPException(status_code=404, detail="知识项不存在")

    project_path = knowledge.project_path
    await db.delete(knowledge)
    await db.commit()

    return {"message": "删除成功"}


class UpdateKnowledgeRequest(BaseModel):
    valid_until: Optional[str] = Field(None, description="过期时间 ISO 格式")
    trust_score: Optional[int] = Field(None, ge=1, le=10, description="可信度评分 1-10")
    title: Optional[str] = None
    content: Optional[str] = None


@knowledge_router.put("/{knowledge_id}")
async def update_knowledge(
    knowledge_id: str,
    request: UpdateKnowledgeRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    更新知识项（支持更新过期时间和可信度评分）
    """
    result = await db.execute(
        select(ProjectKnowledge).where(ProjectKnowledge.id == knowledge_id)
    )
    knowledge = result.scalar_one_or_none()

    if not knowledge:
        raise HTTPException(status_code=404, detail="知识项不存在")

    if request.title is not None:
        knowledge.title = request.title
    if request.content is not None:
        knowledge.content = request.content
    if request.trust_score is not None:
        knowledge.trust_score = request.trust_score
    if request.valid_until is not None:
        if request.valid_until == "":
            knowledge.valid_until = None
        else:
            try:
                knowledge.valid_until = datetime.fromisoformat(request.valid_until)
            except (ValueError, TypeError):
                raise HTTPException(status_code=400, detail="valid_until 格式无效")

    await db.commit()

    # Update retriever corpus
    retriever = get_retriever()
    if knowledge.project_path in retriever.corpus:
        for item in retriever.corpus[knowledge.project_path]:
            if item.get('id') == knowledge_id:
                item['valid_until'] = knowledge.valid_until.isoformat() if knowledge.valid_until else None
                item['trust_score'] = knowledge.trust_score
                break
        retriever.build_index(knowledge.project_path, retriever.corpus[knowledge.project_path])

    return {"message": "更新成功", **_knowledge_to_dict(knowledge)}


@knowledge_router.get("/health/{project_path:path}")
async def knowledge_health(
    project_path: str,
    db: AsyncSession = Depends(get_db)
):
    """
    知识库健康检查：统计过期、即将过期、低可信度条目

    Returns:
        健康统计 + 过期/低可信度条目详情
    """
    retriever = get_retriever()

    # Ensure index is built for this project
    if project_path not in retriever.corpus:
        result = await db.execute(
            select(ProjectKnowledge).where(ProjectKnowledge.project_path == project_path)
        )
        items = result.scalars().all()
        if items:
            retriever.build_index(project_path, [
                {
                    'id': k.id, 'title': k.title, 'content': k.content,
                    'category': k.category, 'file_references': k.file_references or [],
                    'relevance_tags': k.relevance_tags or [],
                    'valid_until': k.valid_until.isoformat() if k.valid_until else None,
                    'trust_score': k.trust_score,
                }
                for k in items
            ])

    stats = retriever.get_health_stats(project_path)

    # Get expired items
    now = datetime.now(timezone.utc)
    expired_query = (
        select(ProjectKnowledge)
        .where(ProjectKnowledge.project_path == project_path)
        .where(ProjectKnowledge.valid_until.isnot(None))
        .where(ProjectKnowledge.valid_until < now)
        .limit(20)
    )
    expired_result = await db.execute(expired_query)
    expired_items = [
        {'id': k.id, 'title': k.title, 'valid_until': k.valid_until.isoformat(), 'trust_score': k.trust_score}
        for k in expired_result.scalars().all()
    ]

    # Get low-trust items
    low_trust_query = (
        select(ProjectKnowledge)
        .where(ProjectKnowledge.project_path == project_path)
        .where(ProjectKnowledge.trust_score < 4)
        .limit(20)
    )
    low_trust_result = await db.execute(low_trust_query)
    low_trust_items = [
        {'id': k.id, 'title': k.title, 'trust_score': k.trust_score, 'category': k.category}
        for k in low_trust_result.scalars().all()
    ]

    return {
        "project_path": project_path,
        "stats": stats,
        "expired_items": expired_items,
        "low_trust_items": low_trust_items,
        "recommendations": _generate_health_recommendations(stats),
    }


def _generate_health_recommendations(stats: dict) -> List[str]:
    """根据健康统计生成维护建议"""
    recs = []
    if stats.get("expired", 0) > 0:
        recs.append(f"有 {stats['expired']} 条知识已过期，建议删除或更新")
    if stats.get("stale", 0) > 0:
        recs.append(f"有 {stats['stale']} 条知识即将过期（7天内），建议提前更新")
    if stats.get("low_trust", 0) > 0:
        recs.append(f"有 {stats['low_trust']} 条低可信度知识（trust_score < 4），建议验证后提升或删除")
    if stats.get("total", 0) == 0:
        recs.append("知识库为空，建议扫描项目或上传文档")
    if not recs:
        recs.append("知识库状态良好")
    return recs


@knowledge_router.get("/logs/{project_path:path}")
async def get_injection_logs(
    project_path: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db)
):
    """
    获取上下文注入日志

    Args:
        project_path: 项目路径
        limit: 返回数量限制

    Returns:
        注入日志列表
    """
    query = (
        select(ContextInjectionLog)
        .where(ContextInjectionLog.project_path == project_path)
        .order_by(ContextInjectionLog.created_at.desc())
        .limit(limit)
    )

    result = await db.execute(query)
    logs = result.scalars().all()

    return {
        'logs': [
            {
                'id': log.id,
                'agent_type': log.agent_type,
                'task_description': log.task_description,
                'injected_knowledge_ids': log.injected_knowledge_ids,
                'confidence': log.confidence,
                'created_at': log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
        'total': len(logs)
    }


class FetchUrlRequest(BaseModel):
    url: str


@knowledge_router.post("/fetch-url")
async def fetch_url_content(body: FetchUrlRequest):
    """
    抓取网页内容

    Args:
        body: 包含 url 的请求体

    Returns:
        抓取到的网页内容
    """
    from app.agents.base import fetch_url_content

    try:
        content = await fetch_url_content(body.url, max_chars=5000)
        if not content:
            raise HTTPException(status_code=400, detail="无法抓取该链接的内容")
        return {
            "url": body.url,
            "content": content,
            "length": len(content),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"抓取失败: {str(e)}")


class FetchAndStoreRequest(BaseModel):
    url: str
    project_path: str = ""
    category: str = "web"


@knowledge_router.post("/fetch-and-store")
async def fetch_and_store_knowledge(body: FetchAndStoreRequest, db: AsyncSession = Depends(get_db)):
    """
    抓取网页内容并自动存储到知识库

    Args:
        body: 包含 url、project_path 和 category 的请求体

    Returns:
        抓取和存储结果
    """
    from app.agents.base import fetch_url_content
    import sqlite3
    from app.database import _DB_PATH

    try:
        content = await fetch_url_content(body.url, max_chars=10000)
        if not content:
            raise HTTPException(status_code=400, detail="无法抓取该链接的内容")

        # 确定项目路径
        project_path = body.project_path
        if not project_path:
            try:
                conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
                ).fetchone()
                conn.close()
                if row:
                    project_path = row['project_path']
            except Exception:
                pass

        if not project_path:
            import os
            project_path = os.getcwd()

        # 存储到跨会话记忆
        from app.memory import MemoryService
        service = MemoryService(db)
        knowledge = await service.store_cross_session_knowledge(
            project_path=project_path,
            knowledge_type="link",
            content=f"来源: {body.url}\n\n{content}",
        )

        await db.commit()

        return {
            "status": "ok",
            "url": body.url,
            "content_length": len(content),
            "knowledge_id": knowledge.id,
            "message": "网页内容已抓取并存储到知识库",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")
