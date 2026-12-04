"""静态文件路由。

提供前端构建产物与主页访问；该路由必须最后挂载，避免遮蔽 API。
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..common import get_config


router = APIRouter()


def get_index_response() -> FileResponse:
    """构建前端主页文件响应。

    Returns:
        前端 ``index.html`` 文件响应。

    Raises:
        HTTPException: 前端尚未构建时返回 404。
    """
    index_path = get_config().index_path
    if not index_path.exists() or not index_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="前端尚未构建，请先执行 `npm run build`。",
        )
    return FileResponse(index_path)


@router.get("/")
async def index() -> FileResponse:
    """返回前端主页。"""
    return get_index_response()


@router.get("/{file_path:path}")
async def static_files(file_path: str) -> FileResponse:
    """返回前端构建产物中的静态文件。"""
    dist_dir = get_config().frontend_dist_dir.resolve()
    target = (dist_dir / file_path).resolve()
    if target != dist_dir and dist_dir not in target.parents:
        raise HTTPException(status_code=404, detail="文件不存在。")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="文件不存在。")
    return FileResponse(target)


__all__ = ["router"]
