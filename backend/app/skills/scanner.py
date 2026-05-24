"""
本地技能扫描器

全面扫描系统中可作为 Skill 使用的工具、配置和扩展：
- Claude Code 配置（插件、MCP 服务器、settings）
- VS Code 扩展
- npm 全局包
- pip 已安装包（AI/开发相关）
- CLI 工具（PATH 中的可执行文件）
- 本地项目配置文件
"""
import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("agenthub.skills_scanner")


class SkillScanner:
    """扫描本地系统中可用的技能"""

    def scan_all(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        results.extend(self._scan_claude_config())
        results.extend(self._scan_claude_plugins())
        results.extend(self._scan_vscode_extensions())
        results.extend(self._scan_npm_global())
        results.extend(self._scan_pip_packages())
        results.extend(self._scan_cli_tools())
        results.extend(self._scan_project_configs())
        results.extend(self._scan_local_scripts())
        return results

    # ── Claude Code 配置 ──

    def _scan_claude_config(self) -> List[Dict[str, Any]]:
        """扫描 ~/.claude/settings.json 中的 MCP 服务器和环境配置"""
        items: List[Dict[str, Any]] = []
        settings_path = Path.home() / ".claude" / "settings.json"
        if not settings_path.is_file():
            return items
        try:
            data = json.loads(settings_path.read_text(encoding="utf-8"))

            # MCP 服务器
            servers = data.get("mcpServers", {})
            for name, cfg in servers.items():
                cmd_parts = cfg.get("command", "")
                if isinstance(cmd_parts, list):
                    cmd_str = " ".join(str(c) for c in cmd_parts)
                else:
                    cmd_str = str(cmd_parts)
                args = cfg.get("args", [])
                if isinstance(args, list):
                    cmd_str += " " + " ".join(str(a) for a in args)
                items.append({
                    "source": "claude-mcp",
                    "name": f"mcp-{name}",
                    "display_name": f"MCP: {name}",
                    "description": f"MCP 服务器 — {cmd_str.strip()[:120]}",
                    "category": "integration",
                    "path": str(settings_path),
                })

            # 环境变量中的服务配置
            env = data.get("env", {})
            if env.get("ANTHROPIC_BASE_URL"):
                items.append({
                    "source": "claude-config",
                    "name": "claude-api-proxy",
                    "display_name": "Claude API 代理",
                    "description": f"代理地址: {env['ANTHROPIC_BASE_URL']}",
                    "category": "integration",
                    "path": str(settings_path),
                })
        except Exception:
            pass
        return items

    # ── Claude Code 插件 ──

    def _scan_claude_plugins(self) -> List[Dict[str, Any]]:
        """扫描 ~/.claude/plugins/ 下的插件"""
        items: List[Dict[str, Any]] = []
        plugins_dir = Path.home() / ".claude" / "plugins"
        if not plugins_dir.is_dir():
            return items

        # 扫描 marketplace 插件
        marketplaces_dir = plugins_dir / "marketplaces"
        if marketplaces_dir.is_dir():
            for d in marketplaces_dir.iterdir():
                if d.is_dir():
                    # 扫描插件目录下的文件
                    plugin_files = list(d.rglob("*.md")) + list(d.rglob("*.json"))
                    desc = f"市场插件目录: {d.name}"
                    if plugin_files:
                        desc += f" ({len(plugin_files)} 个文件)"
                    items.append({
                        "source": "claude-plugin",
                        "name": f"plugin-{d.name}",
                        "display_name": f"插件: {d.name}",
                        "description": desc,
                        "category": "code",
                        "path": str(d),
                    })

        # known_marketplaces.json
        known = plugins_dir / "known_marketplaces.json"
        if known.is_file():
            try:
                data = json.loads(known.read_text(encoding="utf-8"))
                for name, cfg in data.items():
                    repo = cfg.get("source", {}).get("repo", "")
                    items.append({
                        "source": "claude-marketplace",
                        "name": f"marketplace-{name}",
                        "display_name": f"市场源: {name}",
                        "description": f"GitHub: {repo}" if repo else f"插件市场: {name}",
                        "category": "code",
                        "path": str(known),
                    })
            except Exception:
                pass

        # 扫描 commands 目录
        commands_dir = Path.home() / ".claude" / "commands"
        if commands_dir.is_dir():
            for f in commands_dir.rglob("*.md"):
                try:
                    content = f.read_text(encoding="utf-8").strip()
                    name = f.stem
                    desc = ""
                    for line in content.splitlines():
                        line = line.strip()
                        if line and not line.startswith("#"):
                            desc = line[:120]
                            break
                    if not desc:
                        desc = f"斜杠命令 /{name}"
                    items.append({
                        "source": "claude-command",
                        "name": f"cmd-{name}",
                        "display_name": f"/{name}",
                        "description": desc,
                        "category": "code",
                        "path": str(f),
                    })
                except Exception:
                    continue

        return items

    # ── VS Code 扩展 ──

    def _scan_vscode_extensions(self) -> List[Dict[str, Any]]:
        """扫描 VS Code 已安装的扩展"""
        items: List[Dict[str, Any]] = []
        code = shutil.which("code")
        if not code:
            return items
        try:
            result = subprocess.run(
                [code, "--list-extensions"],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                return items

            for line in result.stdout.strip().splitlines():
                ext_id = line.strip()
                if not ext_id:
                    continue
                # 分类
                cat = "code"
                desc = f"VS Code 扩展"
                ext_lower = ext_id.lower()
                if any(k in ext_lower for k in ["copilot", "chatgpt", "qwen", "ai", "codebot", "mcp"]):
                    cat = "ai"
                    desc = "AI 相关扩展"
                elif any(k in ext_lower for k in ["python", "pylance", "debugpy"]):
                    cat = "code"
                    desc = "Python 开发扩展"
                elif any(k in ext_lower for k in ["vue", "react", "angular", "html", "css"]):
                    cat = "code"
                    desc = "前端开发扩展"
                elif any(k in ext_lower for k in ["java", "maven", "gradle"]):
                    cat = "code"
                    desc = "Java 开发扩展"
                elif any(k in ext_lower for k in ["remote", "wsl", "ssh"]):
                    cat = "integration"
                    desc = "远程开发扩展"
                elif any(k in ext_lower for k in ["azure", "aws", "cloud"]):
                    cat = "integration"
                    desc = "云服务扩展"

                items.append({
                    "source": "vscode-extension",
                    "name": ext_id.split(".")[-1],
                    "display_name": ext_id,
                    "description": desc,
                    "category": cat,
                    "path": code,
                })
        except Exception:
            pass
        return items

    # ── npm 全局包 ──

    def _scan_npm_global(self) -> List[Dict[str, Any]]:
        """扫描所有 npm 全局安装的包"""
        items: List[Dict[str, Any]] = []
        npm = shutil.which("npm")
        if not npm:
            return items
        try:
            result = subprocess.run(
                [npm, "list", "-g", "--depth=0"],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                return items

            for line in result.stdout.strip().splitlines():
                line = line.strip()
                if not line or line.startswith("+--") or line.startswith("`--"):
                    # 解析包名: +-- @scope/name@version 或 `-- name@version
                    match = re.search(r'[@\s]([\w@./-]+)@([\d.]+)', line)
                    if match:
                        pkg_name = match.group(1)
                        version = match.group(2)
                        display = pkg_name.split("/")[-1]
                        items.append({
                            "source": "npm-global",
                            "name": display,
                            "display_name": f"{display} ({version})",
                            "description": f"npm 全局包 {pkg_name}",
                            "category": "code",
                            "path": npm,
                        })
        except Exception:
            pass
        return items

    # ── pip 已安装包 ──

    # AI/Agent/开发相关包关键词
    _PIP_KEYWORDS = [
        # AI/LLM
        "openai", "anthropic", "langchain", "llama", "crewai", "autogen",
        "transformers", "torch", "tensorflow", "keras", "diffusers",
        "accelerate", "huggingface", "chromadb", "pinecone", "weaviate",
        "qdrant", "faiss", "tiktoken", "sentence-transformers",
        # Web 框架
        "fastapi", "flask", "django", "uvicorn", "gunicorn", "starlette",
        "tornado", "sanic", "aiohttp",
        # 数据/分析
        "pandas", "numpy", "scipy", "scikit-learn", "matplotlib", "seaborn",
        "plotly", "bokeh", "statsmodels", "xgboost", "lightgbm",
        # 工具
        "pydantic", "sqlalchemy", "celery", "redis", "pytest", "black",
        "ruff", "mypy", "pylint", "isort", "click", "typer", "rich",
        "gradio", "streamlit", "chainlit",
        # 爬虫/数据
        "scrapy", "beautifulsoup4", "selenium", "playwright", "requests",
        "httpx", "aiofiles",
    ]

    def _scan_pip_packages(self) -> List[Dict[str, Any]]:
        """扫描 pip 已安装的 AI/开发相关包"""
        items: List[Dict[str, Any]] = []
        pip = shutil.which("pip") or shutil.which("pip3")
        if not pip:
            return items
        try:
            result = subprocess.run(
                [pip, "list"],
                capture_output=True, text=True, timeout=15,
            )
            if result.returncode != 0:
                return items

            seen = set()
            for line in result.stdout.splitlines():
                parts = line.split()
                if len(parts) < 2:
                    continue
                pkg_name = parts[0].lower().replace("-", "_")
                version = parts[1]

                if pkg_name in seen:
                    continue

                for kw in self._PIP_KEYWORDS:
                    if kw.replace("-", "_") in pkg_name:
                        seen.add(pkg_name)
                        items.append({
                            "source": "pip-package",
                            "name": pkg_name,
                            "display_name": f"{parts[0]} ({version})",
                            "description": f"pip 包 {parts[0]}",
                            "category": "code",
                            "path": pip,
                        })
                        break
        except Exception:
            pass
        return items

    # ── CLI 工具 ──

    _CLI_TOOLS = [
        ("git", "Git", "code", "版本控制"),
        ("docker", "Docker", "integration", "容器化"),
        ("docker-compose", "Docker Compose", "integration", "容器编排"),
        ("node", "Node.js", "code", "JavaScript 运行时"),
        ("python", "Python", "code", "Python 运行时"),
        ("pip", "pip", "code", "Python 包管理"),
        ("npm", "npm", "code", "Node.js 包管理"),
        ("npx", "npx", "code", "Node.js 包执行"),
        ("yarn", "Yarn", "code", "Node.js 包管理"),
        ("pnpm", "pnpm", "code", "Node.js 包管理"),
        ("cargo", "Cargo", "code", "Rust 包管理"),
        ("go", "Go", "code", "Go 语言"),
        ("java", "Java", "code", "Java 运行时"),
        ("gcc", "GCC", "code", "C 编译器"),
        ("g++", "G++", "code", "C++ 编译器"),
        ("make", "Make", "code", "构建工具"),
        ("cmake", "CMake", "code", "跨平台构建"),
        ("curl", "cURL", "integration", "HTTP 客户端"),
        ("wget", "Wget", "integration", "HTTP 下载"),
        ("ssh", "SSH", "integration", "远程连接"),
        ("scp", "SCP", "integration", "远程复制"),
        ("rsync", "rsync", "integration", "文件同步"),
        ("jq", "jq", "code", "JSON 处理"),
        ("gh", "GitHub CLI", "integration", "GitHub 命令行"),
        ("vercel", "Vercel CLI", "integration", "Vercel 部署"),
        ("netlify", "Netlify CLI", "integration", "Netlify 部署"),
        ("aws", "AWS CLI", "integration", "AWS 命令行"),
        ("gcloud", "Google Cloud CLI", "integration", "GCP 命令行"),
        ("az", "Azure CLI", "integration", "Azure 命令行"),
        ("kubectl", "kubectl", "integration", "Kubernetes 管理"),
        ("helm", "Helm", "integration", "Kubernetes 包管理"),
        ("terraform", "Terraform", "integration", "基础设施即代码"),
        ("ansible", "Ansible", "integration", "自动化运维"),
        ("ollama", "Ollama", "ai", "本地 LLM 服务"),
        ("claude", "Claude CLI", "ai", "Anthropic Claude"),
        ("codex", "Codex CLI", "ai", "OpenAI Codex"),
    ]

    def _scan_cli_tools(self) -> List[Dict[str, Any]]:
        """扫描 PATH 中的 CLI 工具"""
        items: List[Dict[str, Any]] = []
        found = set()
        for cmd, display, cat, desc in self._CLI_TOOLS:
            if cmd in found:
                continue
            path = shutil.which(cmd)
            if path:
                found.add(cmd)
                # 尝试获取版本
                version = ""
                try:
                    r = subprocess.run(
                        [cmd, "--version"],
                        capture_output=True, text=True, timeout=5,
                    )
                    if r.returncode == 0:
                        version = r.stdout.strip().split("\n")[0][:60]
                except Exception:
                    pass

                items.append({
                    "source": "cli-tool",
                    "name": cmd,
                    "display_name": display,
                    "description": f"{desc}" + (f" — {version}" if version else ""),
                    "category": cat,
                    "path": path,
                })
        return items

    # ── 本地项目配置 ──

    def _scan_project_configs(self) -> List[Dict[str, Any]]:
        """扫描当前目录下的项目配置文件"""
        items: List[Dict[str, Any]] = []
        cwd = Path.cwd()

        # .cursorrules
        cursorrules = cwd / ".cursorrules"
        if cursorrules.is_file():
            try:
                content = cursorrules.read_text(encoding="utf-8").strip()
                items.append({
                    "source": "project-config",
                    "name": "cursorrules",
                    "display_name": ".cursorrules",
                    "description": f"Cursor AI 规则 ({len(content)} 字符)",
                    "category": "ai",
                    "path": str(cursorrules),
                })
            except Exception:
                pass

        # .github/copilot-instructions.md
        copilot_inst = cwd / ".github" / "copilot-instructions.md"
        if copilot_inst.is_file():
            try:
                content = copilot_inst.read_text(encoding="utf-8").strip()
                items.append({
                    "source": "project-config",
                    "name": "copilot-instructions",
                    "display_name": "Copilot Instructions",
                    "description": f"GitHub Copilot 指令 ({len(content)} 字符)",
                    "category": "ai",
                    "path": str(copilot_inst),
                })
            except Exception:
                pass

        # CLAUDE.md
        for claude_md in [cwd / "CLAUDE.md", cwd / ".claude" / "CLAUDE.md"]:
            if claude_md.is_file():
                try:
                    content = claude_md.read_text(encoding="utf-8").strip()
                    items.append({
                        "source": "project-config",
                        "name": "claude-md",
                        "display_name": "CLAUDE.md",
                        "description": f"Claude Code 项目指令 ({len(content)} 字符)",
                        "category": "ai",
                        "path": str(claude_md),
                    })
                except Exception:
                    pass

        # .env 文件（只统计存在，不读取内容）
        for env_file in [".env", ".env.local", ".env.example"]:
            env_path = cwd / env_file
            if env_path.is_file():
                items.append({
                    "source": "project-config",
                    "name": env_file,
                    "display_name": env_file,
                    "description": f"环境变量配置文件",
                    "category": "integration",
                    "path": str(env_path),
                })

        # docker-compose.yml
        for dc in ["docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"]:
            dc_path = cwd / dc
            if dc_path.is_file():
                items.append({
                    "source": "project-config",
                    "name": "docker-compose",
                    "display_name": "Docker Compose",
                    "description": f"容器编排配置: {dc}",
                    "category": "integration",
                    "path": str(dc_path),
                })
                break

        return items

    # ── 本地项目脚本 ──

    def _scan_local_scripts(self) -> List[Dict[str, Any]]:
        """扫描当前工作目录下的可执行脚本"""
        items: List[Dict[str, Any]] = []
        cwd = Path.cwd()

        # package.json scripts
        pkg_json = cwd / "package.json"
        if pkg_json.is_file():
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8"))
                scripts = data.get("scripts", {})
                for name, cmd in scripts.items():
                    items.append({
                        "source": "npm-script",
                        "name": f"npm-run-{name}",
                        "display_name": f"npm run {name}",
                        "description": cmd[:120],
                        "category": "code",
                        "path": str(pkg_json),
                    })
            except Exception:
                pass

        # Makefile targets
        makefile = cwd / "Makefile"
        if makefile.is_file():
            try:
                content = makefile.read_text(encoding="utf-8")
                for line in content.splitlines():
                    if line and not line.startswith("\t") and not line.startswith("#") and ":" in line:
                        target = line.split(":")[0].strip()
                        if target and not target.startswith("."):
                            items.append({
                                "source": "makefile-target",
                                "name": f"make-{target}",
                                "display_name": f"make {target}",
                                "description": f"Makefile 目标: {target}",
                                "category": "code",
                                "path": str(makefile),
                            })
            except Exception:
                pass

        # .bat / .ps1 / .sh 脚本
        for pattern in ["*.bat", "*.ps1", "*.sh"]:
            for f in cwd.glob(pattern):
                if f.name.startswith("."):
                    continue
                items.append({
                    "source": "local-script",
                    "name": f.stem,
                    "display_name": f.name,
                    "description": f"本地脚本文件",
                    "category": "code",
                    "path": str(f),
                })

        return items


_scanner: Optional[SkillScanner] = None


def get_skill_scanner() -> SkillScanner:
    global _scanner
    if _scanner is None:
        _scanner = SkillScanner()
    return _scanner


def scan_local_skills() -> List[Dict[str, Any]]:
    return get_skill_scanner().scan_all()
