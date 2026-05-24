"""
外部技能导入器

从本地系统中已安装的 AI 工具导入技能到 AgentHub：
- Claude Code 插件市场 (~/.claude/plugins/)
- Azure Skills (~/.agents/skills/)
- Trae CN Skills (~/.trae-cn/skills/)
- DeepSeek Skills (~/.deepseek/skills/)
- CodeArtsDoer Skills (~/.codeartsdoer/skills/)
"""
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("agenthub.skills_importer")


def _parse_frontmatter(text: str) -> Dict[str, str]:
    """解析 YAML frontmatter"""
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n', text, re.DOTALL)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            key, val = line.split(':', 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and val:
                meta[key] = val
    return meta


def _categorize(name: str, desc: str, source: str) -> str:
    """根据名称和描述自动分类"""
    text = (name + " " + desc).lower()

    # 代码相关
    code_kw = [
        "code", "coding", "programming", "developer", "development",
        "react", "vue", "angular", "frontend", "backend", "fullstack",
        "python", "javascript", "typescript", "java", "go", "rust",
        "api", "sdk", "library", "framework", "package", "module",
        "debug", "refactor", "review", "lint", "test", "build",
        "git", "commit", "branch", "merge", "pr", "pull-request",
        "mcp", "plugin", "hook", "extension", "electron", "node",
        "docker", "kubernetes", "deploy", "ci", "cd", "devops",
        "redis", "database", "sql", "nosql", "mongo", "postgres",
        "webapp", "web-artifacts", "shadcn", "canvas", "figma",
        "algorithmic", "composition-patterns", "best-practices",
        "harmonyos", "alipay", "douyin", "byted",
    ]

    # 分析/数据
    analysis_kw = [
        "analysis", "analyze", "data", "statistics", "chart",
        "visualization", "excel", "csv", "pandas", "query",
        "report", "dashboard", "metrics", "insight", "research",
        "consulting", "hv-analysis",
    ]

    # 写作/文档
    writing_kw = [
        "write", "writing", "document", "docs", "readme",
        "documentation", "blog", "article", "content", "copy",
        "translate", "summarize", "summary", "presentation",
        "slides", "markdown", "obsidian", "notion", "doc-coauthor",
        "knowledge-capture", "research-documentation",
    ]

    # AI/智能
    ai_kw = [
        "ai", "llm", "gpt", "claude", "openai", "anthropic",
        "model", "prompt", "embedding", "vector", "rag",
        "agent", "chatbot", "conversation", "brainstorm",
        "deepseek", "qwen", "copilot", "chatgpt",
        "ocr", "image", "video", "seedance", "seedream",
    ]

    # 安全
    security_kw = [
        "security", "auth", "authentication", "authorization",
        "encrypt", "certificate", "compliance", "rbac",
    ]

    # 项目管理
    project_kw = [
        "project", "plan", "planning", "task", "workflow",
        "meeting", "session", "sprint", "agile", "scrum",
        "finishing", "executing", "verification", "systematic",
        "subagent", "dispatching", "parallel",
    ]

    # 设计/UI
    design_kw = [
        "design", "ui", "ux", "theme", "brand", "style",
        "css", "layout", "responsive", "accessibility",
        "screenshot", "frontend-design", "web-design",
    ]

    # Azure/云
    cloud_kw = [
        "azure", "aws", "gcp", "cloud", "microsoft",
        "entra", "foundry", "kubernetes", "aks",
    ]

    # 元技能
    meta_kw = [
        "skill-creator", "skill-installer", "skill-tester",
        "plugin-creator", "plugin-dev", "hookify",
        "mcp-builder", "mcp-server-dev",
    ]

    for kw in code_kw:
        if kw in text:
            return "code"
    for kw in analysis_kw:
        if kw in text:
            return "analysis"
    for kw in writing_kw:
        if kw in text:
            return "writing"
    for kw in ai_kw:
        if kw in text:
            return "ai"
    for kw in security_kw:
        if kw in text:
            return "security"
    for kw in project_kw:
        if kw in text:
            return "project"
    for kw in design_kw:
        if kw in text:
            return "design"
    for kw in cloud_kw:
        if kw in text:
            return "cloud"
    for kw in meta_kw:
        if kw in text:
            return "meta"

    return "general"


def _extract_trigger_keywords(name: str, desc: str) -> List[str]:
    """从名称和描述中提取触发关键词"""
    keywords = []

    # 名称转关键词
    name_parts = name.replace("-", " ").replace("_", " ").split()
    keywords.extend(name_parts)

    # 从描述中提取关键动词
    desc_lower = desc.lower()
    action_verbs = [
        "create", "build", "generate", "write", "design", "analyze",
        "review", "debug", "test", "deploy", "optimize", "refactor",
        "scan", "search", "query", "export", "import", "convert",
        "configure", "setup", "install", "manage", "monitor",
    ]
    for verb in action_verbs:
        if verb in desc_lower:
            keywords.append(verb)

    # 去重、过滤短词
    seen = set()
    result = []
    for kw in keywords:
        kw = kw.lower().strip()
        if kw and len(kw) > 2 and kw not in seen:
            seen.add(kw)
            result.append(kw)

    return result[:10]


def scan_all_external_skills() -> List[Dict[str, Any]]:
    """扫描所有外部技能源"""
    results: List[Dict[str, Any]] = []
    home = Path.home()

    # 1. Claude Code 插件
    claude_plugins = home / ".claude" / "plugins" / "marketplaces" / "claude-plugins-official"
    if claude_plugins.is_dir():
        results.extend(_scan_claude_plugins(claude_plugins))

    # 2. Azure Skills
    azure_skills = home / ".agents" / "skills"
    if azure_skills.is_dir():
        results.extend(_scan_skill_dir(azure_skills, "azure"))

    # 3. Trae CN Skills
    trae_skills = home / ".trae-cn" / "skills"
    if trae_skills.is_dir():
        results.extend(_scan_skill_dir(trae_skills, "trae"))

    # 4. DeepSeek Skills
    deepseek_skills = home / ".deepseek" / "skills"
    if deepseek_skills.is_dir():
        results.extend(_scan_skill_dir(deepseek_skills, "deepseek"))

    # 5. CodeArtsDoer Skills
    codearts_skills = home / ".codeartsdoer" / "skills"
    if codearts_skills.is_dir():
        results.extend(_scan_codearts_skills(codearts_skills))

    return results


def _scan_claude_plugins(base: Path) -> List[Dict[str, Any]]:
    """扫描 Claude Code 插件市场中的技能"""
    items = []

    # plugins/ 目录
    plugins_dir = base / "plugins"
    if plugins_dir.is_dir():
        for plugin_dir in plugins_dir.iterdir():
            if not plugin_dir.is_dir():
                continue
            # 读取 plugin.json
            plugin_json = plugin_dir / ".claude-plugin" / "plugin.json"
            plugin_meta = {}
            if plugin_json.is_file():
                try:
                    plugin_meta = json.loads(plugin_json.read_text(encoding="utf-8"))
                except Exception:
                    pass

            # 扫描 skills/ 子目录
            skills_dir = plugin_dir / "skills"
            if skills_dir.is_dir():
                for skill_dir in skills_dir.iterdir():
                    skill_md = skill_dir / "SKILL.md"
                    if skill_md.is_file():
                        item = _parse_skill_md(skill_md, "claude-plugin")
                        if item:
                            if not item.get("description") and plugin_meta.get("description"):
                                item["description"] = plugin_meta["description"][:200]
                            items.append(item)
            else:
                # 没有 skills 子目录，用 plugin.json 作为技能
                if plugin_meta.get("name"):
                    items.append({
                        "source": "claude-plugin",
                        "name": f"claude-{plugin_meta['name']}",
                        "display_name": plugin_meta.get("name", plugin_dir.name),
                        "description": plugin_meta.get("description", "")[:200],
                        "category": _categorize(plugin_meta["name"], plugin_meta.get("description", ""), "claude"),
                        "trigger_keywords": _extract_trigger_keywords(plugin_meta["name"], plugin_meta.get("description", "")),
                        "prompt_template": "",
                        "path": str(plugin_json),
                    })

    # external_plugins/ 目录
    ext_dir = base / "external_plugins"
    if ext_dir.is_dir():
        for plugin_dir in ext_dir.iterdir():
            if not plugin_dir.is_dir():
                continue
            plugin_json = plugin_dir / ".claude-plugin" / "plugin.json"
            plugin_meta = {}
            if plugin_json.is_file():
                try:
                    plugin_meta = json.loads(plugin_json.read_text(encoding="utf-8"))
                except Exception:
                    pass

            skills_dir = plugin_dir / "skills"
            if skills_dir.is_dir():
                for skill_dir in skills_dir.iterdir():
                    skill_md = skill_dir / "SKILL.md"
                    if skill_md.is_file():
                        item = _parse_skill_md(skill_md, "claude-external")
                        if item:
                            if not item.get("description") and plugin_meta.get("description"):
                                item["description"] = plugin_meta["description"][:200]
                            items.append(item)
            elif plugin_meta.get("name"):
                items.append({
                    "source": "claude-external",
                    "name": f"ext-{plugin_meta['name']}",
                    "display_name": plugin_meta.get("name", plugin_dir.name),
                    "description": plugin_meta.get("description", "")[:200],
                    "category": _categorize(plugin_meta["name"], plugin_meta.get("description", ""), "claude"),
                    "trigger_keywords": _extract_trigger_keywords(plugin_meta["name"], plugin_meta.get("description", "")),
                    "prompt_template": "",
                    "path": str(plugin_json),
                })

    return items


def _scan_skill_dir(base: Path, source: str) -> List[Dict[str, Any]]:
    """扫描通用技能目录（Azure/Trae/DeepSeek）"""
    items = []
    for skill_dir in base.iterdir():
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_file():
            item = _parse_skill_md(skill_md, source)
            if item:
                items.append(item)
        else:
            # 没有 SKILL.md，检查 _meta.json
            meta_json = skill_dir / "_meta.json"
            if meta_json.is_file():
                try:
                    meta = json.loads(meta_json.read_text(encoding="utf-8"))
                    items.append({
                        "source": source,
                        "name": meta.get("slug", skill_dir.name),
                        "display_name": meta.get("displayName", skill_dir.name),
                        "description": meta.get("brief", meta.get("description", ""))[:200],
                        "category": _categorize(skill_dir.name, meta.get("description", ""), source),
                        "trigger_keywords": _extract_trigger_keywords(skill_dir.name, meta.get("description", "")),
                        "prompt_template": "",
                        "path": str(meta_json),
                    })
                except Exception:
                    pass
    return items


def _scan_codearts_skills(base: Path) -> List[Dict[str, Any]]:
    """扫描 CodeArtsDoer 技能"""
    items = []
    for skill_dir in base.iterdir():
        if not skill_dir.is_dir():
            continue
        # 优先读 _meta.json
        meta_json = skill_dir / "_meta.json"
        if meta_json.is_file():
            try:
                meta = json.loads(meta_json.read_text(encoding="utf-8"))
                items.append({
                    "source": "codearts",
                    "name": meta.get("slug", skill_dir.name),
                    "display_name": meta.get("displayName", skill_dir.name),
                    "description": meta.get("brief", meta.get("description", ""))[:200],
                    "category": _categorize(skill_dir.name, meta.get("description", ""), "codearts"),
                    "trigger_keywords": _extract_trigger_keywords(skill_dir.name, meta.get("description", "")),
                    "prompt_template": "",
                    "path": str(meta_json),
                })
                continue
            except Exception:
                pass

        # fallback: SKILL.md
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_file():
            item = _parse_skill_md(skill_md, "codearts")
            if item:
                items.append(item)
    return items


def _parse_skill_md(path: Path, source: str) -> Optional[Dict[str, Any]]:
    """解析 SKILL.md 文件"""
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return None

    meta = _parse_frontmatter(text)
    name = meta.get("name", path.parent.name)
    desc = meta.get("description", "")

    # 截取正文作为 prompt_template（去掉 frontmatter）
    body = re.sub(r'^---\s*\n.*?\n---\s*\n', '', text, flags=re.DOTALL).strip()
    # 限制长度
    prompt = body if body else ""

    return {
        "source": source,
        "name": name,
        "display_name": name.replace("-", " ").replace("_", " ").title(),
        "description": desc[:200] if desc else f"{source} 技能: {name}",
        "category": _categorize(name, desc, source),
        "trigger_keywords": _extract_trigger_keywords(name, desc),
        "prompt_template": prompt,
        "path": str(path),
    }


def import_skills_to_db(skills: List[Dict[str, Any]], db_path: str) -> int:
    """将扫描到的技能导入数据库"""
    from app.skills.manager import _json_dumps

    conn = sqlite3.connect(db_path, check_same_thread=False)
    now = datetime.now(timezone.utc).isoformat()
    imported = 0

    for s in skills:
        skill_id = f"ext-{s['source']}-{s['name']}"
        try:
            conn.execute(
                """INSERT OR IGNORE INTO skills
                   (id, name, display_name, description, category,
                    trigger_keywords, trigger_patterns, agent_types,
                    system_prompt_template, output_format, parameters_schema,
                    is_builtin, is_enabled, priority, usage_count, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, 0, ?)""",
                (
                    skill_id, s["name"], s["display_name"],
                    s["description"], s["category"],
                    _json_dumps(s.get("trigger_keywords", [])),
                    _json_dumps([]),
                    _json_dumps([]),
                    s.get("prompt_template", ""),
                    None,
                    _json_dumps({}),
                    0,  # priority
                    now,
                )
            )
            if conn.total_changes:
                imported += 1
        except sqlite3.IntegrityError:
            pass  # 已存在，跳过
        except Exception as e:
            logger.warning("Failed to import skill %s: %s", s["name"], e)

    conn.commit()
    conn.close()
    return imported


def scan_and_import(db_path: str) -> Dict[str, Any]:
    """扫描并导入所有外部技能"""
    skills = scan_all_external_skills()

    # 分类统计
    by_source: Dict[str, int] = {}
    by_category: Dict[str, int] = {}
    for s in skills:
        by_source[s["source"]] = by_source.get(s["source"], 0) + 1
        by_category[s["category"]] = by_category.get(s["category"], 0) + 1

    imported = import_skills_to_db(skills, db_path)

    return {
        "total_scanned": len(skills),
        "imported": imported,
        "by_source": by_source,
        "by_category": by_category,
        "skills": [
            {
                "name": s["name"],
                "display_name": s["display_name"],
                "source": s["source"],
                "category": s["category"],
                "description": s["description"][:100],
            }
            for s in skills
        ],
    }


# ============================================================
# 从 Git URL 或本地路径导入技能
# ============================================================

_MAX_SCAN_DEPTH = 4


def _scan_path_for_skills(base: Path, source: str) -> List[Dict[str, Any]]:
    """递归扫描目录中的 SKILL.md 和 _meta.json（限深度）"""
    items: List[Dict[str, Any]] = []

    def _walk(path: Path, depth: int):
        if depth > _MAX_SCAN_DEPTH:
            return
        try:
            entries = list(path.iterdir())
        except PermissionError:
            return
        for entry in entries:
            if entry.is_dir():
                # 跳过常见的非技能目录
                if entry.name in (".git", "node_modules", "__pycache__", ".venv", "venv", ".idea", ".vscode"):
                    continue
                _walk(entry, depth + 1)
            elif entry.name == "SKILL.md":
                item = _parse_skill_md(entry, source)
                if item:
                    items.append(item)
            elif entry.name == "_meta.json":
                try:
                    meta = json.loads(entry.read_text(encoding="utf-8"))
                    items.append({
                        "source": source,
                        "name": meta.get("slug", entry.parent.name),
                        "display_name": meta.get("displayName", entry.parent.name),
                        "description": meta.get("brief", meta.get("description", ""))[:200],
                        "category": _categorize(entry.parent.name, meta.get("description", ""), source),
                        "trigger_keywords": _extract_trigger_keywords(entry.parent.name, meta.get("description", "")),
                        "prompt_template": "",
                        "path": str(entry),
                    })
                except Exception:
                    pass

    _walk(base, 0)
    return items


def _scan_git_url(url: str) -> List[Dict[str, Any]]:
    """克隆 Git 仓库到临时目录并扫描技能"""
    tmp_dir = tempfile.mkdtemp(prefix="agenthub-skills-")
    try:
        logger.info("Cloning %s to %s", url, tmp_dir)
        result = subprocess.run(
            ["git", "clone", "--depth=1", url, tmp_dir],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            stderr = result.stderr.strip()[:200] if result.stderr else "未知错误"
            raise RuntimeError(f"git clone 失败: {stderr}")

        skills = _scan_path_for_skills(Path(tmp_dir), source="git")
        # 用仓库名作为来源标识
        repo_name = url.rstrip("/").split("/")[-1].replace(".git", "")
        for s in skills:
            s["source"] = f"git:{repo_name}"
        return skills
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _scan_local_path(path: Path) -> List[Dict[str, Any]]:
    """扫描本地文件夹中的技能"""
    if not path.exists():
        raise FileNotFoundError(f"路径不存在: {path}")
    if not path.is_dir():
        raise FileNotFoundError(f"不是文件夹: {path}")
    return _scan_path_for_skills(path, source="local")


def scan_from_source(source: str) -> List[Dict[str, Any]]:
    """从 Git URL 或本地路径扫描技能"""
    source = source.strip()
    if not source:
        return []
    if source.startswith(("http://", "https://", "git@", "ssh://")):
        return _scan_git_url(source)
    else:
        return _scan_local_path(Path(source))


def import_from_source(source: str, db_path: str) -> Dict[str, Any]:
    """从 Git URL 或本地路径扫描并导入技能"""
    skills = scan_from_source(source)

    by_category: Dict[str, int] = {}
    for s in skills:
        by_category[s["category"]] = by_category.get(s["category"], 0) + 1

    imported = import_skills_to_db(skills, db_path)

    return {
        "source": source,
        "total_scanned": len(skills),
        "imported": imported,
        "by_category": by_category,
        "skills": [
            {
                "name": s["name"],
                "display_name": s["display_name"],
                "source": s["source"],
                "category": s["category"],
                "description": s["description"][:100],
            }
            for s in skills
        ],
    }
