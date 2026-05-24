"""
项目扫描器：全面分析项目结构、技术栈、API 路由、数据模型、代码符号等

参考 GitHub Copilot / Cursor / Aider 的项目理解方式，
提取尽可能多的有用信息供 LLM Agent 使用。
"""
import os
import ast
import json
import logging
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from pathlib import Path

logger = logging.getLogger("agenthub.knowledge.scanner")

# ──────────────── 常量 ────────────────

SKIP_DIRS = {
    'node_modules', '.git', '__pycache__', 'venv', '.venv', 'dist', 'build',
    '.next', '.nuxt', 'logs', 'outputs', 'previews', '.tox', '.mypy_cache',
    '.pytest_cache', '.ruff_cache', 'egg-info', '.egg-info', 'htmlcov',
    'coverage', '.coverage', 'target', 'out', 'bin', 'obj',
}

MARKER_FILES = {
    'node':        ['package.json', 'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml'],
    'python':      ['requirements.txt', 'setup.py', 'pyproject.toml', 'Pipfile'],
    'rust':        ['Cargo.toml', 'Cargo.lock'],
    'go':          ['go.mod', 'go.sum'],
    'java':        ['pom.xml', 'build.gradle', 'gradlew'],
    'docker':      ['Dockerfile', 'docker-compose.yml', 'docker-compose.yaml'],
}

SOURCE_DIR_NAMES = ['src', 'app', 'lib', 'source', 'sources', 'main', 'backend', 'frontend', 'server', 'client', 'api', 'web', 'ui', 'internal', 'pkg', 'cmd']
TEST_DIR_NAMES = ['test', 'tests', '__tests__', 'spec', 'specs', 'testing', 'e2e', 'integration']

PYTHON_ENTRY_NAMES = {'main.py', 'app.py', 'server.py', 'manage.py', 'cli.py', 'run.py', 'wsgi.py', 'asgi.py'}
JS_ENTRY_NAMES = {'main.ts', 'index.ts', 'main.js', 'index.js', 'main.tsx', 'index.tsx', 'app.ts', 'app.js'}


@dataclass
class ProjectContext:
    """项目上下文信息数据结构"""
    project_path: str
    project_name: str
    tech_stack: List[str] = field(default_factory=list)
    architecture: str = "unknown"
    source_dirs: List[str] = field(default_factory=list)
    test_dirs: List[str] = field(default_factory=list)
    config_files: Dict[str, str] = field(default_factory=dict)
    coding_conventions: Dict[str, str] = field(default_factory=dict)
    ci_cd_config: Dict[str, str] = field(default_factory=dict)
    key_dependencies: List[str] = field(default_factory=list)
    build_commands: Dict[str, str] = field(default_factory=dict)
    last_modified: Optional[datetime] = None

    # 新增字段
    project_description: str = ""
    directory_tree: str = ""
    entry_points: List[str] = field(default_factory=list)
    api_routes: List[dict] = field(default_factory=list)
    db_models: List[dict] = field(default_factory=list)
    code_symbols: List[dict] = field(default_factory=list)
    env_variables: List[str] = field(default_factory=list)
    runtime_versions: Dict[str, str] = field(default_factory=dict)
    all_dependencies: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        if self.last_modified:
            data['last_modified'] = self.last_modified.isoformat()
        return data


class ProjectScanner:
    """项目扫描器核心类"""

    def __init__(self, project_path: str):
        self.project_path = Path(project_path).resolve()
        if not self.project_path.exists():
            raise ValueError(f"项目路径不存在: {project_path}")
        if not self.project_path.is_dir():
            raise ValueError(f"项目路径不是目录: {project_path}")
        self._source_files_cache: Optional[List[Path]] = None

    # ──────────────── 公共 API ────────────────

    def scan(self) -> ProjectContext:
        logger.info("开始扫描项目: %s", self.project_path)

        # 收集原始数据
        all_config = self._collect_all_config()
        package_jsons = self._read_all_package_json(all_config)
        requirements = self._read_all_requirements(all_config)
        pyproject_data = self._read_all_pyproject(all_config)

        context = ProjectContext(
            project_path=str(self.project_path),
            project_name=self.project_path.name,
            last_modified=datetime.now(),
        )

        # 基础信息
        context.tech_stack = self._infer_tech_stack(all_config, package_jsons, requirements, pyproject_data)
        context.architecture = self._detect_architecture(all_config)
        context.source_dirs = self._find_source_dirs()
        context.test_dirs = self._find_test_dirs()
        context.config_files = self._summarize_configs(all_config)
        context.coding_conventions = self._parse_conventions(all_config, context.tech_stack)
        context.ci_cd_config = self._scan_ci_cd()
        context.key_dependencies = self._extract_deps(package_jsons, requirements, pyproject_data)
        context.build_commands = self._extract_build_cmds(package_jsons)

        # 新增扫描
        context.project_description = self._extract_project_info(package_jsons, pyproject_data)
        context.directory_tree = self._build_directory_tree()
        context.entry_points = self._find_entry_points(all_config, package_jsons)
        context.runtime_versions = self._detect_runtime_versions(all_config, package_jsons, pyproject_data)
        context.all_dependencies = self._extract_all_deps(package_jsons, requirements, pyproject_data)

        # 深度代码分析（仅 .py 文件，使用 AST）
        context.api_routes = self._extract_api_routes()
        context.db_models = self._extract_db_models()
        context.code_symbols = self._extract_code_symbols()
        context.env_variables = self._extract_env_variables()

        logger.info("扫描完成: tech=%s, arch=%s, deps=%d, routes=%d, models=%d, symbols=%d",
                     context.tech_stack, context.architecture,
                     len(context.all_dependencies), len(context.api_routes),
                     len(context.db_models), len(context.code_symbols))
        return context

    # ──────────────── 文件收集 ────────────────

    def _collect_all_config(self) -> Dict[str, Path]:
        all_filenames = set()
        for names in MARKER_FILES.values():
            all_filenames.update(names)
        all_filenames.update([
            'Makefile', '.gitignore', 'Dockerfile', 'docker-compose.yml', 'docker-compose.yaml',
            'serverless.yml', 'README.md', 'README.rst', 'README.txt',
            '.python-version', '.nvmrc', '.node-version', '.tool-versions',
            '.env.example', '.env.sample',
        ])
        result = {}

        def _walk(directory: Path, depth: int):
            if depth > 3:
                return
            try:
                for item in directory.iterdir():
                    if item.name.startswith('.'):
                        if item.name not in ('.github', '.gitlab-ci.yml', '.env.example', '.env.sample'):
                            continue
                    if item.is_dir():
                        if item.name in SKIP_DIRS:
                            continue
                        _walk(item, depth + 1)
                    elif item.is_file():
                        if item.name in all_filenames:
                            rel = str(item.relative_to(self.project_path).as_posix())
                            result[rel] = item
            except PermissionError:
                pass

        _walk(self.project_path, 0)
        return result

    def _get_source_files(self) -> List[Path]:
        """获取所有源代码文件（缓存）"""
        if self._source_files_cache is not None:
            return self._source_files_cache
        exts = {'.py', '.ts', '.tsx', '.js', '.jsx', '.vue', '.svelte', '.go', '.rs', '.java'}
        files = []
        try:
            for item in self.project_path.rglob('*'):
                if item.is_file() and item.suffix in exts:
                    parts = item.relative_to(self.project_path).parts
                    if any(p in SKIP_DIRS for p in parts):
                        continue
                    files.append(item)
                    if len(files) >= 500:
                        break
        except Exception:
            pass
        self._source_files_cache = files
        return files

    # ──────────────── 配置文件读取 ────────────────

    def _read_all_package_json(self, all_config: Dict[str, Path]) -> List[dict]:
        results = []
        for rel, abs_path in all_config.items():
            if abs_path.name == 'package.json':
                try:
                    results.append(json.loads(abs_path.read_text(encoding='utf-8')))
                except Exception:
                    pass
        return results

    def _read_all_requirements(self, all_config: Dict[str, Path]) -> List[str]:
        results = []
        for rel, abs_path in all_config.items():
            if abs_path.name == 'requirements.txt':
                try:
                    results.append(abs_path.read_text(encoding='utf-8'))
                except Exception:
                    pass
        return results

    def _read_all_pyproject(self, all_config: Dict[str, Path]) -> List[str]:
        results = []
        for rel, abs_path in all_config.items():
            if abs_path.name == 'pyproject.toml':
                try:
                    results.append(abs_path.read_text(encoding='utf-8'))
                except Exception:
                    pass
        return results

    # ──────────────── 项目身份信息 ────────────────

    def _extract_project_info(self, package_jsons: List[dict], pyproject_data: List[str]) -> str:
        """从 manifest 和 README 提取项目描述"""
        parts = []

        # 从 package.json
        for pkg in package_jsons:
            desc = pkg.get('description', '')
            if desc:
                parts.append(desc)
                break

        # 从 pyproject.toml
        for text in pyproject_data:
            for line in text.split('\n'):
                s = line.strip()
                if s.startswith('description') and '=' in s:
                    val = s.split('=', 1)[1].strip().strip('"').strip("'")
                    if val:
                        parts.append(val)
                        break

        # 从 README
        for name in ('README.md', 'README.rst', 'README.txt'):
            readme = self.project_path / name
            if readme.exists():
                try:
                    content = readme.read_text(encoding='utf-8', errors='ignore')
                    # 跳过标题行，取前几行描述
                    lines = []
                    for line in content.split('\n'):
                        line = line.strip()
                        if not line:
                            if lines:
                                break
                            continue
                        if line.startswith('#'):
                            continue
                        if line.startswith('!['):  # badge images
                            continue
                        lines.append(line)
                        if len(lines) >= 3:
                            break
                    if lines:
                        parts.append(' '.join(lines))
                except Exception:
                    pass
                break

        return ' '.join(parts)[:500] if parts else ""

    # ──────────────── 目录树 ────────────────

    def _build_directory_tree(self) -> str:
        """生成精简的目录树文本"""
        lines = []
        self._tree_walk(self.project_path, lines, prefix="", depth=0, max_depth=3)
        return '\n'.join(lines)

    def _tree_walk(self, directory: Path, lines: list, prefix: str, depth: int, max_depth: int):
        if depth > max_depth:
            return
        try:
            entries = sorted(directory.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            dirs = [e for e in entries if e.is_dir() and not e.name.startswith('.') and e.name not in SKIP_DIRS]
            files = [e for e in entries if e.is_file() and not e.name.startswith('.')]

            # 统计子目录中的文件数
            shown = dirs + files[:10]  # 最多显示 10 个文件
            for i, entry in enumerate(shown):
                is_last = (i == len(shown) - 1) and len(files) <= 10
                connector = "└── " if is_last else "├── "
                if entry.is_dir():
                    # 统计子目录文件数
                    try:
                        file_count = sum(1 for _ in entry.rglob('*') if _.is_file())
                    except Exception:
                        file_count = 0
                    lines.append(f"{prefix}{connector}{entry.name}/ ({file_count} files)")
                    child_prefix = prefix + ("    " if is_last else "│   ")
                    self._tree_walk(entry, lines, child_prefix, depth + 1, max_depth)
                else:
                    lines.append(f"{prefix}{connector}{entry.name}")

            if len(files) > 10:
                lines.append(f"{prefix}└── ... ({len(files) - 10} more files)")
        except PermissionError:
            pass

    # ──────────────── 入口文件 ────────────────

    def _find_entry_points(self, all_config: Dict[str, Path], package_jsons: List[dict]) -> List[str]:
        entry_points = []

        # Python 入口文件
        for name in PYTHON_ENTRY_NAMES:
            p = self.project_path / name
            if p.exists():
                entry_points.append(name)

        # JS/TS 入口文件
        for name in JS_ENTRY_NAMES:
            p = self.project_path / 'src' / name
            if p.exists():
                entry_points.append(f"src/{name}")
            p2 = self.project_path / name
            if p2.exists():
                entry_points.append(name)

        # package.json main 字段
        for pkg in package_jsons:
            main = pkg.get('main', '')
            if main:
                entry_points.append(f"package.json main: {main}")

        # pyproject.toml scripts
        for rel, abs_path in all_config.items():
            if abs_path.name == 'pyproject.toml':
                try:
                    text = abs_path.read_text(encoding='utf-8')
                    in_scripts = False
                    for line in text.split('\n'):
                        s = line.strip()
                        if s in ('[project.scripts]', '[tool.poetry.scripts]'):
                            in_scripts = True
                            continue
                        if in_scripts:
                            if s.startswith('['):
                                break
                            if '=' in s:
                                entry_points.append(f"script: {s.split('=')[0].strip()}")
                except Exception:
                    pass

        return entry_points[:20]

    # ──────────────── 技术栈检测 ────────────────

    def _infer_tech_stack(self, all_config, package_jsons, requirements, pyproject_data) -> List[str]:
        detected = []

        for tech, filenames in MARKER_FILES.items():
            for fn in filenames:
                if any(p.name == fn for p in all_config.values()):
                    detected.append(tech)
                    break

        if self._has_source_files(['.ts', '.tsx']):
            detected.append('typescript')

        if self._has_source_files(['.vue']):
            detected.append('vue')
        if self._has_source_files(['.svelte']):
            detected.append('svelte')

        for pkg in package_jsons:
            deps = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
            for fw in ('next', 'vue', 'react', 'nuxt', 'svelte', 'angular', 'tailwindcss', 'vite'):
                if fw in deps and fw not in detected:
                    detected.append(fw)

        all_py_text = '\n'.join(requirements + pyproject_data).lower()
        for fw in ('fastapi', 'django', 'flask', 'uvicorn', 'celery', 'redis'):
            if fw in all_py_text and fw not in detected:
                detected.append(fw)

        return detected

    def _has_source_files(self, extensions: List[str]) -> bool:
        count = 0
        try:
            for item in self.project_path.rglob('*'):
                if item.is_file() and item.suffix in extensions:
                    parts = item.relative_to(self.project_path).parts
                    if any(p in SKIP_DIRS for p in parts):
                        continue
                    count += 1
                    if count >= 1:
                        return True
        except Exception:
            pass
        return False

    # ──────────────── 架构检测 ────────────────

    def _detect_architecture(self, all_config) -> str:
        config_names = {p.name for p in all_config.values()}

        if 'docker-compose.yml' in config_names or 'docker-compose.yaml' in config_names:
            return 'microservices'
        if 'serverless.yml' in config_names:
            return 'serverless'

        dir_names = {d.name for d in self.project_path.iterdir() if d.is_dir() and not d.name.startswith('.')}
        if dir_names & {'services', 'microservices', 'modules'}:
            return 'microservices'

        has_frontend = bool(dir_names & {'frontend', 'client', 'web', 'ui'})
        has_backend = bool(dir_names & {'backend', 'server', 'api'})
        if has_frontend and has_backend:
            return 'frontend-backend-split'

        source_dirs = self._find_source_dirs()
        if len(source_dirs) > 5:
            return 'modular'

        return 'monolith'

    # ──────────────── 目录发现 ────────────────

    def _find_source_dirs(self) -> List[str]:
        source_dirs = []
        try:
            for item in self.project_path.iterdir():
                if item.is_dir() and not item.name.startswith('.') and item.name not in SKIP_DIRS:
                    name_lower = item.name.lower()
                    if any(p in name_lower for p in SOURCE_DIR_NAMES):
                        source_dirs.append(item.name)
                    elif self._is_source_dir(item):
                        source_dirs.append(item.name)
        except Exception:
            pass
        return source_dirs or ['src']

    def _is_source_dir(self, dir_path: Path) -> bool:
        source_exts = {'.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.go', '.rs', '.cpp', '.c', '.h', '.vue', '.svelte'}
        count = 0
        try:
            for item in dir_path.rglob('*'):
                if item.is_file() and item.suffix in source_exts:
                    count += 1
                    if count >= 3:
                        return True
        except Exception:
            pass
        return False

    def _find_test_dirs(self) -> List[str]:
        test_dirs = []
        try:
            for item in self.project_path.iterdir():
                if item.is_dir() and not item.name.startswith('.'):
                    name_lower = item.name.lower()
                    if any(p in name_lower for p in TEST_DIR_NAMES):
                        test_dirs.append(item.name)
        except Exception:
            pass
        return test_dirs

    # ──────────────── 配置文件摘要 ────────────────

    def _summarize_configs(self, all_config) -> Dict[str, str]:
        summaries = {}
        for rel, abs_path in all_config.items():
            name = abs_path.name
            try:
                if name.startswith('.eslintrc') or name.startswith('eslint.config'):
                    summaries[rel] = self._summarize_text(abs_path, 'ESLint')
                elif name.startswith('.prettierrc') or name.startswith('prettier.config'):
                    summaries[rel] = self._summarize_json(abs_path, 'Prettier')
                elif name.startswith('tsconfig'):
                    summaries[rel] = self._summarize_json(abs_path, 'TypeScript')
                elif name == 'pyproject.toml':
                    summaries[rel] = self._summarize_pyproject(abs_path)
                elif name == '.gitignore':
                    content = abs_path.read_text(encoding='utf-8')[:100]
                    summaries[rel] = f"忽略规则: {content}..."
                elif name == 'Makefile':
                    summaries[rel] = self._summarize_makefile(abs_path)
            except Exception:
                summaries[rel] = name
        return summaries

    def _summarize_text(self, path: Path, label: str) -> str:
        try:
            content = path.read_text(encoding='utf-8')[:200]
            return f"{label}: {content[:100]}..."
        except Exception:
            return label

    def _summarize_json(self, path: Path, label: str) -> str:
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            keys = list(data.keys())[:5]
            return f"{label}: {keys}"
        except Exception:
            return label

    def _summarize_pyproject(self, path: Path) -> str:
        try:
            content = path.read_text(encoding='utf-8')[:300]
            parts = []
            if '[tool.black]' in content:
                parts.append('Black')
            if '[tool.ruff]' in content:
                parts.append('Ruff')
            if '[tool.pytest]' in content:
                parts.append('Pytest')
            return f"Python配置: {', '.join(parts) if parts else content[:80]}"
        except Exception:
            return 'Python配置'

    def _summarize_makefile(self, path: Path) -> str:
        try:
            content = path.read_text(encoding='utf-8')
            targets = re.findall(r'^([a-zA-Z_][a-zA-Z0-9_-]*)\s*:', content, re.MULTILINE)
            targets = [t for t in targets if t not in ('.PHONY',)]
            return f"Makefile targets: {', '.join(targets[:6])}"
        except Exception:
            return 'Makefile'

    # ──────────────── 编码规范 ────────────────

    def _parse_conventions(self, all_config, tech_stack) -> Dict[str, str]:
        conventions = {}
        config_names = {p.name for p in all_config.values()}

        has_eslint = any(n.startswith('.eslintrc') or n.startswith('eslint.config') for n in config_names)
        has_prettier = any(n.startswith('.prettierrc') or n.startswith('prettier.config') for n in config_names)

        if has_eslint:
            conventions['linting'] = 'ESLint'
        if has_prettier:
            conventions['formatting'] = 'Prettier'

        for rel, abs_path in all_config.items():
            if abs_path.name == 'pyproject.toml':
                try:
                    content = abs_path.read_text(encoding='utf-8')
                    if '[tool.black]' in content:
                        conventions['formatter'] = 'Black'
                    if '[tool.ruff]' in content:
                        conventions['linter'] = 'Ruff'
                except Exception:
                    pass

        if not conventions:
            conventions['formatting'] = 'PEP8' if 'python' in tech_stack else '默认'

        return conventions

    # ──────────────── CI/CD ────────────────

    def _scan_ci_cd(self) -> Dict[str, str]:
        ci_cd = {}

        gh_dir = self.project_path / '.github' / 'workflows'
        if gh_dir.is_dir():
            files = list(gh_dir.glob('*.yml')) + list(gh_dir.glob('*.yaml'))
            ci_cd['github'] = f"发现 {len(files)} 个工作流文件"

        for name in ('.gitlab-ci.yml', 'Jenkinsfile', 'jenkinsfile', '.travis.yml'):
            p = self.project_path / name
            if p.exists():
                ci_cd[name.strip('.')] = p.name

        circleci = self.project_path / '.circleci'
        if circleci.is_dir():
            ci_cd['circleci'] = f"{len(list(circleci.glob('*.yml')))} 个配置文件"

        return ci_cd

    # ──────────────── 依赖提取 ────────────────

    def _extract_deps(self, package_jsons, requirements, pyproject_data) -> List[str]:
        deps = []
        important_js = {
            'react', 'vue', 'angular', 'next', 'nuxt', 'svelte',
            'express', 'fastify', 'koa', 'hono',
            'tailwindcss', 'typescript', 'vite', 'webpack', 'esbuild',
            'prisma', 'drizzle-orm', 'zod', 'axios', 'swr',
        }
        important_py = {
            'fastapi', 'django', 'flask', 'pydantic', 'sqlalchemy', 'alembic',
            'pytest', 'numpy', 'pandas', 'requests', 'httpx', 'celery',
            'redis', 'psycopg2', 'asyncpg', 'uvicorn', 'gunicorn',
        }

        for pkg in package_jsons:
            all_pkg = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
            for name, ver in all_pkg.items():
                if name in important_js:
                    deps.append(f"{name}@{ver}")

        for text in requirements:
            for line in text.split('\n'):
                line = line.strip().lower()
                if not line or line.startswith('#'):
                    continue
                for name in important_py:
                    if line.startswith(name) and (len(line) == len(name) or line[len(name)] in ('=', '<', '>', ' ', '[')):
                        deps.append(line.strip()[:50])
                        break

        for text in pyproject_data:
            in_deps = False
            for line in text.split('\n'):
                s = line.strip()
                if s in ('[project.dependencies]', '[tool.poetry.dependencies]'):
                    in_deps = True
                    continue
                if in_deps:
                    if s.startswith('['):
                        break
                    if '=' in s:
                        name = s.split('=')[0].strip().strip('"').lower()
                        if name and name != 'python':
                            deps.append(name)

        seen = set()
        unique = []
        for d in deps:
            key = d.lower().split('@')[0].split('=')[0].split('<')[0].split('>')[0].strip()
            if key not in seen:
                seen.add(key)
                unique.append(d)
        return unique[:30]

    def _extract_all_deps(self, package_jsons, requirements, pyproject_data) -> List[str]:
        """全量依赖提取，不过滤"""
        deps = []

        for pkg in package_jsons:
            all_pkg = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
            for name, ver in all_pkg.items():
                deps.append(f"{name}@{ver}")

        for text in requirements:
            for line in text.split('\n'):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                deps.append(line[:80])

        for text in pyproject_data:
            in_deps = False
            for line in text.split('\n'):
                s = line.strip()
                if s in ('[project.dependencies]', '[tool.poetry.dependencies]'):
                    in_deps = True
                    continue
                if in_deps:
                    if s.startswith('['):
                        break
                    if '=' in s:
                        deps.append(s[:80])

        # 去重
        seen = set()
        unique = []
        for d in deps:
            key = d.lower().split('@')[0].split('=')[0].split('<')[0].split('>')[0].split('[')[0].strip()
            if key and key not in seen:
                seen.add(key)
                unique.append(d)
        return unique[:100]

    # ──────────────── 构建命令 ────────────────

    def _extract_build_cmds(self, package_jsons) -> Dict[str, str]:
        cmds = {}
        for pkg in package_jsons:
            scripts = pkg.get('scripts', {})
            for name in ('dev', 'start', 'build', 'test', 'lint', 'preview', 'serve', 'deploy'):
                if name in scripts:
                    cmds[name] = scripts[name]

        makefile = self.project_path / 'Makefile'
        if makefile.exists():
            try:
                content = makefile.read_text(encoding='utf-8')
                targets = re.findall(r'^([a-zA-Z_][a-zA-Z0-9_-]*)\s*:', content, re.MULTILINE)
                for t in targets[:6]:
                    if t not in ('.PHONY', 'all', 'clean'):
                        cmds[f'make {t}'] = f'make {t}'
            except Exception:
                pass

        return cmds

    # ──────────────── 运行时版本 ────────────────

    def _detect_runtime_versions(self, all_config, package_jsons, pyproject_data) -> Dict[str, str]:
        versions = {}

        # .python-version
        for name in ('.python-version', '.nvmrc', '.node-version', '.tool-versions'):
            p = self.project_path / name
            if p.exists():
                try:
                    content = p.read_text(encoding='utf-8').strip()
                    versions[name.strip('.')] = content
                except Exception:
                    pass

        # package.json engines
        for pkg in package_jsons:
            engines = pkg.get('engines', {})
            if engines:
                versions['node_engines'] = json.dumps(engines)

        # pyproject.toml requires-python
        for text in pyproject_data:
            for line in text.split('\n'):
                s = line.strip()
                if s.startswith('requires-python'):
                    val = s.split('=', 1)[1].strip().strip('"').strip("'")
                    if val:
                        versions['python'] = val
                        break

        return versions

    # ──────────────── API 路由提取（AST） ────────────────

    def _extract_api_routes(self) -> List[dict]:
        """使用 AST 提取 Python 文件中的 API 路由"""
        routes = []
        py_files = [f for f in self._get_source_files() if f.suffix == '.py']

        for fpath in py_files[:100]:  # 限制文件数
            try:
                content = fpath.read_text(encoding='utf-8', errors='ignore')
                tree = ast.parse(content, filename=str(fpath))
            except (SyntaxError, Exception):
                continue

            rel = str(fpath.relative_to(self.project_path).as_posix())

            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue

                for decorator in node.decorator_list:
                    route_info = self._parse_route_decorator(decorator, node.name, rel)
                    if route_info:
                        routes.append(route_info)
                        if len(routes) >= 50:
                            return routes

        return routes

    def _parse_route_decorator(self, decorator, func_name: str, file_path: str) -> Optional[dict]:
        """解析路由装饰器"""
        # @app.get("/path") 或 @router.post("/path")
        if isinstance(decorator, ast.Call):
            if isinstance(decorator.func, ast.Attribute):
                method = decorator.func.attr.lower()
                if method in ('get', 'post', 'put', 'delete', 'patch', 'websocket', 'api_route'):
                    path = ""
                    if decorator.args and isinstance(decorator.args[0], ast.Constant):
                        path = str(decorator.args[0].value)
                    return {
                        'method': method.upper() if method != 'api_route' else 'ANY',
                        'path': path,
                        'handler': func_name,
                        'file': file_path,
                    }
        return None

    # ──────────────── 数据库模型提取（AST） ────────────────

    def _extract_db_models(self) -> List[dict]:
        """使用 AST 提取 SQLAlchemy 等 ORM 模型"""
        models = []
        py_files = [f for f in self._get_source_files() if f.suffix == '.py']

        for fpath in py_files[:100]:
            try:
                content = fpath.read_text(encoding='utf-8', errors='ignore')
                tree = ast.parse(content, filename=str(fpath))
            except (SyntaxError, Exception):
                continue

            rel = str(fpath.relative_to(self.project_path).as_posix())

            for node in ast.iter_child_nodes(tree):
                if not isinstance(node, ast.ClassDef):
                    continue

                # 检查是否继承自 Base 或有 __tablename__
                has_tablename = False
                fields = []

                for item in node.body:
                    if isinstance(item, ast.Assign):
                        for target in item.targets:
                            if isinstance(target, ast.Name) and target.id == '__tablename__':
                                if isinstance(item.value, ast.Constant):
                                    has_tablename = True

                    # 提取 Mapped 字段
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        field_name = item.target.id
                        if not field_name.startswith('_'):
                            type_str = ""
                            if isinstance(item.annotation, ast.Subscript):
                                if isinstance(item.annotation.value, ast.Name):
                                    type_str = item.annotation.value.id
                            elif isinstance(item.annotation, ast.Name):
                                type_str = item.annotation.id
                            if type_str in ('Mapped', 'Optional') or field_name not in ('id',):
                                fields.append(field_name)

                if has_tablename or (len(fields) > 2 and any(
                    base.id in ('Base', 'Model', 'AbstractBase') if isinstance(base, ast.Name) else False
                    for base in node.bases
                )):
                    # 提取 __tablename__ 值
                    table_name = ""
                    for item in node.body:
                        if isinstance(item, ast.Assign):
                            for target in item.targets:
                                if isinstance(target, ast.Name) and target.id == '__tablename__':
                                    if isinstance(item.value, ast.Constant):
                                        table_name = item.value.value

                    models.append({
                        'name': node.name,
                        'table': table_name or node.name.lower(),
                        'fields': fields[:20],
                        'file': rel,
                    })

                    if len(models) >= 30:
                        return models

        return models

    # ──────────────── 代码符号提取 ────────────────

    def _extract_code_symbols(self) -> List[dict]:
        """提取 Python 文件的类和函数定义"""
        symbols = []
        py_files = [f for f in self._get_source_files() if f.suffix == '.py']

        for fpath in py_files[:50]:
            try:
                content = fpath.read_text(encoding='utf-8', errors='ignore')
                tree = ast.parse(content, filename=str(fpath))
            except (SyntaxError, Exception):
                continue

            rel = str(fpath.relative_to(self.project_path).as_posix())
            file_symbols = []

            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef):
                    methods = []
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if not item.name.startswith('_') or item.name == '__init__':
                                args = [a.arg for a in item.args.args if a.arg != 'self']
                                methods.append(f"{item.name}({', '.join(args)})")
                    file_symbols.append({
                        'type': 'class',
                        'name': node.name,
                        'methods': methods[:10],
                        'file': rel,
                    })

                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not node.name.startswith('_'):
                        args = [a.arg for a in node.args.args]
                        file_symbols.append({
                            'type': 'function',
                            'name': node.name,
                            'args': args[:5],
                            'file': rel,
                        })

            symbols.extend(file_symbols[:10])
            if len(symbols) >= 100:
                break

        return symbols

    # ──────────────── 环境变量提取 ────────────────

    def _extract_env_variables(self) -> List[str]:
        """提取代码中使用的环境变量"""
        env_vars = set()

        # Python: os.environ.get / os.getenv
        py_pattern = re.compile(r'os\.(?:environ\.get|getenv)\s*\(\s*["\']([A-Z_][A-Z0-9_]*)["\']')
        # JS/TS: process.env.XXX / import.meta.env.XXX
        js_pattern = re.compile(r'(?:process\.env|import\.meta\.env)\.([A-Z_][A-Z0-9_]*)')

        for fpath in self._get_source_files()[:200]:
            try:
                content = fpath.read_text(encoding='utf-8', errors='ignore')
                for m in py_pattern.finditer(content):
                    env_vars.add(m.group(1))
                for m in js_pattern.finditer(content):
                    env_vars.add(m.group(1))
            except Exception:
                continue

        # .env.example
        for name in ('.env.example', '.env.sample'):
            p = self.project_path / name
            if p.exists():
                try:
                    for line in p.read_text(encoding='utf-8').split('\n'):
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            env_vars.add(line.split('=')[0].strip())
                except Exception:
                    pass

        return sorted(env_vars)[:30]


def scan_project(project_path: str) -> ProjectContext:
    """快捷函数：扫描指定项目路径"""
    scanner = ProjectScanner(project_path)
    return scanner.scan()
