"""消息数据访问函数。

``messages`` 表额外保存一个内部列 ``group_id``，用于在发送者退群后
仍能按群组查询历史消息；该列不会出现在 API 响应中。
"""

import json
from typing import List, Optional, Tuple

import aiosqlite

from .models import Message


MESSAGE_COLUMNS = "id, sender_id, target_ids, text, create_at"

CREATE_MESSAGES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL,
    sender_id TEXT NOT NULL,
    target_ids TEXT,
    text TEXT NOT NULL,
    create_at REAL NOT NULL
)
"""


def row_to_message(row: aiosqlite.Row) -> Message:
    """将数据库行转换为 :class:`Message` 对象。

    数据库内部的 ``group_id`` 列不会进入模型。

    Args:
        row: 包含 ``MESSAGE_COLUMNS`` 中所有列的数据行。

    Returns:
        反序列化后的消息对象。
    """
    target_ids_raw = row["target_ids"]
    return Message(
        id=row["id"],
        sender_id=row["sender_id"],
        target_ids=json.loads(target_ids_raw) if target_ids_raw is not None else None,
        text=row["text"],
        create_at=row["create_at"],
    )


async def create_messages_table(connection: aiosqlite.Connection) -> None:
    """创建 ``messages`` 表及索引（若尚不存在）。

    Args:
        connection: 数据库连接。
    """
    await connection.execute(CREATE_MESSAGES_TABLE_SQL)
    await connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_group_time "
        "ON messages(group_id, create_at)"
    )
    await connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_sender "
        "ON messages(sender_id)"
    )
    await connection.commit()


async def add_message(
    connection: aiosqlite.Connection,
    group_id: str,
    message: Message,
) -> Message:
    """写入一条消息。

    Args:
        connection: 数据库连接。
        group_id: 消息所属群组 ID（内部字段）。
        message: 待写入的消息对象。

    Returns:
        写入后的消息对象。
    """
    target_ids_raw = (
        json.dumps(message.target_ids) if message.target_ids is not None else None
    )
    await connection.execute(
        "INSERT INTO messages (id, group_id, sender_id, target_ids, text, create_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            message.id,
            group_id,
            message.sender_id,
            target_ids_raw,
            message.text,
            message.create_at,
        ),
    )
    await connection.commit()
    return message


async def get_message(
    connection: aiosqlite.Connection,
    message_id: str,
) -> Optional[Message]:
    """根据 ID 查找消息。

    Args:
        connection: 数据库连接。
        message_id: 消息 ID。

    Returns:
        对应的消息对象；不存在时返回 ``None``。
    """
    record = await get_message_with_group(connection, message_id)
    return record[0] if record else None


async def get_message_with_group(
    connection: aiosqlite.Connection,
    message_id: str,
) -> Optional[Tuple[Message, str]]:
    """根据 ID 查找消息，并返回其所属群组 ID。

    Args:
        connection: 数据库连接。
        message_id: 消息 ID。

    Returns:
        ``(消息对象, 群组 ID)``；不存在时返回 ``None``。
    """
    cursor = await connection.execute(
        f"SELECT {MESSAGE_COLUMNS}, group_id FROM messages WHERE id = ?",
        (message_id,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    if row is None:
        return None
    return row_to_message(row), row["group_id"]


async def delete_message(
    connection: aiosqlite.Connection,
    message_id: str,
) -> bool:
    """删除一条消息。

    Args:
        connection: 数据库连接。
        message_id: 消息 ID。

    Returns:
        是否确实删除了数据。
    """
    cursor = await connection.execute(
        "DELETE FROM messages WHERE id = ?",
        (message_id,),
    )
    await connection.commit()
    return cursor.rowcount > 0


async def delete_group_messages(
    connection: aiosqlite.Connection,
    group_id: str,
) -> int:
    """删除一个群组内的所有消息。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        删除的消息数量。
    """
    cursor = await connection.execute(
        "DELETE FROM messages WHERE group_id = ?",
        (group_id,),
    )
    await connection.commit()
    return cursor.rowcount


async def delete_expired_messages(
    connection: aiosqlite.Connection,
    group_id: str,
    cutoff_timestamp: float,
) -> int:
    """删除一个群组内发送时间早于截止时间的消息。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。
        cutoff_timestamp: 截止时间戳，发送时间严格早于它的消息会被删除。

    Returns:
        删除的消息数量。
    """
    cursor = await connection.execute(
        "DELETE FROM messages WHERE group_id = ? AND create_at < ?",
        (group_id, cutoff_timestamp),
    )
    await connection.commit()
    return cursor.rowcount


async def query_message_ids(
    connection: aiosqlite.Connection,
    *,
    group_id: str,
    viewer_id: str,
    viewer_joined_at: float,
    history_visible: bool,
    not_before: float,
    sender_id: Optional[str] = None,
    start: Optional[float] = None,
    end: Optional[float] = None,
    before: Optional[float] = None,
    after: Optional[float] = None,
    descending: bool = False,
    limit: Optional[int] = None,
) -> Tuple[List[str], int]:
    """按条件查询成员可见的消息 ID。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。
        viewer_id: 查看者成员 ID。
        viewer_joined_at: 查看者入群时间戳。
        history_visible: 群是否允许新成员查看历史消息。
        not_before: 消息发送时间下限（用于排除过期消息）。
        sender_id: 可选的发送者 ID 过滤。
        start: 可选的起始时间（含）。
        end: 可选的截止时间（含）。
        before: 可选，仅返回发送时间严格早于该值的消息。
        after: 可选，仅返回发送时间严格晚于该值的消息。
        descending: 是否按时间逆序排列。
        limit: 至多返回的消息条数。

    Returns:
        ``(消息 ID 列表, 满足条件的消息总数)``。
    """
    conditions = ["group_id = ?", "create_at >= ?"]
    params: List[object] = [group_id, not_before]

    if sender_id is not None:
        conditions.append("sender_id = ?")
        params.append(sender_id)
    if start is not None:
        conditions.append("create_at >= ?")
        params.append(start)
    if end is not None:
        conditions.append("create_at <= ?")
        params.append(end)
    if before is not None:
        conditions.append("create_at < ?")
        params.append(before)
    if after is not None:
        conditions.append("create_at > ?")
        params.append(after)
    if not history_visible:
        conditions.append("create_at >= ?")
        params.append(viewer_joined_at)

    sql = (
        f"SELECT id, sender_id, target_ids, create_at FROM messages "
        f"WHERE {' AND '.join(conditions)} ORDER BY create_at ASC, id ASC"
    )
    cursor = await connection.execute(sql, params)
    rows = await cursor.fetchall()
    await cursor.close()

    matched: List[Tuple[str, float]] = []
    for row in rows:
        target_ids_raw = row["target_ids"]
        is_visible = target_ids_raw is None or row["sender_id"] == viewer_id
        if not is_visible:
            target_ids = json.loads(target_ids_raw)
            is_visible = viewer_id in target_ids
        if is_visible:
            matched.append((row["id"], row["create_at"]))

    total = len(matched)
    if descending:
        matched.reverse()

    message_ids = [message_id for message_id, _ in matched]
    if limit is not None:
        message_ids = message_ids[:limit]
    return message_ids, total
