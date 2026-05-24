"""
上下文注入器：在 Agent 被激活时，自动从知识库注入相关上下文

负责根据 agent_type 和 task_description 检索相关知识，
并将其格式化为可追加到 Agent system prompt 的文本。
"""
import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Optional, Dict
from pathlib import Path


@dataclass
class InjectionResult:
    """上下文注入结果"""
    system_prompt_addition: str
    retrieved_knowledge: List[Dict]
    confidence: float
    injected_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'system_prompt_addition': self.system_prompt_addition,
            'retrieved_knowledge': self.retrieved_knowledge,
            'confidence': self.confidence,
            'injected_at': self.injected_at.isoformat() if self.injected_at else None,
        }


class ContextInjector:
    """
    上下文注入器

    根据 Agent 类型和任务描述，从知识库中检索相关信息并生成注入上下文。
    """

    AGENT_TYPE_TAGS: Dict[str, List[str]] = {
        'llm': ['api', 'llm', 'chat', 'conversation', 'model', 'prompt'],
        'code': ['code', 'programming', 'development', 'syntax', 'refactor'],
        'frontend': ['frontend', 'ui', 'css', 'html', 'react', 'vue', 'component', 'template'],
        'backend': ['backend', 'api', 'server', 'database', 'endpoint', 'route'],
        'devops': ['docker', 'deployment', 'ci/cd', 'pipeline', 'kubernetes', 'infrastructure'],
        'database': ['database', 'sql', 'query', 'schema', 'migration', 'model'],
        'test': ['test', 'testing', 'unit', 'integration', 'e2e', 'coverage'],
        'search': ['search', 'query', 'index', 'retrieval', 'information'],
        'orchestrator': ['orchestration', 'workflow', 'task', 'coordination', 'planning'],
        'preview': ['preview', 'browser', 'render', 'display', 'ui'],
        'deploy': ['deploy', 'deployment', 'release', 'production', 'hosting'],
    }

    CATEGORY_PRIORITY: Dict[str, int] = {
        'tech_stack': 1,
        'architecture': 2,
        'convention': 3,
        'dependency': 4,
        'ci_cd': 5,
    }

    def __init__(self, retriever):
        """
        初始化上下文注入器

        Args:
            retriever: KnowledgeRetriever 实例
        """
        self.retriever = retriever
        self.injection_templates: Dict[str, str] = self._load_injection_templates()

    def _load_injection_templates(self) -> Dict[str, str]:
        """加载注入模板"""
        return {
            'default': """## 项目上下文信息
{knowledge_content}

## 使用说明
以上是当前项目的相关上下文信息，请结合这些信息回答用户的问题。
如果涉及代码编写，请遵循项目中的编码规范。
""",
            'code': """## 项目代码上下文
{knowledge_content}

## 代码规范
请严格遵循项目的编码规范进行开发。
{convention_hints}
""",
            'devops': """## 部署与运维上下文
{knowledge_content}

## 注意事项
请参考现有的 CI/CD 配置进行部署操作。
""",
            'frontend': """## 前端项目上下文
{knowledge_content}

## 前端规范
请遵循项目的前端编码规范，使用项目配置的代码格式化工具。
""",
            'backend': """## 后端项目上下文
{knowledge_content}

## 后端规范
请遵循项目的后端编码规范，注意 API 设计原则。
""",
        }

    def inject_for_agent(
        self,
        agent_type: str,
        project_path: str,
        task_description: str
    ) -> InjectionResult:
        """
        根据 Agent 类型和任务描述注入上下文

        Args:
            agent_type: Agent 类型（如 'code', 'frontend', 'llm' 等）
            project_path: 项目路径
            task_description: 任务描述

        Returns:
            InjectionResult: 注入结果
        """
        knowledge_items = self._retrieve_relevant_knowledge(
            agent_type, project_path, task_description
        )

        if not knowledge_items:
            return InjectionResult(
                system_prompt_addition="",
                retrieved_knowledge=[],
                confidence=0.0
            )

        system_prompt = self._build_system_prompt(agent_type, knowledge_items)

        confidence = self._calculate_confidence(knowledge_items, task_description)

        return InjectionResult(
            system_prompt_addition=system_prompt,
            retrieved_knowledge=knowledge_items,
            confidence=confidence
        )

    def _retrieve_relevant_knowledge(
        self,
        agent_type: str,
        project_path: str,
        task_description: str
    ) -> List[Dict]:
        """从知识库检索相关知识"""
        relevant_tags = self.AGENT_TYPE_TAGS.get(agent_type.lower(), [])

        combined_query = f"{task_description} {' '.join(relevant_tags)}"

        retrieved_chunks = self.retriever.retrieve(
            project_path=project_path,
            query=combined_query,
            category=None,
            top_k=5
        )

        if not retrieved_chunks:
            tag_results = self.retriever.retrieve_by_tags(
                project_path=project_path,
                tags=relevant_tags,
                top_k=5
            )
            retrieved_chunks = tag_results

        knowledge_items = []
        for chunk in retrieved_chunks:
            knowledge_items.append({
                'id': chunk.id,
                'title': chunk.title,
                'content': chunk.content,
                'category': chunk.category,
                'relevance_score': chunk.relevance_score,
                'file_references': chunk.file_references,
                'relevance_tags': chunk.relevance_tags,
            })

        knowledge_items.sort(
            key=lambda x: (
                self.CATEGORY_PRIORITY.get(x['category'], 99),
                -x.get('relevance_score', 0)
            )
        )

        return knowledge_items

    def _build_system_prompt(self, agent_type: str, knowledge_items: List[Dict]) -> str:
        """构建要追加到 system prompt 的文本"""
        if not knowledge_items:
            return ""

        template_key = agent_type.lower() if agent_type.lower() in self.injection_templates else 'default'
        template = self.injection_templates.get(template_key, self.injection_templates['default'])

        knowledge_content = self._format_knowledge_items(knowledge_items)

        convention_hints = self._extract_convention_hints(knowledge_items)

        system_prompt = template.format(
            knowledge_content=knowledge_content,
            convention_hints=convention_hints
        )

        return system_prompt

    def _format_knowledge_items(self, knowledge_items: List[Dict]) -> str:
        """格式化知识项为自然语言文本"""
        formatted_parts = []

        for idx, item in enumerate(knowledge_items, 1):
            part = f"### {idx}. {item.get('title', '未知')}"
            part += f"\n**类别**: {item.get('category', 'unknown')}"

            content = item.get('content', '')
            if len(content) > 500:
                content = content[:500] + "..."

            part += f"\n\n{content}"

            file_refs = item.get('file_references', [])
            if file_refs:
                part += f"\n\n**相关文件**: {', '.join(file_refs[:5])}"

            tags = item.get('relevance_tags', [])
            if tags:
                part += f"\n**标签**: {', '.join(tags)}"

            formatted_parts.append(part)

        return "\n\n".join(formatted_parts)

    def _extract_convention_hints(self, knowledge_items: List[Dict]) -> str:
        """从知识项中提取编码规范提示"""
        conventions = []

        for item in knowledge_items:
            if item.get('category') == 'convention':
                conventions.append(item.get('content', ''))

        if not conventions:
            return "请遵循项目通用的代码规范。"

        return "\n".join(conventions[:2])

    def _calculate_confidence(self, knowledge_items: List[Dict], task_description: str) -> float:
        """
        计算上下文相关性评分

        基于检索到的知识数量和质量计算置信度。
        """
        if not knowledge_items:
            return 0.0

        avg_score = sum(
            item.get('relevance_score', 0) for item in knowledge_items
        ) / len(knowledge_items)

        quantity_score = min(len(knowledge_items) / 3, 1.0)

        confidence = (avg_score * 0.7 + quantity_score * 0.3)

        confidence = min(confidence, 1.0)

        return round(confidence, 2)


def create_context_injector(retriever) -> ContextInjector:
    """创建上下文注入器实例的工厂函数"""
    return ContextInjector(retriever)
