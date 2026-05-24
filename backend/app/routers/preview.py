"""
预览文件服务：提供 AgentHub 生成的预览 HTML 文件
"""
import os
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

logger = logging.getLogger("agenthub.preview")

# 预览文件存储目录（与 PreviewAgent 保持一致）
PREVIEW_DIR = os.environ.get(
    "PREVIEW_DIR",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "previews"),
)

preview_router = APIRouter()


@preview_router.get("/previews/{filename}")
async def serve_preview(filename: str):
    """
    提供预览 HTML 文件。

    URL: GET /api/preview/previews/{filename}
    前端可通过 /api/preview/previews/{filename} 在 iframe 中加载。
    """
    # 安全检查：防止路径遍历攻击
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    filepath = os.path.join(PREVIEW_DIR, filename)

    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Preview file not found")

    if not os.path.isfile(filepath):
        raise HTTPException(status_code=400, detail="Not a file")

    logger.info("Serving preview: %s (%d bytes)", filename, os.path.getsize(filepath))
    return FileResponse(filepath, media_type="text/html", filename=filename)


@preview_router.get("/previews/")
async def list_previews():
    """列出所有预览文件"""
    try:
        if not os.path.exists(PREVIEW_DIR):
            return {"previews": [], "dir": PREVIEW_DIR}

        files = []
        for f in sorted(os.listdir(PREVIEW_DIR), reverse=True):
            fpath = os.path.join(PREVIEW_DIR, f)
            if os.path.isfile(fpath):
                files.append({
                    "filename": f,
                    "size": os.path.getsize(fpath),
                    "url": "/api/preview/previews/{}".format(f),
                })
        return {"previews": files, "dir": PREVIEW_DIR}
    except Exception as e:
        logger.error("Failed to list previews: %s", e)
        return {"previews": [], "error": str(e)}