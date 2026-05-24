"""
技能 → LLM 工具定义转换

将 AgentHub 技能转换为 OpenAI / Anthropic 原生 function calling 格式，
让 LLM 自主选择是否调用技能。
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger("agenthub.skills_tools")

# 工具名前缀，避免与其它工具冲突
_TOOL_PREFIX = "skill_"


def _safe_tool_name(name: str) -> str:
    """将技能名转为合法的工具名（只允许 a-z, 0-9, _）"""
    safe = re.sub(r'[^a-zA-Z0-9_]', '_', name)
    # 不能以数字开头
    if safe and safe[0].isdigit():
        safe = '_' + safe
    return f"{_TOOL_PREFIX}{safe}"


def _extract_parameters(skill: dict) -> dict:
    """从技能中提取工具参数定义"""
    # 优先使用 parameters_schema（如果已配置）
    schema = skill.get("parameters_schema")
    if schema and isinstance(schema, dict) and schema.get("properties"):
        return schema

    # 默认：user_input 参数
    return {
        "type": "object",
        "properties": {
            "user_input": {
                "type": "string",
                "description": "用户的原始输入或需要处理的内容"
            }
        },
        "required": ["user_input"]
    }


def skill_to_openai_tool(skill: dict) -> dict:
    """单个技能 → OpenAI function calling 格式

    Args:
        skill: 技能字典，需包含 name, description 字段

    Returns:
        OpenAI tool 定义 dict
    """
    return {
        "type": "function",
        "function": {
            "name": _safe_tool_name(skill["name"]),
            "description": skill.get("description", "")[:512],
            "parameters": _extract_parameters(skill),
            "strict": False,
        }
    }


def skill_to_anthropic_tool(skill: dict) -> dict:
    """单个技能 → Anthropic tool use 格式

    Args:
        skill: 技能字典，需包含 name, description 字段

    Returns:
        Anthropic tool 定义 dict
    """
    return {
        "name": _safe_tool_name(skill["name"]),
        "description": skill.get("description", "")[:512],
        "input_schema": _extract_parameters(skill),
    }


def skills_to_tools(skills: List[dict], fmt: str = "openai") -> List[dict]:
    """批量将技能列表转为工具定义

    Args:
        skills: 技能字典列表
        fmt: 输出格式，"openai" 或 "anthropic"

    Returns:
        工具定义列表
    """
    if not skills:
        return []
    converter = skill_to_openai_tool if fmt == "openai" else skill_to_anthropic_tool
    tools = []
    for s in skills:
        try:
            tools.append(converter(s))
        except Exception as e:
            logger.warning("Failed to convert skill %s to tool: %s", s.get("name"), e)
    return tools


def build_skill_tool_map(skills: List[dict]) -> Dict[str, dict]:
    """构建工具名 → 技能的映射表，用于执行时查找

    Args:
        skills: 技能字典列表

    Returns:
        {tool_name: skill_dict, ...}
    """
    return {_safe_tool_name(s["name"]): s for s in skills}


def normalize_tool_name(tool_name: str) -> str:
    """从 LLM 返回的工具名反查（去掉前缀）"""
    if tool_name.startswith(_TOOL_PREFIX):
        return tool_name[len(_TOOL_PREFIX):]
    return tool_name


def get_skill_format(adapter_type: str) -> str:
    """根据适配器类型返回对应的工具格式"""
    if adapter_type == "anthropic":
        return "anthropic"
    return "openai"
