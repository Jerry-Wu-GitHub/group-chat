"""路由聚合与生命周期管理。"""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import APIRouter, FastAPI

from ..cleanup import cleanup_loop
from ..common import get_config, get_database


def get_router() -> APIRouter:
    """构建并返回聚合后的根路由。

    Returns:
        包含 API 路由与静态文件路由的根路由。
    """
    from .api import router as api_router
    from .static import router as static_router

    router = APIRouter()
    router.include_router(api_router)
    router.include_router(static_router)
    return router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """应用生命周期管理。

    启动时初始化数据库并启动后台清理任务；关闭时取消任务并断开连接。

    Args:
        app: FastAPI 应用实例。

    Yields:
        控制权交还给 FastAPI。
    """
    config = get_config()
    database = get_database()
    await database.initialize()

    cleanup_task = asyncio.create_task(
        cleanup_loop(database, config.cleanup_interval)
    )
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await database.close()


__all__ = ["get_router", "lifespan"]
