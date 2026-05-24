"""
Agent 注册表：管理所有可用的 Agent 类型
"""
from typing import Dict, Type, Optional, List, Set

from app.agents.base import BaseAgent


class AgentRegistry:
    """Agent 注册表，支持自动注册、按类型查找和能力标签匹配"""

    _agents: Dict[str, Type[BaseAgent]] = {}

    @classmethod
    def register(cls, agent_cls: Type[BaseAgent]) -> Type[BaseAgent]:
        """装饰器：注册 Agent 类"""
        agent_type = agent_cls.agent_type()
        cls._agents[agent_type] = agent_cls
        return agent_cls

    @classmethod
    def get(cls, agent_type: str) -> Optional[Type[BaseAgent]]:
        """按类型名称获取 Agent 类"""
        return cls._agents.get(agent_type)

    @classmethod
    def get_or_raise(cls, agent_type: str) -> Type[BaseAgent]:
        """按类型名称获取 Agent 类，不存在则抛异常"""
        agent_cls = cls._agents.get(agent_type)
        if agent_cls is None:
            raise ValueError("未知 Agent 类型: '{}'，可用类型: {}".format(
                agent_type, list(cls._agents.keys())))
        return agent_cls

    @classmethod
    def list_types(cls) -> Dict[str, str]:
        """列出所有已注册的 Agent 类型及描述"""
        result = {}
        for agent_type, agent_cls in cls._agents.items():
            doc = (agent_cls.execute.__doc__ or "").strip().split("\n")[0] if agent_cls.execute.__doc__ else ""
            result[agent_type] = doc or agent_cls.__name__
        return result

    @classmethod
    def list_with_capabilities(cls) -> Dict[str, dict]:
        """列出所有 Agent 类型及其能力标签"""
        result = {}
        for agent_type, agent_cls in cls._agents.items():
            caps = getattr(agent_cls, 'capabilities', [])
            doc = (agent_cls.execute.__doc__ or "").strip().split("\n")[0] if agent_cls.execute.__doc__ else ""
            result[agent_type] = {
                "description": doc or agent_cls.__name__,
                "capabilities": caps,
            }
        return result

    @classmethod
    def find_by_capability(cls, capability: str) -> List[str]:
        """根据能力标签查找匹配的 Agent 类型"""
        matches = []
        for agent_type, agent_cls in cls._agents.items():
            caps = getattr(agent_cls, 'capabilities', [])
            if capability in caps:
                matches.append(agent_type)
        return matches

    @classmethod
    def match_for_task(cls, task_keywords: List[str]) -> List[str]:
        """根据任务关键词匹配最合适的 Agent 类型"""
        scored: Dict[str, int] = {}
        for agent_type, agent_cls in cls._agents.items():
            caps = set(getattr(agent_cls, 'capabilities', []))
            score = sum(1 for kw in task_keywords if kw in caps)
            if score > 0:
                scored[agent_type] = score
        return sorted(scored.keys(), key=lambda t: scored[t], reverse=True)

    @classmethod
    def create(cls, agent_type: str, **kwargs) -> BaseAgent:
        """创建 Agent 实例"""
        agent_cls = cls.get_or_raise(agent_type)
        return agent_cls(**kwargs)
