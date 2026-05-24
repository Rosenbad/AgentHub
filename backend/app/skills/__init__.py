"""
Skills 系统：可复用的 Agent 技能管理

Skills 是高于 Tool 的行为模式，通过注入系统提示来引导 Agent 行为。
参考 Claude Code 的 slash commands 设计。
"""
from app.skills.manager import SkillManager, get_skill_manager

__all__ = ["SkillManager", "get_skill_manager"]
