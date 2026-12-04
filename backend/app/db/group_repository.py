"""群组数据访问函数。

所有函数都是无状态的，第一个参数为 :class:`aiosqlite.Connection`，
连接的生命周期由调用方管理。
"""

import json
from typing import Any, Dict, List, Optional

import aiosqlite

from .models import Group


GROUP_COLUMNS = (
    "id, title, owner_id, visitor_permissions, allow_join, history_visible, "
    "message_ttl, announcement, last_active_at, lifetime, create_at"
)

# 允许通过 UPDATE 修改的字段
UPDATABLE_GROUP_FIELDS = {
    "title",
    "owner_id",
    "visitor_permissions",
    "allow_join",
    "history_visible",
    "message_ttl",
    "announcement",
    "last_active_at",
    "lifetime",
}

CREATE_GROUPS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS groups (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    owner_id TEXT,
    visitor_permissions TEXT NOT NULL,
    allow_join INTEGER NOT NULL,
    history_visible INTEGER NOT NULL,
    message_ttl REAL NOT NULL,
    announcement TEXT,
    last_active_at REAL NOT NULL,
    lifetime REAL NOT NULL,
    create_at REAL NOT NULL
)
"""


def row_to_group(row: aiosqlite.Row) -> Group:
    """将数据库行转换为 :class:`Group` 对象。

    Args:
        row: 包含 ``GROUP_COLUMNS`` 中所有列的数据行。

    Returns:
        反序列化后的群组对象。
    """
    return Group(
        id=row["id"],
        title=row["title"],
        owner_id=row["owner_id"],
        visitor_permissions=json.loads(row["visitor_permissions"]),
        allow_join=bool(row["allow_join"]),
        history_visible=bool(row["history_visible"]),
        message_ttl=row["message_ttl"],
        announcement=row["announcement"],
        last_active_at=row["last_active_at"],
        lifetime=row["lifetime"],
        create_at=row["create_at"],
    )


async def create_groups_table(connection: aiosqlite.Connection) -> None:
    """创建 ``groups`` 表（若尚不存在）。

    Args:
        connection: 数据库连接。
    """
    await connection.execute(CREATE_GROUPS_TABLE_SQL)
    await connection.commit()


async def add_group(connection: aiosqlite.Connection, group: Group) -> Group:
    """写入一个新的群组。

    Args:
        connection: 数据库连接。
        group: 待写入的群组对象。

    Returns:
        写入后的群组对象。
    """
    await connection.execute(
        f"INSERT INTO groups ({GROUP_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            group.id,
            group.title,
            group.owner_id,
            json.dumps(group.visitor_permissions),
            int(group.allow_join),
            int(group.history_visible),
            group.message_ttl,
            group.announcement,
            group.last_active_at,
            group.lifetime,
            group.create_at,
        ),
    )
    await connection.commit()
    return group


async def get_group(
    connection: aiosqlite.Connection,
    group_id: str,
) -> Optional[Group]:
    """根据 ID 查找群组。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        对应的群组对象；不存在时返回 ``None``。
    """
    cursor = await connection.execute(
        f"SELECT {GROUP_COLUMNS} FROM groups WHERE id = ?",
        (group_id,),
    )
    row = await cursor.fetchone()
    await cursor.close()
    return row_to_group(row) if row else None


async def get_all_groups(connection: aiosqlite.Connection) -> List[Group]:
    """读取所有群组（供后台清理任务使用）。

    Args:
        connection: 数据库连接。

    Returns:
        所有群组对象组成的列表。
    """
    cursor = await connection.execute(f"SELECT {GROUP_COLUMNS} FROM groups")
    rows = await cursor.fetchall()
    await cursor.close()
    return [row_to_group(row) for row in rows]


async def update_group_fields(
    connection: aiosqlite.Connection,
    group_id: str,
    fields: Dict[str, Any],
) -> Optional[Group]:
    """更新群组的若干字段。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。
        fields: 字段名到新值的映射，只允许 ``UPDATABLE_GROUP_FIELDS`` 中的字段。

    Returns:
        更新后的群组对象；群组不存在时返回 ``None``。

    Raises:
        ValueError: 包含不允许更新的字段时抛出。
    """
    unknown_fields = set(fields) - UPDATABLE_GROUP_FIELDS
    if unknown_fields:
        raise ValueError(f"不允许更新的字段: {sorted(unknown_fields)}")

    if not fields:
        return await get_group(connection, group_id)

    assignments = []
    values: List[Any] = []
    for field_name, value in fields.items():
        assignments.append(f"{field_name} = ?")
        if field_name == "visitor_permissions":
            value = json.dumps(value)
        elif field_name in {"allow_join", "history_visible"}:
            value = int(value)
        values.append(value)

    values.append(group_id)
    await connection.execute(
        f"UPDATE groups SET {', '.join(assignments)} WHERE id = ?",
        values,
    )
    await connection.commit()
    return await get_group(connection, group_id)


async def update_last_active(
    connection: aiosqlite.Connection,
    group_id: str,
    timestamp: float,
) -> bool:
    """更新群组的最近活动时间。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。
        timestamp: 新的活动时间戳（秒）。

    Returns:
        是否确实更新了数据。
    """
    cursor = await connection.execute(
        "UPDATE groups SET last_active_at = ? WHERE id = ?",
        (timestamp, group_id),
    )
    await connection.commit()
    return cursor.rowcount > 0


async def delete_group(
    connection: aiosqlite.Connection,
    group_id: str,
) -> bool:
    """删除群组本身（不处理其成员与消息）。

    Args:
        connection: 数据库连接。
        group_id: 群组 ID。

    Returns:
        是否确实删除了数据。
    """
    cursor = await connection.execute(
        "DELETE FROM groups WHERE id = ?",
        (group_id,),
    )
    await connection.commit()
    return cursor.rowcount > 0
