"""后台清理任务。

定期删除超过群组 ``message_ttl`` 的消息，并解散超过 ``lifetime``
没有活动的群组。修改 ``message_ttl`` 会自然影响旧消息的判定。
"""

import asyncio
import logging
import time

from .db import Database
from .logic.groups import delete_group_cascade


logger = logging.getLogger(__name__)


async def cleanup_once(database: Database) -> None:
    """执行一次清理。

    Args:
        database: 数据库门面。
    """
    now = time.time()
    for group in await database.get_all_groups():
        if now - group.last_active_at >= group.lifetime:
            await delete_group_cascade(database, group.id)
            continue
        await database.delete_expired_messages(
            group.id,
            now - group.message_ttl,
        )


async def cleanup_loop(database: Database, interval: float) -> None:
    """循环执行清理任务，直到被取消。

    Args:
        database: 数据库门面。
        interval: 两次清理之间的间隔，单位：秒。
    """
    while True:
        try:
            await cleanup_once(database)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.warning("后台清理任务执行失败: %s", error)
        await asyncio.sleep(interval)
