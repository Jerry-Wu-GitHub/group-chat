"""API 路由聚合。"""

from fastapi import APIRouter, Depends

from ...common import get_database
from .group import router as group_router
from .member import router as member_router
from .message import router as message_router


async def ensure_database_ready() -> None:
    """确保数据库已初始化。

    正常启动时由 lifespan 完成初始化；这里作为兜底，方便测试或
    其他没有触发 lifespan 的运行方式。
    """
    await get_database().initialize()


router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(ensure_database_ready)],
)
router.include_router(group_router)
router.include_router(member_router)
router.include_router(message_router)


__all__ = ["router"]
