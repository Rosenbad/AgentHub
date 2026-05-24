"""
SkillManager：技能发现、匹配、注入管理

核心职责：
1. 加载内置技能和用户自定义技能
2. 根据用户输入自动匹配适用技能
3. 将技能的 system prompt 模板注入到 Agent 上下文
4. 提供技能 CRUD 操作
"""
import re
import uuid
import logging
import sqlite3
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

logger = logging.getLogger("agenthub.skills")

# 全局单例
_skill_manager: Optional["SkillManager"] = None


class SkillMatch:
    """技能匹配结果"""
    def __init__(self, skill_id: str, name: str, display_name: str,
                 prompt_template: str, output_format: Optional[str] = None,
                 parameters: Optional[Dict] = None, priority: int = 0):
        self.skill_id = skill_id
        self.name = name
        self.display_name = display_name
        self.prompt_template = prompt_template
        self.output_format = output_format
        self.parameters = parameters or {}
        self.priority = priority

    def render_prompt(self, **kwargs) -> str:
        import re
        def safe_replace(match):
            key = match.group(1)
            value = kwargs.get(key, match.group(0))
            return str(value)

        # 只替换 {key} 格式的占位符，不替换 {{key}} 格式
        return re.sub(r'\{(\w+)\}', safe_replace, self.prompt_template)

    def to_dict(self) -> dict:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "display_name": self.display_name,
            "output_format": self.output_format,
            "parameters": self.parameters,
            "priority": self.priority,
        }


# ──────────────── 内置技能定义 ────────────────

BUILTIN_SKILLS: List[Dict[str, Any]] = [
    {
        "id": "skill-code-review",
        "name": "code-review",
        "display_name": "代码审查",
        "description": "对代码进行多维度审查，包括安全性、性能、可维护性、最佳实践",
        "category": "code",
        "trigger_keywords": ["审查", "review", "检查代码", "代码质量", "code review", "看看代码"],
        "trigger_patterns": [r"审查.*代码", r"review.*code", r"检查.*代码质量"],
        "agent_types": ["code", "llm"],
        "system_prompt_template": (
            "你正在进行代码审查。请从以下维度逐一分析代码：\n\n"
            "## 审查维度\n"
            "1. **安全性**：SQL注入、XSS、路径遍历、敏感信息泄露\n"
            "2. **性能**：算法复杂度、数据库查询、内存使用、并发问题\n"
            "3. **可维护性**：命名规范、函数职责、代码重复、注释质量\n"
            "4. **最佳实践**：错误处理、边界检查、日志记录、类型安全\n\n"
            "## 输出格式\n"
            "对每个维度给出评分(1-10)和具体问题列表，每个问题包含：\n"
            "- 严重程度：CRITICAL / HIGH / MEDIUM / LOW\n"
            "- 位置：文件名和行号\n"
            "- 问题描述\n"
            "- 修复建议（附代码）\n\n"
            "最后给出总体评分和改进优先级建议。"
        ),
        "output_format": "structured-review",
        "priority": 10,
    },
    {
        "id": "skill-explain-code",
        "name": "explain-code",
        "display_name": "代码解读",
        "description": "深入解读代码逻辑、设计模式、数据流，帮助理解复杂代码",
        "category": "code",
        "trigger_keywords": ["解释", "explain", "解读", "这段代码", "什么意思", "怎么理解"],
        "trigger_patterns": [r"解释.*代码", r"explain.*code", r"这段.*什么意思", r"解读.*逻辑"],
        "agent_types": ["code", "llm"],
        "system_prompt_template": (
            "你正在解读代码。请按以下结构输出：\n\n"
            "## 代码解读\n"
            "1. **功能概述**：这段代码做了什么（一句话总结）\n"
            "2. **执行流程**：按步骤描述代码的执行顺序\n"
            "3. **关键逻辑**：解释核心算法/设计模式/数据转换\n"
            "4. **数据流**：输入 → 处理 → 输出的数据变化\n"
            "5. **依赖关系**：调用了哪些外部函数/模块\n"
            "6. **潜在问题**：可能的 bug、边界情况、改进建议\n\n"
            "使用通俗易懂的语言，必要时用类比帮助理解。"
        ),
        "priority": 8,
    },
    {
        "id": "skill-debug",
        "name": "debug",
        "display_name": "调试排错",
        "description": "分析错误信息、定位 bug 根因、提供修复方案",
        "category": "code",
        "trigger_keywords": ["debug", "调试", "报错", "出错", "bug", "异常", "不工作", "失败"],
        "trigger_patterns": [r"报错.*怎么.*修", r"为什么.*失败", r"debug.*error"],
        "agent_types": ["code", "llm"],
        "system_prompt_template": (
            "你正在调试问题。请按以下流程排查：\n\n"
            "## 调试流程\n"
            "1. **复现问题**：确认错误信息和触发条件\n"
            "2. **定位根因**：从错误信息出发，追踪调用链，找到根本原因\n"
            "3. **分析影响**：这个 bug 影响了哪些功能\n"
            "4. **修复方案**：给出具体的代码修复（完整代码，非片段）\n"
            "5. **预防措施**：如何避免类似问题再次发生\n\n"
            "## 调试原则\n"
            "- 先看错误信息，再看代码\n"
            "- 从表象追踪到根因，不要只修表面\n"
            "- 修复后验证：说明如何测试确认问题已解决"
        ),
        "priority": 9,
    },
    {
        "id": "skill-write-docs",
        "name": "write-docs",
        "display_name": "撰写文档",
        "description": "为代码编写技术文档，包括 API 文档、README、使用指南",
        "category": "writing",
        "trigger_keywords": ["文档", "docs", "readme", "api文档", "使用说明", "write docs"],
        "trigger_patterns": [r"写.*文档", r"生成.*readme", r"编写.*api.*文档"],
        "agent_types": ["code", "content_writer", "llm"],
        "system_prompt_template": (
            "你正在撰写技术文档。请遵循以下标准：\n\n"
            "## 文档结构\n"
            "1. **概述**：项目/模块的一句话描述\n"
            "2. **快速开始**：安装、配置、运行的最简步骤\n"
            "3. **核心概念**：关键术语和架构说明\n"
            "4. **API 参考**：每个接口的参数、返回值、示例\n"
            "5. **使用示例**：常见场景的完整代码示例\n"
            "6. **FAQ**：常见问题和解决方案\n\n"
            "## 写作要求\n"
            "- 代码示例必须完整可运行\n"
            "- 每个参数都要说明类型和含义\n"
            "- 使用 Markdown 格式，便于渲染"
        ),
        "priority": 7,
    },
    {
        "id": "skill-summarize",
        "name": "summarize",
        "display_name": "信息总结",
        "description": "对长文本、搜索结果、对话内容进行结构化总结",
        "category": "analysis",
        "trigger_keywords": ["总结", "summarize", "摘要", "归纳", "概括"],
        "trigger_patterns": [r"总结.*内容", r"概括.*要点", r"summarize.*"],
        "agent_types": ["llm", "summarizer", "research"],
        "system_prompt_template": (
            "你正在总结信息。请按以下结构输出：\n\n"
            "## 总结\n"
            "1. **一句话概括**：核心观点（不超过30字）\n"
            "2. **关键要点**：3-5个最重要的信息点，每个附带支撑数据\n"
            "3. **深层洞察**：从信息中推导出的趋势、规律、因果关系\n"
            "4. **行动建议**：基于总结内容，给出可操作的建议\n\n"
            "## 原则\n"
            "- 忠于原文，不添加原文未提及的信息\n"
            "- 突出重点，删除冗余\n"
            "- 数据引用要精确"
        ),
        "priority": 6,
    },
    {
        "id": "skill-research",
        "name": "research",
        "display_name": "深度研究",
        "description": "对主题进行多源信息收集、交叉验证、深度分析，输出研究报告",
        "category": "analysis",
        "trigger_keywords": ["研究", "research", "调研", "分析报告", "深入分析"],
        "trigger_patterns": [r"研究.*主题", r"调研.*分析", r"深入.*分析"],
        "agent_types": ["research", "llm"],
        "system_prompt_template": (
            "你正在进行深度研究。请遵循以下研究方法论：\n\n"
            "## 研究流程\n"
            "1. **信息收集**：从多个来源搜索信息，确保覆盖面\n"
            "2. **交叉验证**：对比不同来源的信息，识别矛盾和偏见\n"
            "3. **深度分析**：因果分析、趋势分析、对比分析\n"
            "4. **结论提炼**：基于证据得出结论，区分事实和推断\n\n"
            "## 报告结构\n"
            "- 研究背景与目的\n"
            "- 方法论说明\n"
            "- 核心发现（每个附证据）\n"
            "- 深度分析\n"
            "- 结论与建议\n"
            "- 参考来源\n\n"
            "## 原则\n"
            "- 数据来源必须标注\n"
            "- 区分事实陈述和观点判断\n"
            "- 不确定的信息标注'待验证'"
        ),
        "priority": 7,
    },
    {
        "id": "skill-translate",
        "name": "translate",
        "display_name": "专业翻译",
        "description": "高质量多语言翻译，保持专业术语准确性和语言风格一致性",
        "category": "writing",
        "trigger_keywords": ["翻译", "translate", "英译中", "中译英", "日语", "韩语"],
        "trigger_patterns": [r"翻译.*成.*", r"translate.*to.*", r"译成.*"],
        "agent_types": ["translator", "llm"],
        "system_prompt_template": (
            "你正在执行翻译任务。请遵循以下标准：\n\n"
            "## 翻译原则\n"
            "1. **准确性**：忠实传达原文含义，不遗漏不添加\n"
            "2. **流畅性**：译文符合目标语言表达习惯\n"
            "3. **专业性**：行业术语使用目标语言的标准译法\n"
            "4. **风格一致**：保持原文的语气和正式程度\n\n"
            "## 术语处理\n"
            "- 专业术语首次出现时括号标注原文\n"
            "- 广为人知的专有名词保留原文\n"
            "- 无公认译法的新概念提供意译并标注\n\n"
            "只输出翻译结果，不添加解释。"
        ),
        "priority": 5,
    },
    {
        "id": "skill-data-analysis",
        "name": "data-analysis",
        "display_name": "数据分析",
        "description": "对数据进行统计分析、趋势识别、可视化建议",
        "category": "analysis",
        "trigger_keywords": ["分析数据", "数据分析", "data analysis", "统计", "趋势"],
        "trigger_patterns": [r"分析.*数据", r"data.*analysis", r"统计.*分析"],
        "agent_types": ["data_analysis", "llm"],
        "system_prompt_template": (
            "你正在进行数据分析。请按以下结构输出：\n\n"
            "## 分析报告\n"
            "1. **数据概览**：规模、类型、时间跨度、质量评估\n"
            "2. **关键指标**：核心统计量（均值、中位数、极值、分布）\n"
            "3. **趋势分析**：时间趋势、相关性、异常检测\n"
            "4. **关键洞察**：3-5条发现，每条附数据支撑和业务含义\n"
            "5. **可视化建议**：推荐图表类型和展示方式\n"
            "6. **行动建议**：基于数据洞察的可操作建议\n\n"
            "数据引用精确到小数点后2位。"
        ),
        "priority": 6,
    },
    {
        "id": "skill-generate-code",
        "name": "generate-code",
        "display_name": "代码生成",
        "description": "根据需求生成完整、可运行的代码，包含错误处理和使用示例",
        "category": "code",
        "trigger_keywords": ["生成代码", "写代码", "generate code", "实现", "编写"],
        "trigger_patterns": [r"生成.*代码", r"写一个.*程序", r"实现.*功能", r"用.*写"],
        "agent_types": ["code", "llm"],
        "system_prompt_template": (
            "你正在生成代码。请遵循以下标准：\n\n"
            "## 代码质量标准\n"
            "1. **完整可运行**：代码必须完整，不能有占位符或 TODO\n"
            "2. **错误处理**：包含必要的异常处理和边界检查\n"
            "3. **清晰命名**：变量和函数名自解释\n"
            "4. **适当注释**：关键逻辑处添加简短注释\n\n"
            "## 输出格式\n"
            "- 代码块使用正确的语言标记\n"
            "- 代码后附：功能说明、使用方法、依赖说明\n"
            "- 如有多种实现方式，说明选择理由"
        ),
        "priority": 8,
    },
    {
        "id": "skill-refactor",
        "name": "refactor",
        "display_name": "代码重构",
        "description": "优化代码结构、提升可读性和可维护性，保持功能不变",
        "category": "code",
        "trigger_keywords": ["重构", "refactor", "优化代码", "改进代码", "代码优化"],
        "trigger_patterns": [r"重构.*代码", r"refactor.*", r"优化.*代码结构"],
        "agent_types": ["code", "llm"],
        "system_prompt_template": (
            "你正在进行代码重构。请遵循以下原则：\n\n"
            "## 重构原则\n"
            "1. **行为不变**：重构不改变外部行为\n"
            "2. **小步前进**：每次只做一个变更\n"
            "3. **可测试**：重构后代码更易测试\n"
            "4. **消除重复**：DRY 原则\n\n"
            "## 输出格式\n"
            "- 变更前代码 → 变更后代码（diff 格式）\n"
            "- 每个变更说明理由\n"
            "- 重构后验证方式"
        ),
        "priority": 7,
    },
]


class SkillManager:
    """技能管理器：内置 + 数据库自定义"""

    def __init__(self):
        self._builtin_skills: List[Dict[str, Any]] = BUILTIN_SKILLS.copy()
        self._custom_skills: List[Dict[str, Any]] = []

    # ──────────────── 数据库操作 ────────────────

    def _get_db_path(self) -> str:
        from app.database import _DB_PATH
        return _DB_PATH

    def seed_builtin_skills(self):
        """将内置技能同步到数据库（INSERT OR IGNORE）"""
        db_path = self._get_db_path()
        now = datetime.now(timezone.utc).isoformat()
        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            for skill in self._builtin_skills:
                conn.execute(
                    """INSERT OR IGNORE INTO skills
                       (id, name, display_name, description, category,
                        trigger_keywords, trigger_patterns, agent_types,
                        system_prompt_template, output_format, parameters_schema,
                        is_builtin, is_enabled, priority, usage_count, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?, 0, ?)""",
                    (
                        skill["id"], skill["name"], skill["display_name"],
                        skill["description"], skill["category"],
                        _json_dumps(skill.get("trigger_keywords", [])),
                        _json_dumps(skill.get("trigger_patterns", [])),
                        _json_dumps(skill.get("agent_types", [])),
                        skill["system_prompt_template"],
                        skill.get("output_format"),
                        _json_dumps(skill.get("parameters_schema", {})),
                        skill.get("priority", 0),
                        now,
                    )
                )
            conn.commit()
            conn.close()
            logger.info("Seeded %d builtin skills to database", len(self._builtin_skills))
        except Exception as e:
            logger.error("Failed to seed builtin skills: %s", e)

    def load_custom_skills(self):
        """从数据库加载自定义技能"""
        db_path = self._get_db_path()
        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM skills WHERE is_builtin = 0 AND is_enabled = 1"
            ).fetchall()
            self._custom_skills = [_row_to_skill(r) for r in rows]
            conn.close()
            logger.info("Loaded %d custom skills from database", len(self._custom_skills))
        except Exception as e:
            logger.error("Failed to load custom skills: %s", e)
            self._custom_skills = []

    # ──────────────── 查询 ────────────────

    def get_all_skills(self) -> List[Dict[str, Any]]:
        """获取所有技能（内置 + 自定义）"""
        # 内置技能也从数据库读取（可能被用户修改了 is_enabled）
        db_path = self._get_db_path()
        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM skills").fetchall()
            conn.close()
            return [_row_to_skill(r) for r in rows]
        except Exception as e:
            logger.error("Failed to get all skills from DB: %s", e)
            return self._builtin_skills.copy()

    def get_skill_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """根据名称获取技能（统一从数据库读取，保证字段完整）"""
        db_path = self._get_db_path()
        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM skills WHERE name = ?", (name,)
            ).fetchone()
            conn.close()
            if row:
                return _row_to_skill(row)
        except Exception as e:
            logger.error("Failed to get skill by name: %s", e)
        # fallback: 内存内置
        for skill in self._builtin_skills:
            if skill["name"] == name:
                return skill
        return None

    # ──────────────── 匹配 ────────────────

    def match_skills(self, user_input: str, agent_type: str = "") -> List[SkillMatch]:
        """根据用户输入匹配适用技能"""
        all_skills = self.get_all_skills()
        matches = []
        user_lower = user_input.lower()

        for skill in all_skills:
            if not skill.get("is_enabled", True):
                continue

            skill_agent_types = skill.get("agent_types", [])
            if skill_agent_types and agent_type and agent_type not in skill_agent_types:
                continue

            keywords = skill.get("trigger_keywords", [])
            keyword_matched = any(kw.lower() in user_lower for kw in keywords)

            patterns = skill.get("trigger_patterns", [])
            pattern_matched = any(re.search(p, user_lower) for p in patterns)

            if keyword_matched or pattern_matched:
                matches.append(SkillMatch(
                    skill_id=skill["id"],
                    name=skill["name"],
                    display_name=skill["display_name"],
                    prompt_template=skill["system_prompt_template"],
                    output_format=skill.get("output_format"),
                    parameters=skill.get("parameters_schema", {}),
                    priority=skill.get("priority", 0),
                ))

        matches.sort(key=lambda m: m.priority, reverse=True)
        return matches

    def invoke_skill(self, skill_name: str, user_input: str = "", **kwargs) -> Optional[str]:
        """调用指定技能，返回渲染后的系统提示"""
        skill = self.get_skill_by_name(skill_name)
        if not skill:
            return None

        template = skill["system_prompt_template"]
        kwargs.setdefault("user_input", user_input)

        # 使用安全的模板渲染，避免嵌套替换问题
        import re
        def safe_replace(match):
            key = match.group(1)
            value = kwargs.get(key, match.group(0))
            return str(value)

        # 只替换 {key} 格式的占位符，不替换 {{key}} 格式
        rendered = re.sub(r'\{(\w+)\}', safe_replace, template)

        # 自增 usage_count
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.execute("UPDATE skills SET usage_count = usage_count + 1 WHERE name = ?", (skill_name,))
            conn.commit()
            conn.close()
        except Exception:
            pass

        logger.info("调用技能: %s", skill_name)
        return rendered

    # ──────────────── CRUD ────────────────

    def create_skill(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建自定义技能"""
        db_path = self._get_db_path()
        now = datetime.now(timezone.utc).isoformat()
        skill_id = data.get("id") or f"skill-custom-{uuid.uuid4().hex[:8]}"

        conn = sqlite3.connect(db_path, check_same_thread=False)
        try:
            conn.execute(
                """INSERT INTO skills
                   (id, name, display_name, description, category,
                    trigger_keywords, trigger_patterns, agent_types,
                    system_prompt_template, output_format, parameters_schema,
                    is_builtin, is_enabled, priority, usage_count, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, 0, ?)""",
                (
                    skill_id, data["name"], data["display_name"],
                    data["description"], data.get("category", "general"),
                    _json_dumps(data.get("trigger_keywords", [])),
                    _json_dumps(data.get("trigger_patterns", [])),
                    _json_dumps(data.get("agent_types", [])),
                    data["system_prompt_template"],
                    data.get("output_format"),
                    _json_dumps(data.get("parameters_schema", {})),
                    data.get("priority", 0),
                    now,
                )
            )
            conn.commit()
        finally:
            conn.close()

        logger.info("Created custom skill: %s", data["name"])
        return {"id": skill_id, **data}

    def update_skill(self, name: str, data: Dict[str, Any]) -> bool:
        """更新技能"""
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path, check_same_thread=False)
        try:
            # 构建 SET 子句
            set_parts = []
            params = []
            for key in ("display_name", "description", "category", "system_prompt_template",
                        "output_format", "priority", "is_enabled"):
                if key in data:
                    set_parts.append(f"{key} = ?")
                    params.append(data[key])
            for key in ("trigger_keywords", "trigger_patterns", "agent_types", "parameters_schema"):
                if key in data:
                    set_parts.append(f"{key} = ?")
                    params.append(_json_dumps(data[key]))

            if not set_parts:
                return False

            params.append(name)
            result = conn.execute(
                f"UPDATE skills SET {', '.join(set_parts)} WHERE name = ?",
                params
            )
            conn.commit()
            return result.rowcount > 0
        finally:
            conn.close()

    def delete_skill(self, name: str) -> bool:
        """删除自定义技能（内置技能不允许删除）"""
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path, check_same_thread=False)
        try:
            # 检查是否内置
            row = conn.execute(
                "SELECT is_builtin FROM skills WHERE name = ?", (name,)
            ).fetchone()
            if not row:
                return False
            if row[0]:
                logger.warning("Cannot delete builtin skill: %s", name)
                return False

            conn.execute("DELETE FROM skills WHERE name = ?", (name,))
            conn.commit()
            logger.info("Deleted custom skill: %s", name)
            return True
        finally:
            conn.close()


def _json_dumps(obj) -> str:
    """JSON 序列化"""
    import json
    return json.dumps(obj, ensure_ascii=False)


def _row_to_skill(row) -> Dict[str, Any]:
    """将数据库行转换为技能字典"""
    import json
    return {
        "id": row["id"],
        "name": row["name"],
        "display_name": row["display_name"],
        "description": row["description"],
        "category": row["category"],
        "trigger_keywords": json.loads(row["trigger_keywords"]) if row["trigger_keywords"] else [],
        "trigger_patterns": json.loads(row["trigger_patterns"]) if row["trigger_patterns"] else [],
        "agent_types": json.loads(row["agent_types"]) if row["agent_types"] else [],
        "system_prompt_template": row["system_prompt_template"],
        "output_format": row["output_format"],
        "parameters_schema": json.loads(row["parameters_schema"]) if row["parameters_schema"] else {},
        "is_builtin": bool(row["is_builtin"]),
        "is_enabled": bool(row["is_enabled"]),
        "priority": row["priority"],
        "usage_count": row["usage_count"],
    }


def get_skill_manager() -> SkillManager:
    """获取全局技能管理器单例"""
    global _skill_manager
    if _skill_manager is None:
        _skill_manager = SkillManager()
    return _skill_manager
