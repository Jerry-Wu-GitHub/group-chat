"""群组生命周期与系统消息相关的公共逻辑。"""

import time

from ..constants import SYSTEM_MEMBER_ID
from ..db import Database, Message


async def delete_group_cascade(database: Database, group_id: str) -> None:
    """删除群组，以及群内全部成员和消息。

    Args:
        database: 数据库门面。
        group_id: 群组 ID。
    """
    await database.delete_group_messages(group_id)
    await database.delete_group_members(group_id)
    await database.delete_group(group_id)


async def create_system_message(
    database: Database,
    group_id: str,
    text: str,
) -> Message:
    """向群组写入一条系统消息。

    Args:
        database: 数据库门面。
        group_id: 群组 ID。
        text: 系统消息内容。

    Returns:
        写入后的系统消息。
    """
    message = Message(
        sender_id=SYSTEM_MEMBER_ID,
        target_ids=None,
        text=text,
        create_at=time.time(),
    )
    return await database.add_message(group_id, message)


async def touch_group(database: Database, group_id: str) -> None:
    """记录一次群活动，刷新最近活跃时间。

    Args:
        database: 数据库门面。
        group_id: 群组 ID。
    """
    await database.update_group_last_active(group_id, time.time())
