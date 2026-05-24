"""
文件系统 API：让 Agent 能读写本地项目文件

所有操作限制在 project_path 根目录内，防止路径遍历攻击。
"""
import os
import logging
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

logger = logging.getLogger("agenthub.filesystem")
filesystem_router = APIRouter(prefix="/api/filesystem", tags=["Filesystem"])

MAX_READ_SIZE = 1 * 1024 * 1024  # 1MB
SKIP_DIRS = {
    'node_modules', '.git', '__pycache__', 'venv', '.venv', 'dist', 'build',
    '.next', '.nuxt', 'logs', 'outputs', 'previews', '.tox', '.mypy_cache',
}


def _resolve_safe(rel_path: str, project_path: Path) -> Path:
    """解析相对路径，确保在 project_path 内"""
    if not project_path.exists():
        raise HTTPException(status_code=400, detail=f"项目路径不存在: {project_path}")
    if not project_path.is_dir():
        raise HTTPException(status_code=400, detail=f"项目路径不是目录: {project_path}")

    target = (project_path / rel_path).resolve()
    # 安全检查：目标必须在 project_path 内
    try:
        target.relative_to(project_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail=f"路径越界: {rel_path}")
    return target


def _get_active_project_path() -> str:
    """获取当前活跃的项目路径"""
    import sqlite3, json
    from app.database import _DB_PATH

    try:
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row

        # 优先从设置表获取
        try:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = 'default_project_path'"
            ).fetchone()
            if row and row['value'] and os.path.isdir(row['value']):
                conn.close()
                return row['value']
        except Exception:
            pass

        # 其次从最近扫描的项目获取
        row = conn.execute(
            "SELECT project_path FROM project_context_snapshot WHERE ROWID = (SELECT MAX(ROWID) FROM project_context_snapshot)"
        ).fetchone()
        conn.close()
        if row and row['project_path']:
            return row['project_path']
    except Exception:
        pass
    return os.getcwd()


# ──────────── 请求/响应模型 ────────────

class FileWriteRequest(BaseModel):
    path: str
    content: str
    project_path: str


class FileListItem(BaseModel):
    name: str
    path: str  # 相对路径
    is_dir: bool
    size: int = 0


class FileContent(BaseModel):
    path: str
    content: str
    size: int
    language: str = ""


# ──────────── API 端点 ────────────

@filesystem_router.get("/project-path")
async def get_project_path():
    """获取当前活跃的项目路径"""
    path = _get_active_project_path()
    return {"project_path": path, "exists": os.path.isdir(path)}


@filesystem_router.get("/list", response_model=List[FileListItem])
async def list_directory(
    path: str = Query("", description="相对路径，空表示项目根目录"),
    project_path: str = Query(..., description="项目根目录绝对路径"),
):
    """列出目录内容"""
    root = Path(project_path).resolve()
    target = _resolve_safe(path, root)

    if not target.exists():
        raise HTTPException(status_code=404, detail=f"路径不存在: {path}")
    if not target.is_dir():
        raise HTTPException(status_code=400, detail=f"不是目录: {path}")

    items = []
    try:
        for entry in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            # 跳过隐藏文件和特殊目录
            if entry.name.startswith('.') and entry.name not in ('.env.example', '.gitignore'):
                continue
            if entry.name in SKIP_DIRS:
                continue

            rel = str(entry.relative_to(root).as_posix())
            is_dir = entry.is_dir()
            size = 0
            if not is_dir:
                try:
                    size = entry.stat().st_size
                except Exception:
                    pass

            items.append(FileListItem(
                name=entry.name,
                path=rel,
                is_dir=is_dir,
                size=size,
            ))
    except PermissionError:
        raise HTTPException(status_code=403, detail="无权限访问该目录")

    return items


@filesystem_router.get("/read", response_model=FileContent)
async def read_file(
    path: str = Query(..., description="相对路径"),
    project_path: str = Query(..., description="项目根目录绝对路径"),
):
    """读取文件内容"""
    root = Path(project_path).resolve()
    target = _resolve_safe(path, root)

    if not target.exists():
        raise HTTPException(status_code=404, detail=f"文件不存在: {path}")
    if not target.is_file():
        raise HTTPException(status_code=400, detail=f"不是文件: {path}")

    # 大小限制
    try:
        size = target.stat().st_size
    except Exception:
        size = 0
    if size > MAX_READ_SIZE:
        raise HTTPException(status_code=413, detail=f"文件过大 ({size} bytes)，最大支持 {MAX_READ_SIZE} bytes")

    # 读取文件内容（自动检测编码）
    raw_bytes = None
    try:
        raw_bytes = target.read_bytes()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取失败: {e}")

    # 检测是否为二进制文件（只检查 null 字节）
    if b'\x00' in raw_bytes[:8192]:
        raise HTTPException(status_code=415, detail="二进制文件，无法读取文本内容")

    # 尝试多种编码
    content = None
    for enc in ['utf-8', 'gbk', 'gb2312', 'gb18030', 'latin-1']:
        try:
            content = raw_bytes.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue

    if content is None:
        raise HTTPException(status_code=415, detail="无法识别文件编码")

    # 推断语言
    lang = _detect_language(target.name)

    return FileContent(path=path, content=content, size=size, language=lang)


@filesystem_router.post("/write")
async def write_file(body: FileWriteRequest):
    """写入文件"""
    root = Path(body.project_path).resolve()
    target = _resolve_safe(body.path, root)

    # 安全限制：禁止写入关键配置文件
    forbidden = {'.env', 'package.json', 'pyproject.toml', 'requirements.txt', 'Dockerfile'}
    if target.name in forbidden and target.parent == root:
        raise HTTPException(status_code=403, detail=f"禁止直接修改根目录下的 {target.name}")

    try:
        # 自动创建父目录
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body.content, encoding='utf-8')
        logger.info("文件已写入: %s (%d bytes)", target, len(body.content))
        return {
            "status": "ok",
            "path": body.path,
            "size": len(body.content),
            "message": f"文件已写入: {body.path}",
        }
    except Exception as e:
        logger.error("写入失败: %s", e)
        raise HTTPException(status_code=500, detail=f"写入失败: {e}")


def _detect_language(filename: str) -> str:
    """根据文件名推断语言"""
    ext_map = {
        '.py': 'python', '.js': 'javascript', '.ts': 'typescript', '.tsx': 'typescript',
        '.jsx': 'javascript', '.vue': 'vue', '.svelte': 'svelte',
        '.html': 'html', '.css': 'css', '.scss': 'scss', '.less': 'less',
        '.json': 'json', '.yaml': 'yaml', '.yml': 'yaml', '.toml': 'toml',
        '.md': 'markdown', '.rst': 'rst', '.txt': 'text',
        '.sh': 'bash', '.bash': 'bash', '.zsh': 'zsh',
        '.go': 'go', '.rs': 'rust', '.java': 'java', '.c': 'c', '.cpp': 'cpp',
        '.h': 'c', '.hpp': 'cpp', '.rb': 'ruby', '.php': 'php',
        '.sql': 'sql', '.graphql': 'graphql', '.gql': 'graphql',
        '.xml': 'xml', '.svg': 'xml', '.dockerfile': 'dockerfile',
    }
    name_lower = filename.lower()
    if name_lower == 'dockerfile':
        return 'dockerfile'
    if name_lower == 'makefile':
        return 'makefile'
    for ext, lang in ext_map.items():
        if name_lower.endswith(ext):
            return lang
    return ""
