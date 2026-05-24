"""
知识库模块

提供项目扫描、知识存储、知识检索、嵌入向量、文档分块和上下文注入功能。
"""
from app.knowledge.project_scanner import ProjectScanner, ProjectContext, scan_project
from app.knowledge.retriever import KnowledgeRetriever, RetrievedChunk, get_retriever
from app.knowledge.context_injector import ContextInjector, InjectionResult, create_context_injector
from app.knowledge.embedding_service import get_embedding, get_embeddings_batch, cosine_similarity
from app.knowledge.document_chunker import chunk_text, chunk_code, TextChunk

__all__ = [
    'ProjectScanner',
    'ProjectContext',
    'scan_project',
    'KnowledgeRetriever',
    'RetrievedChunk',
    'get_retriever',
    'ContextInjector',
    'InjectionResult',
    'create_context_injector',
    'get_embedding',
    'get_embeddings_batch',
    'cosine_similarity',
    'chunk_text',
    'chunk_code',
    'TextChunk',
]
